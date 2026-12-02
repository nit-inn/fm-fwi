"""Write and execute the results notebooks (notebooks/0*.ipynb) from the saved run outputs.

The inversions themselves ran as scripts in cluster jobs (python -m fmfwi.invert ...); these notebooks show the
exact commands that ran and load the real saved outputs (outputs/runs*, data/models) to redraw every figure and table.
Run with the deck venv:  python reporting/build_notebooks.py
"""
from pathlib import Path
import nbformat as nbf
from nbclient import NotebookClient

ROOT = Path(__file__).resolve().parents[1]
NB = ROOT / 'notebooks'
NB.mkdir(exist_ok=True)

SETUP = '''%matplotlib inline
import json, re, sys
from pathlib import Path
import numpy as np
import matplotlib.pyplot as plt
ROOT = next(p for p in [Path.cwd(), *Path.cwd().parents] if (p / 'outputs' / 'runs').exists())
sys.path.insert(0, str(ROOT / 'fmfwi'))
plt.rcParams.update({'figure.dpi': 110, 'axes.spines.top': False, 'axes.spines.right': False})

def hist(run_dir):
    rows = [json.loads(l) for l in (Path(run_dir) / 'history.jsonl').read_text().splitlines() if l.strip()]
    return ([r for r in rows if r['type'] == 'iter'], [r for r in rows if r['type'] == 'eval'],
            [r for r in rows if r['type'] == 'segment_end'])

def final(run_dir, stage='s2'):
    seg = hist(run_dir)[2]
    pick = [r for r in seg if (r['seg'] == stage if stage == 's2' else r['seg'].startswith('s1'))]
    return pick[-1]['rms_rel'] if pick else None

def show_job(name, grep='fmfwi'):
    """Print the commands of a cluster job file exactly as they ran."""
    txt = (ROOT / 'cluster_jobs' / name).read_text()
    print(f'--- cluster_jobs/{name}')
    for line in txt.splitlines():
        if grep in line or line.startswith('# EST') or line.startswith('# ') and 'job' not in line.lower():
            print(line)

def table(rows, header):
    w = [max(len(str(x)) for x in col) for col in zip(header, *rows)]
    print(' | '.join(str(h).ljust(n) for h, n in zip(header, w)))
    print('-+-'.join('-' * n for n in w))
    for r in rows:
        print(' | '.join(str(x).ljust(n) for x, n in zip(r, w)))
print('project root:', ROOT)'''


def md(s):
    return nbf.v4.new_markdown_cell(s.strip())


def code(s):
    return nbf.v4.new_code_cell(s.strip())


NOTEBOOKS = {}

