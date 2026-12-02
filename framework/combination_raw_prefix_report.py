"""Offline raw-prefix framing comparison against V6 and historical V4."""
import argparse
import json
from pathlib import Path

from .combination_curve_report import generate


PRESENTATION = {
    'title': 'raw行首漏识修复：六分支对比',
    'previous_label': 'V6 hole-supported framing',
    'current_label': 'Paper-exterior prefix framing',
    'comparison': 'V6 vs paper-exterior prefix framing',
    'figure_name': '01-ocr-safe-vs-raw-prefix-cer.png',
    'baseline_description': 'V6孔列边距切片；另列V4作为第二基线',
    'policy_description': '在现有全部安全否决之上，允许拟丢弃前缀中的实际可信纸外杂物支持左边距切片；不要求一定有孔列',
    'pixel_description': '原检测、隔离和白化不变；最终裁图是V6裁图的精确源像素子片。宽度变化会改变固定OCR处理器内部的文字相对缩放，不合成或改写文字。',
    'overlay_description': '原白化覆盖图（红色）；实际OCR源坐标框和触发证据另见cleanup.json及下方裁图',
    'development_description': '本轮明确采用OCR指导的已见数据开发，单候选与全部对照/失败原样保留。开发诊断一次解码2个新RGB输入，最终一次调用重复识别同2个输入；两阶段共解码4张次，不同新RGB输入仍只有2个。诊断和最终六分支的分母、调用及计时分开；没有盲测或新页面验证。',
    'ocr_scope_label': '最终六分支计分相对V6缓存的新增唯一裁图',
}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--study', type=Path, required=True)
    parser.add_argument('--contacts-only', action='store_true')
    args = parser.parse_args()
    target, check = generate(args.study, args.contacts_only, PRESENTATION)
    print(json.dumps({'report': str(target), 'verification': check}, ensure_ascii=False))
