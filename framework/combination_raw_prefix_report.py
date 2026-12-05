"""Offline raw-prefix framing comparison against V6 and historical V4."""
import argparse
import json
from pathlib import Path

from .combination_curve_report import generate


PRESENTATION = {
    'title': 'Six-branch comparison of raw line prefixes',
    'previous_label': 'V6 hole-supported framing',
    'current_label': 'Paper-exterior prefix framing',
    'comparison': 'V6 vs paper-exterior prefix framing',
    'figure_name': '01-ocr-safe-vs-raw-prefix-cer.png',
    'baseline_description': 'V6 punch-hole margin slicing, with V4 as a second baseline',
    'policy_description': 'the left-margin rule to accept observed texture outside a reliable paper boundary in the proposed discard region. All existing ink and boundary safeguards still apply, including on pages without a hole column',
    'pixel_description': 'The detector, line isolation and whitening policy are fixed. Outputs are exact slices of V6 pixels. The change in width alters relative text size inside the fixed OCR processor. No text is synthesized or rewritten.',
    'overlay_description': 'Existing whitening mask in red. See cleanup.json and the crops below for the OCR source box and evidence used to slice the margin.',
    'development_description': 'Development used OCR feedback on previously seen pages. All control arms and failures are recorded. One diagnostic call decoded two new RGB inputs. A separate final call decoded both again. Four decodes therefore cover two unique inputs. Diagnostic and final denominators, calls and timings are reported separately.',
    'ocr_scope_label': 'Unique new crops relative to the V6 cache in final scoring: ',
}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--study', type=Path, required=True)
    parser.add_argument('--contacts-only', action='store_true')
    args = parser.parse_args()
    target, check = generate(args.study, args.contacts_only, PRESENTATION)
    print(json.dumps({'report': str(target), 'verification': check}, ensure_ascii=False))
