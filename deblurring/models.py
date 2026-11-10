"""Persistent, local-only DocRes deblur and fixed TrOCR inference."""

import importlib.util
from pathlib import Path
import re
import subprocess
import time

import numpy as np
from PIL import Image

from framework.contracts import RestorationResult, validate_image


class DocResModel:
    """Official architecture/weights/prompt, with documented overlap tiling."""

    def __init__(self, repo='external/DocRes', weights='weights/docres/docres.pkl', tile=512, overlap=64):
        import torch
        self.torch=torch
        self.repo=Path(repo).resolve()
        spec=importlib.util.spec_from_file_location('_ece253_docres_arch',self.repo/'models/restormer_arch.py')
        architecture=importlib.util.module_from_spec(spec)
        spec.loader.exec_module(architecture)
        self.device='cuda' if torch.cuda.is_available() else 'cpu'
        self.dtype=torch.float16 if self.device=='cuda' else torch.float32
        self.model=architecture.Restormer(inp_channels=6,out_channels=3,dim=48,num_blocks=[2,3,3,4],
                                         num_refinement_blocks=4,heads=[1,2,4,8],ffn_expansion_factor=2.66,
                                         bias=False,LayerNorm_type='WithBias',dual_pixel_task=True)
        state=torch.load(weights,map_location='cpu',weights_only=True)['model_state']
        state={key.removeprefix('module.'):value for key,value in state.items()}
        self.model.load_state_dict(state,strict=True)
        self.model=self.model.to(device=self.device,dtype=self.dtype).eval()
        self.tile,self.overlap=tile,overlap
        revision=subprocess.run(['git','-C',str(self.repo),'rev-parse','HEAD'],capture_output=True,text=True,check=True)
        self.metadata={'architecture_revision':revision.stdout.strip(),'weights':str(Path(weights).resolve()),
                       'device':self.device,'dtype':str(self.dtype),'tile':tile,'overlap':overlap,
                       'prompt':'official CV_16S Sobel, abs, weighted x/y, BGR grayscale',
                       'note':'Tiled inference changes attention context relative to official full-frame inference'}

    def _patch(self, gray_or_rgb):
        import cv2
        torch=self.torch
        image=np.rint(np.clip(gray_or_rgb,0,1)*255).astype(np.uint8)
        if image.ndim==2:
            bgr=np.repeat(image[...,None],3,axis=2)
        else:
            bgr=image[...,::-1].copy()
        h,w=bgr.shape[:2]
        py,px=(-h)%8,(-w)%8
        bgr=cv2.copyMakeBorder(bgr,py,0,px,0,cv2.BORDER_REPLICATE)
        sx=cv2.convertScaleAbs(cv2.Sobel(bgr,cv2.CV_16S,1,0))
        sy=cv2.convertScaleAbs(cv2.Sobel(bgr,cv2.CV_16S,0,1))
        prompt=cv2.cvtColor(cv2.addWeighted(sx,.5,sy,.5,0),cv2.COLOR_BGR2GRAY)
        prompt=np.repeat(prompt[...,None],3,axis=2)
        combined=np.concatenate([bgr,prompt],axis=2).astype(np.float32)/255
        tensor=torch.from_numpy(combined.transpose(2,0,1).copy()).unsqueeze(0).to(device=self.device,dtype=self.dtype)
        with torch.inference_mode():
            prediction=self.model(tensor).clamp(0,1)[0].permute(1,2,0).float().cpu().numpy()
        # Match upstream's byte conversion before output, rather than retain an unfair float path.
        prediction=(prediction*255).astype(np.uint8)[py:,px:]
        if image.ndim==2:
            return cv2.cvtColor(prediction,cv2.COLOR_BGR2GRAY).astype(np.float32)/255
        return prediction[...,::-1].copy().astype(np.float32)/255

    def run(self, image):
        image=validate_image(image)
        start=time.perf_counter()
        def starts(length):
            if length<=self.tile:
                return [0]
            result=list(range(0,length-self.tile+1,self.tile-self.overlap))
            if result[-1]!=length-self.tile:
                result.append(length-self.tile)
            return result
        output=np.zeros_like(image,dtype=np.float64)
        weight=np.zeros(image.shape[:2],dtype=np.float64)
        for y in starts(image.shape[0]):
            for x in starts(image.shape[1]):
                patch=image[y:y+self.tile,x:x+self.tile]
                restored=self._patch(patch)
                window=np.maximum(np.outer(np.hanning(patch.shape[0]),np.hanning(patch.shape[1])),.05)
                output[y:y+patch.shape[0],x:x+patch.shape[1]]+=restored*(window if image.ndim==2 else window[...,None])
                weight[y:y+patch.shape[0],x:x+patch.shape[1]]+=window
        output=output/(weight if image.ndim==2 else weight[...,None])
        if self.device=='cuda':
            self.torch.cuda.synchronize()
        return RestorationResult(validate_image(np.clip(output,0,1)),'deblurring','docres_tiled',
                                 (time.perf_counter()-start)*1000,self.metadata.copy())