# ----------------------------------------------------------------------------------------------- 01
NOTEBOOKS['01_method_and_setup'] = [
    md('''# 01 · Method and set-up
Foundation Model-Assisted FWI (Alfarhan et al. 2026, arXiv 2608.05763), our own PyTorch implementation.

**How the experiments ran.** Every inversion ran as a Python script inside a cluster job
(`python -m fmfwi.invert ...`, Slurm queue runner on the institute GPUs). This notebook shows the method code and
experiment settings exactly as they ran, and the gradient checks from the job logs.'''),
    code(SETUP),
    md('## Experiment settings (`fmfwi/core.py`, `CONFIGS`)'),
    code('''src = (ROOT / 'fmfwi' / 'core.py').read_text()
print(src[src.index('# Experiment settings'):src.index('def load_case')])'''),
    md('''## The feature misfit: frozen SeisLM encoder
Each trace is standardized, copied into the three channels (Z, N, E) and passed through the frozen encoder;
the misfit is the squared distance between features of modelled and observed traces.'''),
    code('''import ast
def show_def(path, name):
    s = (ROOT / path).read_text(); tree = ast.parse(s)
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.ClassDef)) and node.name == name:
            print(ast.get_source_segment(s, node)); print(); return
show_def('fmfwi/core.py', 'standardize'); show_def('fmfwi/core.py', 'inputs'); show_def('fmfwi/core.py', 'features')'''),
    md('## Two-stage schedule and our extensions (`fmfwi/invert.py`, `build_segments`)'),
    code('''show_def('fmfwi/invert.py', 'build_segments'); show_def('fmfwi/invert.py', 'lowpass')'''),
    md('## Early-arrival mask used in stage 1'),
    code('''show_def('fmfwi/core.py', 'early_arrival_mask')'''),
    md('## Velocity models (true and starting) used in all 2-D experiments'),
    code('''cases = [('marmousi', 'Marmousi', 15), ('overthrust2d', '2-D Overthrust', 25)]
fig, axs = plt.subplots(2, 2, figsize=(12, 5.5))
for i, (f, t, dx) in enumerate(cases):
    z = np.load(ROOT / 'data/models' / f'{f}.npz'); vt, v0 = z['v_true'], z['v_init']; nw = int(z['n_water'])
    err = np.sqrt(np.mean(((v0 - vt)[nw:] / vt[nw:]) ** 2))
    for j, (v, s) in enumerate([(vt, 'true'), (v0, f'start (error {err:.3f})')]):
        im = axs[i, j].imshow(v / 1000, cmap='jet', aspect='auto', vmin=1.5, vmax=5.5,
                              extent=[0, v.shape[1] * dx / 1000, v.shape[0] * dx / 1000, 0])
        axs[i, j].set_title(f'{t}: {s}'); axs[i, j].set_ylabel('depth (km)')
fig.colorbar(im, ax=axs, label='velocity (km/s)'); plt.show()'''),
    md('''## Gradient checks (job logs)
Adjoint gradient compared with a central finite difference along a random smooth direction.
`100_fwi_smoke` (L2 and feature loss, float32), `101_fwi_gradcheck` (feature loss, float32, several step sizes),
`102_fwi_gradcheck64` (feature loss in float64). A ratio of 1 means the gradient is correct.'''),
    code('''for f in ['100_fwi_smoke.log', '101_fwi_gradcheck.log', '102_fwi_gradcheck64.log']:
    p = ROOT / 'outputs/runs/logs' / f
    print(f'===== {f}')
    for line in p.read_text().splitlines():
        if 'ratio' in line or line.startswith('#####') or line.startswith('==') or 'replicate' in line:
            print(line.strip())
    print()'''),
    md('''**Reading:** the L2 gradient matches finite differences to 0.01 % (ratio 1.0001 Marmousi, 1.0004 Overthrust).
For the feature loss, float32 finite differences are noisy (large steps leave the linear range, small steps hit
round-off), so the check was repeated in float64: ratio 0.999 (Marmousi) and 1.008 (Overthrust) at the smallest
step, i.e. the gradient through the encoder is correct.'''),
]

