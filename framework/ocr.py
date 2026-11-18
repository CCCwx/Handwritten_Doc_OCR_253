"""Shared fixed handwritten OCR and unchanged pilot text metric policy."""

from pathlib import Path
import re

import numpy as np
from PIL import Image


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
                       'input':'unaltered grayscale/RGB line crops; grayscale replicated to RGB; standard TrOCR processor; no OCR fine tuning'}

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