class FixedTrOCR:
    def __init__(self, path='weights/trocr', batch_size=8):
        import torch
        from transformers import TrOCRProcessor, VisionEncoderDecoderModel
        self.torch=torch
        self.device='cuda' if torch.cuda.is_available() else 'cpu'
        self.processor=TrOCRProcessor.from_pretrained(path,local_files_only=True,use_fast=False)
        self.model=VisionEncoderDecoderModel.from_pretrained(path,local_files_only=True).to(self.device).eval()
        self.batch_size=batch_size
        self.metadata={'model':'microsoft/trocr-base-handwritten','path':str(Path(path).resolve()),
                       'device':self.device,'dtype':'float32','num_beams':1,'do_sample':False,
                       'max_new_tokens':96,'batch_size':batch_size,
                       'input':'unaltered line crops replicated to RGB; standard TrOCR processor; no OCR fine tuning'}

    def predict(self, crops):
        predictions=[]
        for start in range(0,len(crops),self.batch_size):
            images=[]
            for crop in crops[start:start+self.batch_size]:
                values=np.rint(np.clip(crop,0,1)*255).astype(np.uint8)
                images.append(Image.fromarray(values).convert('RGB'))
            tensor=self.processor(images=images,return_tensors='pt').pixel_values.to(self.device)
            with self.torch.inference_mode():
                generated=self.model.generate(tensor,num_beams=1,do_sample=False,max_new_tokens=96)
            predictions.extend(self.processor.batch_decode(generated,skip_special_tokens=True))
        return predictions


def normalize_text(text: str) -> str:
    """Primary content CER/WER: lowercase, remove punctuation, collapse whitespace."""
    text=re.sub(r'[^a-z0-9\s]','',text.lower())
    return ' '.join(text.split())


def recognition_metrics(reference_lines, predicted_lines):
    import jiwer
    if len(reference_lines)!=len(predicted_lines):
        raise ValueError('Line correspondence required')
    # Aggregate edit counts, preserving line boundaries rather than align across unrelated lines.
    refs=[normalize_text(line) for line in reference_lines]
    preds=[normalize_text(line) for line in predicted_lines]
    chars=jiwer.process_characters(refs,preds)
    words=jiwer.process_words(refs,preds)
    raw_chars=jiwer.process_characters(reference_lines,predicted_lines)
    raw_words=jiwer.process_words(reference_lines,predicted_lines)
    return {'cer':chars.cer,'wer':words.wer,
            'char_errors':chars.substitutions+chars.deletions+chars.insertions,
            'char_count':chars.hits+chars.substitutions+chars.deletions,
            'word_errors':words.substitutions+words.deletions+words.insertions,
            'word_count':words.hits+words.substitutions+words.deletions,
            'raw_cer':raw_chars.cer,'raw_wer':raw_words.wer}
