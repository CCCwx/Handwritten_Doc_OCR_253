"""Offline comparison of image-supported margin framing against V5 cleanup."""
import argparse
import json
from pathlib import Path

from .combination_curve_report import generate


PRESENTATION = {
    'title': 'G→S 清理退化修复：六分支对比',
    'previous_label': 'V5 white cleanup',
    'current_label': 'Supported margin framing',
    'comparison': 'V5 white cleanup vs image-supported margin framing',
    'figure_name': '01-cleanrows-vs-ocr-safe-cer.png',
    'baseline_description': 'V5行框内桌垫和孔洞清理；另列V4作为第二基线',
    'policy_description': '保留V5清理，对可信纸面上有重复孔列且与正文安全分离的左边距作图像支持的切片；检测及隔离不变，裁图宽度会改变',
    'pixel_description': '输出保留原V5裁图的精确矩形子片，不插值、不合成文字；原框与输出源坐标框分开记录。OCR处理器不变，但裁幅变窄会改变其内部文字缩放，收益不能只归因为去孔。',
    'overlay_description': '原V5白化覆盖图（红色）；实际OCR裁幅另见cleanup.json的ocr_source_bbox_xyxy及下方裁图，宽度可改变',
    'development_description': '本轮明确使用了开发性OCR诊断。所有失败变体均保留；最终策略由已见数据的诊断结果选定，不是盲测或独立泛化验证。最终六分支从V5兼容缓存重新计分，诊断不加入主表分母。',
    'ocr_scope_label': '最终六分支计分相对V5缓存的新增唯一裁图',
}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--study', type=Path, required=True)
    parser.add_argument('--contacts-only', action='store_true')
    args = parser.parse_args()
    target, check = generate(args.study, args.contacts_only, PRESENTATION)
    print(json.dumps({'report': str(target), 'verification': check}, ensure_ascii=False))
