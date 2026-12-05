"""Offline fixed-crop cleanup comparison against the ownership baseline."""
import argparse
import json
from pathlib import Path

from .combination_curve_report import generate


PRESENTATION = {
    'title': 'Six-branch comparison of desk-mat and punch-hole removal inside line crops',
    'previous_label': 'Previous ownership extraction',
    'current_label': 'Conservative fixed-crop cleanup',
    'comparison': 'previous ownership vs conservative fixed-crop cleanup',
    'figure_name': '01-ownership-vs-cleanrows-cer.png',
    'baseline_description': 'the previous version with background rejection and cross-line stroke assignment',
    'policy_description': 'the masks for desk-mat texture and repeated punch holes inside fixed line boxes. The boxes, crop dimensions and sampling remain fixed',
}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--study', type=Path, required=True)
    parser.add_argument('--contacts-only', action='store_true')
    args = parser.parse_args()
    target, check = generate(args.study, args.contacts_only, PRESENTATION)
    print(json.dumps({'report': str(target), 'verification': check}, ensure_ascii=False))
