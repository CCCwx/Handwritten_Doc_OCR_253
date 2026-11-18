"""Persistent, local-only DocRes deblur and fixed TrOCR inference."""

import importlib.util
from pathlib import Path
import re
import subprocess
import time

import numpy as np
from PIL import Image

from framework.contracts import RestorationResult, validate_image
from framework.provenance import source_revision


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
        self.metadata={'architecture_revision':source_revision(self.repo),'weights':str(Path(weights).resolve()),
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


# Compatibility exports: existing deblurring callers retain the same objects.
from framework.ocr import FixedTrOCR, normalize_text, recognition_metrics
