"""Offline comparison of image-supported margin framing against V5 cleanup."""
import argparse
import json
from pathlib import Path

from .combination_curve_report import generate


PRESENTATION = {
    'title': 'Six-branch comparison of OCR after G→S cleanup',
    'previous_label': 'V5 white cleanup',
    'current_label': 'Supported margin framing',
    'comparison': 'V5 white cleanup vs image-supported margin framing',
    'figure_name': '01-cleanrows-vs-ocr-safe-cer.png',
    'baseline_description': 'V5 desk-mat and punch-hole cleanup, with V4 as a second baseline',
    'policy_description': 'the left margin of V5 crops when a column of repeated punch holes on confidently identified paper is separate from the text. Detection and isolation stay fixed, and crop width may change',
    'pixel_description': 'Each output is an exact rectangular slice of the V5 crop. The original box and OCR source box are recorded separately. Changing crop width changes the relative text size at the OCR processor input, so hole removal alone cannot explain the gain.',
    'overlay_description': 'V5 whitening mask in red. The actual OCR source box is recorded in cleanup.json under ocr_source_bbox_xyxy.',
    'development_description': 'OCR diagnostics on these development pages informed the choice of policy. The ledger includes failed variants. Final six-branch scores use the compatible V5 cache and exclude development trials from the denominators.',
    'ocr_scope_label': 'Unique new crops relative to the V5 cache in final scoring: ',
}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--study', type=Path, required=True)
    parser.add_argument('--contacts-only', action='store_true')
    args = parser.parse_args()
    target, check = generate(args.study, args.contacts_only, PRESENTATION)
    print(json.dumps({'report': str(target), 'verification': check}, ensure_ascii=False))