# ----------------------------------------------------------------------------------------------- 02
NOTEBOOKS['02_1d_experiments'] = [
    md('''# 02 · 1-D experiments
1. The paper's 1-D test (Sec. 3.1): misfit landscapes of a two-event trace under time shifts (paper Fig. 3) and the
   layer-by-layer shift test on a Marmousi gather (paper Fig. 4). Script `fmfwi/diagnostics.py`.
2. Our 1-D inversion test: three arrival times inverted from 200 random starts with every method.
   Script `fmfwi/oned_r2.py`.'''),
    code(SETUP),
    md('## Commands that ran'),
    code('''show_job('cluster3_121_fwi_l2_diag.job', grep='diagnostics')
show_job('cluster3_320_fwi_r2_oned.job', grep='oned_r2')'''),
    md('## Paper Fig. 3: misfit landscapes (`outputs/runs/diagnostics/fig3.npz`)'),
    code('''z = np.load(ROOT / 'outputs/runs/diagnostics/fig3.npz'); sh = z['shifts_ms']
print('arrays:', z.files, '| grid', len(sh), 'x', len(sh), 'shifts', sh[0], '...', sh[-1], 'ms')
fig, axs = plt.subplots(1, 3, figsize=(14, 4.2))
for a, k, t in zip(axs, ['l2', 'seislm', 'random'], ['Data L2 misfit', 'Pretrained SeisLM features', 'Random-weight encoder']):
    im = a.imshow(z[k] / z[k].max(), cmap='RdBu_r', origin='lower', extent=[sh[0], sh[-1], sh[0], sh[-1]])
    a.set_title(t); a.set_xlabel('shift of event 1 (ms)')
axs[0].set_ylabel('shift of event 2 (ms)'); fig.colorbar(im, ax=axs, label='normalized misfit'); plt.show()'''),
    md('## Cut through the landscapes: how far does the misfit keep rising?'),
    code('''def monotone_range(x, y):
    c = int(np.argmin(np.abs(x))); r = c
    while r + 1 < len(y) and y[r + 1] >= y[r]: r += 1
    l = c
    while l - 1 >= 0 and y[l - 1] >= y[l]: l -= 1
    return min(x[r] - x[c], x[c] - x[l])
mid = int(np.argmin(np.abs(sh))); per = sh / (1000 / 3.0)
plt.figure(figsize=(7, 4))
for k, lab in [('l2', 'data L2'), ('seislm', 'pretrained SeisLM'), ('random', 'random weights')]:
    y = z[k][:, mid] / z[k][:, mid].max()
    plt.plot(per, y, lw=2, label=f'{lab}: rises up to {monotone_range(per, y):.2f} periods')
plt.axvspan(-0.5, 0.5, color='0.92'); plt.xlabel('time shift of one event (periods)'); plt.ylabel('normalized misfit')
plt.legend(frameon=False); plt.show()'''),
    md('## Paper Fig. 4: layer-by-layer shift test (`fig4.npz`)'),
    code('''z4 = np.load(ROOT / 'outputs/runs/diagnostics/fig4.npz'); s4 = z4['shifts_periods']; layers = z4['layers']
fig, axs = plt.subplots(1, 2, figsize=(13, 4), sharey=True)
cols = plt.cm.viridis(np.linspace(0.1, 0.85, len(layers)))
for a, k, t in zip(axs, ['pretrained_replicate', 'random_replicate'], ['Pretrained encoder', 'Random-weight encoder']):
    a.plot(s4, z4['l2'] / z4['l2'].max(), ':', color='orange', lw=2, label='data L2')
    for j, L in enumerate(layers):
        a.plot(s4, z4[k][j] / z4[k][j].max(), color=cols[j], label='conv/proj' if L == 0 else f'block {L}')
    a.set_title(t); a.set_xlabel('rigid time shift (periods)')
axs[0].set_ylabel('normalized distance'); axs[1].legend(frameon=False, fontsize=8, ncol=2); plt.show()'''),
    md('''## Our 1-D inversion test (`oned_r2.json`)
One trace with three 3 Hz pulses; unknowns = the three arrival times; 200 random starts per method; same two-stage
schedule. Success = all three times within ¼ period (83 ms).'''),
    code('''R = json.loads((ROOT / 'outputs/runs/diagnostics/oned_r2.json').read_text())['results']
names = [('l2', 'L2'), ('seislm', 'SeisLM (paper)'), ('hybrid', 'Hybrid (paper)'), ('n1', 'N1'), ('n2', 'N2'),
         ('n4', 'N4'), ('n5', 'N5'), ('n124', 'N1+N2+N4'), ('n1l2', 'Control: N1 with L2')]
rows = [[lab] + [f"{100 * R[c][k]['success']:.1f} %" for c in ['clean_R2.5', 'clean_R4', 'noisy_R2.5']]
        + [f"{R['clean_R4'][k]['median_ms']:.0f}", f"{R['clean_R4'][k]['p90_ms']:.0f}"] for k, lab in names]
table(rows, ['method', 'success ±2.5 per.', 'success ±4 per.', 'success noisy', 'median err ±4 (ms)', '90th pct ±4 (ms)'])'''),
    code('''x = np.arange(len(names)); w = 0.38
plt.figure(figsize=(12, 4))
plt.bar(x - w / 2, [100 * R['clean_R2.5'][k]['success'] for k, _ in names], w, label='starts up to ±2.5 periods')
plt.bar(x + w / 2, [100 * R['clean_R4'][k]['success'] for k, _ in names], w, label='starts up to ±4 periods')
plt.xticks(x, [l for _, l in names], rotation=20); plt.ylabel('success rate (%)'); plt.legend(frameon=False); plt.show()'''),
    md('## Log of the run'),
    code('''print((ROOT / 'outputs/runs/logs/oned_r2.log').read_text()[-3000:])'''),
]

