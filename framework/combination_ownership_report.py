"""Offline six-branch comparison against the frozen curved-row baseline."""
import argparse
import json
from pathlib import Path

from .combination_curve_report import generate


PRESENTATION = {
    'title': '背景假行与跨行笔画修复：六分支对比',
    'previous_label': 'Previous curved extraction',
    'current_label': 'Candidate review + connected ink',
    'comparison': 'previous curve vs background / connected-ink revision',
    'figure_name': '01-curve-vs-ownership-cer.png',
    'baseline_description': '上一轮曲线行与首词修复',
    'policy_description': '图像支持的候选行复核与跨行连通笔画归属',
}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--study', type=Path, required=True)
    parser.add_argument('--contacts-only', action='store_true')
    args = parser.parse_args()
    target, check = generate(args.study, args.contacts_only, PRESENTATION)
    print(json.dumps({'report': str(target), 'verification': check}, ensure_ascii=False))
