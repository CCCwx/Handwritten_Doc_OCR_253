"""Offline six-branch comparison against the frozen curved-row baseline."""
import argparse
import json
from pathlib import Path

from .combination_curve_report import generate


PRESENTATION = {
    'title': 'Six-branch comparison of background detections and cross-line strokes',
    'previous_label': 'Previous curved extraction',
    'current_label': 'Candidate review + connected ink',
    'comparison': 'previous curve vs background / connected-ink revision',
    'figure_name': '01-curve-vs-ownership-cer.png',
    'baseline_description': 'the previous version for curved lines and leading words',
    'policy_description': 'image-based review of candidate lines and assignment of connected strokes shared by neighboring lines',
}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--study', type=Path, required=True)
    parser.add_argument('--contacts-only', action='store_true')
    args = parser.parse_args()
    target, check = generate(args.study, args.contacts_only, PRESENTATION)
    print(json.dumps({'report': str(target), 'verification': check}, ensure_ascii=False))