# ----------------------------------------------------------------------------------------------- 03
NOTEBOOKS['03_2d_replication'] = [
    md('''# 03 · 2-D replication: Marmousi and Overthrust
L2, the paper's SeisLM feature misfit and the paper's hybrid in stage 1; L2 on the full data in stage 2;
100 + 100 L-BFGS iterations. Outputs: `outputs/runs/<model>_<loss>/`.'''),
    code(SETUP),
    md('## Commands that ran (final versions of the jobs)'),
    code('''for j in ['cluster3_121_fwi_l2_diag.job', 'cluster3_120_fwi_marm_ot_seislm.job',
          'cluster2_120_fwi_marm_hyb_va.job', 'cluster2_123_fwi_ot_hyb_va_l2.job', 'cluster_123_fwi_ot_vb_vab_seislm.job']:
    show_job(j, grep='fmfwi.invert'); print()'''),
    md('## Results against the paper'),
    code('''paper = {('marm', 'l2'): '≈0.155 after stage 1', ('marm', 'seislm'): '≈0.08', ('marm', 'hybrid'): '≈0.08',
         ('ot', 'l2'): '≈0.21', ('ot', 'seislm'): '≈0.097', ('ot', 'hybrid'): '≈0.135'}
rows = []
for c, cn in [('marm', 'Marmousi'), ('ot', 'Overthrust')]:
    for k in ['l2', 'seislm', 'hybrid']:
        d = ROOT / 'outputs/runs' / f'{c}_{k}'
        rows.append([cn, k, f"{hist(d)[0][0]['rms_rel']:.3f}", f"{final(d, 's1'):.3f}", f"{final(d):.3f}", paper[(c, k)]])
table(rows, ['model', 'stage-1 loss', 'start', 'after stage 1', 'final', 'paper'])'''),
    md('## Error vs iteration (dashed line: start of stage 2)'),
    code('''fig, axs = plt.subplots(1, 2, figsize=(13, 4))
for a, (c, cn) in zip(axs, [('marm', 'Marmousi'), ('ot', 'Overthrust')]):
    for k, col in [('l2', 'orange'), ('seislm', 'teal'), ('hybrid', 'purple')]:
        it = hist(ROOT / 'outputs/runs' / f'{c}_{k}')[0]
        a.plot([r['it'] for r in it], [r['rms_rel'] for r in it], color=col, lw=2, label=k)
    a.axvline(100, color='gray', ls='--'); a.set_title(cn); a.set_xlabel('iteration'); a.set_ylabel('RMS relative error')
    a.legend(frameon=False)
plt.show()'''),
    md('## Final velocity models'),
    code('''for c, f, dx, vmax in [('marm', 'marmousi', 15, 5.5), ('ot', 'overthrust2d', 25, 6.0)]:
    z = np.load(ROOT / 'data/models' / f'{f}.npz'); vt, v0 = z['v_true'], z['v_init']
    panels = [('true', vt), ('start', v0)] + [(f'{k} -> L2 (final {final(ROOT / "outputs/runs" / f"{c}_{k}"):.3f})',
              np.load(ROOT / 'outputs/runs' / f'{c}_{k}' / 'v_end_s2.npy')) for k in ['l2', 'seislm', 'hybrid']]
    fig, axs = plt.subplots(3, 2, figsize=(12, 7.5)); axs = axs.ravel(); axs[-1].axis('off')
    for a, (t, v) in zip(axs, panels):
        im = a.imshow(v / 1000, cmap='jet', vmin=1.5, vmax=vmax, aspect='auto',
                      extent=[0, v.shape[1] * dx / 1000, v.shape[0] * dx / 1000, 0]); a.set_title(t, fontsize=10)
    fig.colorbar(im, ax=axs.tolist(), label='km/s'); plt.show()'''),
    md('## Stage-1 mask check (early arrivals kept, later arrivals tapered off)'),
    code('''m = np.load(ROOT / 'outputs/runs/ot_seislm/mask_check.npz')
d, mk = m['d_obs'].astype(float), m['mask'].astype(float)
fig, axs = plt.subplots(1, 2, figsize=(11, 4))
clip = np.percentile(np.abs(d[1]), 99)
axs[0].imshow(d[1].T, cmap='gray', vmin=-clip, vmax=clip, aspect='auto'); axs[0].set_title('observed gather (middle shot)')
axs[1].imshow((d[1] * mk[1]).T, cmap='gray', vmin=-clip, vmax=clip, aspect='auto'); axs[1].set_title('after the early-arrival mask')
for a in axs: a.set_xlabel('receiver'); a.set_ylabel('time sample')
plt.show()'''),
]

