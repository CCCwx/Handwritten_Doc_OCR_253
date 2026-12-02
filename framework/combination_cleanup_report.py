"""Offline fixed-crop cleanup comparison against the ownership baseline."""
import argparse
import json
from pathlib import Path

from .combination_curve_report import generate


PRESENTATION = {
    'title': '行内桌垫与孔洞清理：六分支对比',
    'previous_label': 'Previous ownership extraction',
    'current_label': 'Conservative fixed-crop cleanup',
    'comparison': 'previous ownership vs conservative fixed-crop cleanup',
    'figure_name': '01-ownership-vs-cleanrows-cer.png',
    'baseline_description': '上一轮背景假行与跨行笔画修复',
    'policy_description': '固定行框内、由图像支持的桌垫与重复孔洞掩码，行框、尺寸和采样保持不变',
}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--study', type=Path, required=True)
    parser.add_argument('--contacts-only', action='store_true')
    args = parser.parse_args()
    target, check = generate(args.study, args.contacts_only, PRESENTATION)
    print(json.dumps({'report': str(target), 'verification': check}, ensure_ascii=False))
