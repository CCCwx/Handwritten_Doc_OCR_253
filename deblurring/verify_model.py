"""Compare the local native wrapper with the actual upstream deblurring function.

The original function definitions are executed directly from the checked-out
source, without importing unrelated MBD/dewarping dependencies or changing them.
"""

import ast
from pathlib import Path
import tempfile

import cv2
import numpy as np
import torch

from framework.io import read_image,write_image,write_json
from .models import DocResModel


def definitions(path,names):
    parsed=ast.parse(Path(path).read_text(encoding='utf-8'))
    selected=[node for node in parsed.body if isinstance(node,(ast.FunctionDef,ast.AsyncFunctionDef)) and node.name in names]
    if {node.name for node in selected} != set(names):
        raise ValueError('Upstream function names changed')
    return compile(ast.Module(body=selected,type_ignores=[]),str(path),'exec')


def verify(output='outputs/deblur-study/verification/docres_upstream_equivalence.json'):
    model=DocResModel()
    image=read_image('outputs/deblur-study/prepared/images/writer1-p01-clear.png',grayscale=True)
    # Deliberately non-multiple-of-eight dimensions check both top and left padding.
    patch=image[100:357,150:539]
    namespace={'cv2':cv2,'np':np,'torch':torch,'DEVICE':torch.device(model.device)}
    exec(definitions(model.repo/'data/preprocess/crop_merge_image.py',{'stride_integral'}),namespace)
    exec(definitions(model.repo/'inference.py',{'deblur_prompt','deblurring'}),namespace)
    temp_root=Path('.tmp/model-verification').resolve();temp_root.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=temp_root) as folder:
        source=Path(folder)/'patch.png';write_image(source,patch)
        *_,official=namespace['deblurring'](model.model,str(source))
        # Isolate upstream NumPy FP16 multiplication vs this wrapper's FP32 byte writeback.
        tree=ast.parse((model.repo/'inference.py').read_text(encoding='utf-8'))
        node=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='deblurring')
        code=ast.unparse(node).replace('def deblurring(', 'def deblurring_fp32_writeback(')
        code=code.replace('.cpu().numpy()', '.float().cpu().numpy()')
        exec(compile(code,'upstream_with_only_fp32_writeback','exec'),namespace)
        *_,official_fp32=namespace['deblurring_fp32_writeback'](model.model,str(source))
    expected=cv2.cvtColor(official,cv2.COLOR_BGR2GRAY)
    native=np.rint(model._patch(patch)*255).astype(np.uint8)
    error=int(np.abs(native.astype(int)-expected.astype(int)).max())
    fp32_error=int(np.abs(native.astype(int)-cv2.cvtColor(official_fp32,cv2.COLOR_BGR2GRAY).astype(int)).max())
    report={'test':'exact upstream deblurring function vs native local single-patch wrapper',
            'shape':list(patch.shape),'max_uint8_difference':error,'identical':bool(np.array_equal(native,expected)),
            'allowed_uint8_difference':1,'upstream_fp32_writeback_difference':fp32_error,
            'numeric_note':'Original upstream multiplies NumPy FP16 predictions by 255; local wrapper promotes predictions to FP32 before uint8 writeback',
            'upstream':model.metadata,'scope':'Validates single-patch preprocessing/weights/padding/channels/output, not full-frame vs tiled equivalence'}
    write_json(output,report)
    if error>1 or fp32_error:
        raise AssertionError(f'Unexpected upstream wrapper discrepancy: original={error}, same writeback={fp32_error}')
    print(report,flush=True)


if __name__=='__main__':
    verify()