# ----------------------------------------------------------------------------------------------- 04
NOTEBOOKS['04_extensions_2d'] = [
    md('''# 04 · Our extensions in 2-D, and the repeats
N1 frequency continuation, N2 multi-layer features, N4 gradual stage 2, N5 adaptive switch, N1+N2+N4, and the
control (N1 schedule with L2). Reference: our run of the paper's SeisLM workflow with identical settings.'''),
    code(SETUP),
    md('## Commands that ran'),
    code('''for j in ['cluster_310_fwi_r2_marm_n1.job', 'cluster_311_fwi_r2_marm_n2n4.job', 'cluster2_310_fwi_r2_ot_n1.job',
          'cluster2_311_fwi_r2_ot_n2n4.job', 'cluster3_310_fwi_r2_n5.job', 'cluster3_311_fwi_r2_n124.job']:
    show_job(j, grep='fmfwi.invert')'''),
    md('## Final errors and difference from the paper\'s method'),
    code('''meth = [('l2', 'L2'), ('seislm', 'SeisLM (paper)'), ('r2_n1', 'N1'), ('r2_n1l2', 'Control: N1 with L2'), ('r2_n2', 'N2'),
        ('r2_n4', 'N4'), ('r2_n5', 'N5'), ('r2_n124', 'N1+N2+N4')]
F = {(c, k): final(ROOT / 'outputs/runs' / f'{c}_{k}') for c in ['marm', 'ot'] for k, _ in meth}
rows = [[lab, f"{F[('marm', k)]:.4f}", f"{F[('marm', k)] - F[('marm', 'seislm')]:+.4f}",
         f"{F[('ot', k)]:.4f}", f"{F[('ot', k)] - F[('ot', 'seislm')]:+.4f}"] for k, lab in meth]
table(rows, ['method', 'Marmousi', 'Δ vs paper', 'Overthrust', 'Δ vs paper'])'''),
    code('''x = np.arange(len(meth)); w = 0.38
plt.figure(figsize=(12, 4))
plt.bar(x - w / 2, [F[('marm', k)] for k, _ in meth], w, label='Marmousi (start 0.141)')
plt.bar(x + w / 2, [F[('ot', k)] for k, _ in meth], w, label='Overthrust (start 0.172)')
plt.xticks(x, [l for _, l in meth], rotation=20); plt.ylabel('final RMS relative error'); plt.legend(frameon=False); plt.show()'''),
    md('## Error vs iteration'),
    code('''fig, axs = plt.subplots(1, 2, figsize=(13, 4))
for a, c in zip(axs, ['marm', 'ot']):
    for k, lab in meth:
        it = hist(ROOT / 'outputs/runs' / f'{c}_{k}')[0]
        a.plot([r['it'] for r in it], [r['rms_rel'] for r in it], lw=1.5, label=lab)
    a.set_title({'marm': 'Marmousi', 'ot': 'Overthrust'}[c]); a.set_xlabel('iteration'); a.set_ylabel('RMS relative error')
axs[1].legend(frameon=False, fontsize=8); plt.show()'''),
    md('## N5: where the adaptive switch left stage 1'),
    code('''for c in ['marm', 'ot']:
    seg = hist(ROOT / 'outputs/runs' / f'{c}_r2_n5')[2]
    s1 = [r for r in seg if r['seg'] == 's1'][-1]
    print(f"{c}: stage 1 ended at iteration {s1['it']} ({s1['message']}), error {s1['rms_rel']:.4f}")'''),
    md('## Overthrust final models: paper\'s method vs our variants'),
    code('''z = np.load(ROOT / 'data/models/overthrust2d.npz')
panels = [('true', z['v_true'])] + [(f'{lab} ({F[("ot", k)]:.3f})', np.load(ROOT / 'outputs/runs' / f'ot_{k}' / 'v_end_s2.npy'))
                                     for k, lab in [('seislm', 'SeisLM (paper)'), ('r2_n4', 'N4'), ('r2_n5', 'N5'), ('r2_n124', 'N1+N2+N4')]]
fig, axs = plt.subplots(3, 2, figsize=(12, 7.5)); axs = axs.ravel(); axs[-1].axis('off')
for a, (t, v) in zip(axs, panels):
    im = a.imshow(v / 1000, cmap='jet', vmin=1.5, vmax=6.0, aspect='auto', extent=[0, v.shape[1] * 0.025, v.shape[0] * 0.025, 0])
    a.set_title(t, fontsize=10)
fig.colorbar(im, ax=axs.tolist(), label='km/s'); plt.show()'''),
    md('''## Repeats from perturbed starting models
SeisLM, N5 and N1+N2+N4 from 2 perturbed starting models (`--init_seed 1|2`: 3 % smooth random perturbation).'''),
    code('''for j in ['cluster_331_fwi_rep_seislm_s1.job', 'cluster3_336_fwi_rep_n124_s2.job']:
    show_job(j, grep='fmfwi.invert')
rows = []
for c, cn in [('marm', 'Marmousi'), ('ot', 'Overthrust')]:
    for k, lab in [('seislm', 'SeisLM (paper)'), ('n5', 'N5'), ('n124', 'N1+N2+N4')]:
        orig = F[(c, k if k == 'seislm' else f'r2_{k}')]
        reps = [final(ROOT / 'outputs/runs' / f'{c}_rep_{k}_s{s}') for s in (1, 2)]
        rows.append([cn, lab, f'{orig:.4f}', f'{reps[0]:.4f}', f'{reps[1]:.4f}'])
table(rows, ['model', 'method', 'original start', 'seed 1', 'seed 2'])'''),
    md('''**Reading:** on Marmousi N1+N2+N4 beats SeisLM from all three starts; on Overthrust the single-run gains do not
hold up from the perturbed starts (N4 was not repeated).'''),
]

