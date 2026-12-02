"""Summary of the salt-model study: table (markdown + figure) of final errors, 2 models x 3 starts x 5 methods.

  python fmfwi/salt_summary.py   ->  outputs/salt_summary.md, outputs/salt_summary.png
"""
import json
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
CASES = [('seam', 'SEAM', ROOT / 'outputs/runs_seam'), ('bp2004', 'BP 2004', ROOT / 'outputs/runs_bp2004')]
STARTS = [('const', 'Constant'), ('lin', '1-D gradient'), ('smooth', 'Smoothed')]
METHODS = [('l2', 'L2'), ('seislm', 'SeisLM (paper)'), ('n4', 'N4'), ('n5', 'N5'), ('n124', 'N1+N2+N4')]
COLORS = ['#E8A33D', '#0F2A43', '#8E6CC2', '#3D5A80', '#2A9D8F']


def result(d):
    rows = [json.loads(l) for l in (d / 'history.jsonl').read_text().splitlines() if l.strip()]
    it = [r for r in rows if r['type'] == 'iter']
    s2 = [r for r in rows if r['type'] == 'segment_end' and r['seg'] == 's2']
    return it[0]['rms_rel'], (s2[-1]['rms_rel'] if s2 else None)


R = {}
for c, _, rd in CASES:
    for s, _ in STARTS:
        for m, _ in METHODS:
            d = rd / f'{c}_{s}_{m}'
            if (d / 'history.jsonl').exists():
                R[(c, s, m)] = result(d)

lines = ['# Salt-model study: final RMS relative velocity error (lower is better)', '',
         '| Model | Start (start error) | ' + ' | '.join(l for _, l in METHODS) + ' | Best |',
         '|' + '---|' * (len(METHODS) + 3)]
for c, cl, _ in CASES:
    for s, sl in STARTS:
        vals = [R.get((c, s, m), (None, None)) for m, _ in METHODS]
        start = next((v[0] for v in vals if v[0] is not None), float('nan'))
        fin = [v[1] for v in vals]
        best = int(np.nanargmin([np.nan if f is None else f for f in fin]))
        cells = [('**%.4f**' if i == best else '%.4f') % f if f is not None else '-' for i, f in enumerate(fin)]
        lines.append(f'| {cl} | {sl} ({start:.4f}) | ' + ' | '.join(cells) + f' | {METHODS[best][1]} |')
lines += ['', 'Single run per setting. Differences of about 0.002 or less are within run-to-run variation '
          '(see the Marmousi/Overthrust repeats in plan.md).']
(ROOT / 'outputs/salt_summary.md').write_text('\n'.join(lines) + '\n', encoding='utf-8')

fig, axs = plt.subplots(2, 3, figsize=(14, 6.6))
for i, (c, cl, _) in enumerate(CASES):
    for j, (s, sl) in enumerate(STARTS):
        a = axs[i, j]
        fin = [R.get((c, s, m), (None, None))[1] for m, _ in METHODS]
        start = next((R[(c, s, m)][0] for m, _ in METHODS if (c, s, m) in R), None)
        b = a.bar(range(len(METHODS)), [f or 0 for f in fin], color=COLORS)
        a.bar_label(b, labels=[f'{f:.3f}' if f else '' for f in fin], fontsize=8)
        if start:
            a.axhline(start, color='k', ls='--', lw=1); a.text(4.45, start, ' start', va='center', fontsize=8)
        lo = min(f for f in fin if f) * 0.9
        a.set_ylim(lo, max(max(f for f in fin if f), start or 0) * 1.04)
        a.set_xticks(range(len(METHODS)), [l for _, l in METHODS], fontsize=8, rotation=20)
        a.set_title(f'{cl}, start: {sl}', fontsize=11)
        a.spines[['top', 'right']].set_visible(False)
    axs[i, 0].set_ylabel('final RMS relative error')
fig.suptitle('Salt-model study: final error per method (lower is better; dashed = starting model)', fontsize=12)
fig.tight_layout(); fig.savefig(ROOT / 'outputs/salt_summary.png', dpi=140)
print('\n'.join(lines))