# ----------------------------------------------------------------------------------------------- 05
NOTEBOOKS['05_salt_study'] = [
    md('''# 05 · Salt-model study (after Zhao et al. 2022, JGR Solid Earth, e2022JB024483)
SEAM Phase I 2-D salt section and the 2004 BP benchmark (Western Gulf of Mexico part, stand-in for the paper's
Gulf of Mexico model, which is not public). 5 methods × 3 starting models × 2 models = 30 inversions.
Figure types follow the paper: models, error curves, snapshots, final models, velocity profiles,
observed / modelled / residual shot gathers.'''),
    code(SETUP),
    md('## Model preparation (`fmfwi/prepare_seam.py`, `fmfwi/prepare_bp2004.py`) and survey'),
    code('''src = (ROOT / 'fmfwi' / 'core.py').read_text()
print(src[src.index('# SEAM Phase I 2-D salt section'):src.index('def load_case')])
for case in ['seam', 'bp2004']:
    for s in ['smooth', 'const', 'lin']:
        z = np.load(ROOT / 'data/models' / f'{case}_{s}.npz'); f = z['free']
        e = np.sqrt(np.mean(((z['v_init'] - z['v_true'])[f] / z['v_true'][f]) ** 2))
        print(f"{case}_{s}: grid {z['v_true'].shape} at {float(z['h_m'])} m, start error {e:.4f}")'''),
    md('## Commands that ran'),
    code('''show_job('400_seam_smoke.job', grep='fmfwi.invert')
for j in sorted(p.name for p in (ROOT / 'cluster_jobs').glob('41[0-8]_seam_*.job')) + \\
         sorted(p.name for p in (ROOT / 'cluster_jobs').glob('43[0-8]_bp2004_*.job')):
    show_job(j, grep='fmfwi.invert')'''),
    md('## Results table (final RMS relative error; lower is better)'),
    code('''starts = [('const', 'constant'), ('lin', '1-D gradient'), ('smooth', 'smoothed')]
meth = [('l2', 'L2'), ('seislm', 'SeisLM (paper)'), ('n4', 'N4'), ('n5', 'N5'), ('n124', 'N1+N2+N4')]
RES = {}
rows = []
for case, cn in [('seam', 'SEAM'), ('bp2004', 'BP 2004')]:
    for s, sn in starts:
        d0 = ROOT / f'outputs/runs_{case}' / f'{case}_{s}_l2'
        vals = [final(ROOT / f'outputs/runs_{case}' / f'{case}_{s}_{m}') for m, _ in meth]
        RES[(case, s)] = vals
        best = meth[int(np.argmin(vals))][1]
        rows.append([cn, sn, f"{hist(d0)[0][0]['rms_rel']:.4f}"] + [f'{v:.4f}' for v in vals] + [best])
table(rows, ['model', 'start', 'start error'] + [l for _, l in meth] + ['best'])'''),
    code('''from IPython.display import Image, display
display(Image(str(ROOT / 'outputs/salt_summary.png')))'''),
    md('## Figures for each model (regenerated from the saved runs with `fmfwi/plots_fwi.py`)'),
    code('''import plots_fwi as pf
OUT = {}
for case in ['seam', 'bp2004']:
    out = ROOT / 'notebooks' / f'figs_{case}'; out.mkdir(parents=True, exist_ok=True)
    runs = pf.runs_of(ROOT / f'outputs/runs_{case}', case)
    pf.fig_models(case, ['smooth', 'const', 'lin'], out); pf.fig_curves(runs, out)
    for s in ['const', 'lin', 'smooth']:
        pf.fig_finals(case, runs, s, out); pf.fig_profiles(case, runs, s, out)
    OUT[case] = (out, runs)
    print(case, len(runs), 'runs ->', out)'''),
    md('### True and starting models'),
    code('''for case in ['seam', 'bp2004']:
    display(Image(str(OUT[case][0] / 'models.png'), width=760))'''),
    md('### Error and misfit vs iteration'),
    code('''for case in ['seam', 'bp2004']:
    display(Image(str(OUT[case][0] / 'curves.png')))'''),
    md('### Final models, all methods, for each starting model'),
    code('''for case in ['seam', 'bp2004']:
    for s in ['const', 'lin', 'smooth']:
        print(case, s); display(Image(str(OUT[case][0] / f'finals_{s}.png'), width=900))'''),
    md('### Vertical velocity profiles against the true model (paper Fig. 18, 25)'),
    code('''for case in ['seam', 'bp2004']:
    for s in ['lin', 'smooth']:
        display(Image(str(OUT[case][0] / f'profiles_{s}.png'), width=900))'''),
    md('''### Snapshots during the inversion (paper Fig. 12-15) and shot-gather residuals (paper Fig. 26)
Shown for the best result per model and for the paper's method from the same start.'''),
    code('''pick = [('seam', 'lin', 'n5'), ('seam', 'lin', 'seislm'), ('bp2004', 'smooth', 'n124'), ('bp2004', 'smooth', 'seislm')]
for case, s, m in pick:
    out, runs = OUT[case]; d = runs[(s, m)]
    pf.fig_snaps(case, d, s, m, out); pf.fig_gathers(case, d, s, m, out)
    display(Image(str(out / f'snaps_{d.name}.png'), width=900))
    display(Image(str(out / f'gathers_{d.name}.png'), width=900))'''),
    md('''## Reading
- The paper's SeisLM misfit beats L2 in 5 of 6 cases; on SEAM from the 1-D gradient start L2 ends worse than it
  started (cycle skipping) while SeisLM improves.
- Our methods are best in all 6 cases; clear margins: BP 2004 smoothed (N1+N2+N4 0.102 vs 0.115) and SEAM 1-D
  gradient (N5 0.199 vs 0.204). The other margins are ≤ 0.002 (single runs).
- From the constant start no method recovers the salt; on BP 2004 from the 1-D gradient start every method ends
  worse than it started.'''),
]


def build(name, cells):
    nb = nbf.v4.new_notebook()
    nb.cells = cells
    nb.metadata['kernelspec'] = {'name': 'python3', 'display_name': 'Python 3', 'language': 'python'}
    client = NotebookClient(nb, timeout=900, kernel_name='python3', resources={'metadata': {'path': str(NB)}})
    client.execute()
    nbf.write(nb, NB / f'{name}.ipynb')
    n_err = sum(1 for c in nb.cells if c.cell_type == 'code' for o in c.get('outputs', []) if o.get('output_type') == 'error')
    print(f'{name}.ipynb: {len(nb.cells)} cells, errors {n_err}')


if __name__ == '__main__':
    import sys
    only = sys.argv[1:] or list(NOTEBOOKS)
    for k in only:
        build(k, NOTEBOOKS[k])
