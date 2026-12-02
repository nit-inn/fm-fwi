"""Local analysis: figures mirroring the paper (Figs. 3, 4, 6, 7/10, 8/11) plus novelty comparisons and a table.

Reads outputs/runs/<run>/{history.jsonl, v_end_*.npy, grad_first.npy} and outputs/runs/diagnostics/*.npz,
writes outputs/figures/*.png and outputs/results_table.md.
"""
import json
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
RUNS = ROOT / 'outputs/runs'
FIG = ROOT / 'outputs/figures'
FIG.mkdir(parents=True, exist_ok=True)
CASES = {'marm': ('marmousi', 15.0), 'ot': ('overthrust2d', 25.0)}
BASE = [('l2', 'L2', '#E8A33D'), ('seislm', 'SeisLM', '#2A9D8F'), ('hybrid', 'Hybrid', '#8E6CC2')]
NOV = [('seislm', 'SeisLM (paper)', '#2A9D8F'), ('va', 'V-a neighbour ch.', '#D1495B'),
       ('vb', 'V-b depth cont.', '#3D5A80'), ('vab', 'V-ab both', '#7A7A7A')]


def hist(run):
    p = RUNS / run / 'history.jsonl'
    if not p.exists():
        return None
    rows = [json.loads(l) for l in p.read_text().splitlines() if l.strip()]
    return dict(it=[r for r in rows if r['type'] == 'iter'], ev=[r for r in rows if r['type'] == 'eval'],
                seg=[r for r in rows if r['type'] == 'segment_end'])


def model(case):
    return np.load(ROOT / 'data/models' / f'{CASES[case][0]}.npz')


def stage1_end(run):
    d = RUNS / run
    for n in ['v_end_s1.npy', 'v_end_s1c.npy']:
        if (d / n).exists():
            return np.load(d / n)
    return None


def stage2_end(run):
    p = RUNS / run / 'v_end_s2.npy'
    return np.load(p) if p.exists() else None


def curves(case, variants, fname, title):
    fig, ax = plt.subplots(1, 2, figsize=(12, 4.2))
    for key, lab, col in variants:
        h = hist(f'{case}_{key}')
        if h is None:
            continue
        # normalized loss per evaluation, per stage (stage-normalized as in the paper)
        for stage, ls in [('s1', '-'), ('s2', '--')]:
            ev = [e for e in h['ev'] if e['seg'].startswith(stage)]
            if ev:
                J = np.array([e['J'] for e in ev])
                ax[0].plot(np.arange(len(J)), J / J[0], ls, color=col, lw=1.4, label=lab if stage == 's1' else None)
        it = np.array([r['it'] for r in h['it']]); er = np.array([r['rms_rel'] for r in h['it']])
        ax[1].plot(it, er, color=col, lw=1.6, label=lab)
        s2 = [r for r in h['it'] if r['seg'] == 's2']
        if s2:
            i0 = s2[0]['it'] - 1
            ax[1].plot(it[i0], er[i0], 'o', mfc='none', color=col)
    ax[0].set(xlabel='evaluation', ylabel='normalized loss', title='(a) Loss (solid stage 1, dashed stage 2)')
    ax[1].set(xlabel='iteration', ylabel='RMS relative velocity error', title='(b) Velocity error (o = stage 2 start)')
    for a in ax:
        a.grid(alpha=.3); a.legend(frameon=False)
    fig.suptitle(title); fig.tight_layout(); fig.savefig(FIG / fname, dpi=130); plt.close(fig)


def models_grid(case, variants, fname, title):
    m = model(case); dx = CASES[case][1] / 1000
    nz, nx = m['v_true'].shape; ext = [0, nx * dx, nz * dx, 0]
    rows = [(lab, stage1_end(f'{case}_{k}'), stage2_end(f'{case}_{k}')) for k, lab, _ in variants]
    rows = [r for r in rows if r[1] is not None]
    if not rows:
        return
    fig, ax = plt.subplots(len(rows) + 1, 2, figsize=(12, 2.4 * (len(rows) + 1)), squeeze=False)
    kw = dict(cmap='jet', vmin=1.5, vmax=5.5 if case == 'marm' else 6.0, extent=ext, aspect='auto')
    ax[0, 0].imshow(m['v_true'] / 1000, **kw); ax[0, 0].set_title('True')
    ax[0, 1].imshow(m['v_init'] / 1000, **kw); ax[0, 1].set_title('Initial')
    vt = m['v_true']; nw = int(m['n_water'])
    err = lambda v: np.sqrt(np.mean(((v - vt)[nw:] / vt[nw:]) ** 2))
    for i, (lab, v1, v2) in enumerate(rows, 1):
        ax[i, 0].imshow(v1 / 1000, **kw); ax[i, 0].set_title(f'{lab}, stage 1 (err {err(v1):.3f})')
        if v2 is not None:
            im = ax[i, 1].imshow(v2 / 1000, **kw); ax[i, 1].set_title(f'{lab}, stage 2 (err {err(v2):.3f})')
        else:
            ax[i, 1].axis('off')
    for a in ax.flat:
        a.set_xlabel('X [km]'); a.set_ylabel('Z [km]')
    fig.suptitle(title); fig.tight_layout(); fig.savefig(FIG / fname, dpi=110); plt.close(fig)


def gradients(case, fname):
    gs = [(lab, RUNS / f'{case}_{k}' / 'grad_first.npy') for k, lab in [('l2', 'L2'), ('seislm', 'SeisLM')]]
    gs = [(l, np.load(p)) for l, p in gs if p.exists()]
    if not gs:
        return
    m = model(case); dx = CASES[case][1] / 1000; nz, nx = m['v_true'].shape
    fig, ax = plt.subplots(len(gs), 1, figsize=(9, 3 * len(gs)), squeeze=False)
    for a, (lab, g) in zip(ax[:, 0], gs):
        g = g.copy(); g[:int(m['n_water'])] = 0          # water layer is fixed (not updated)
        g = g / np.abs(g).max()
        a.imshow(g, cmap='seismic', vmin=-0.1, vmax=0.1, extent=[0, nx * dx, nz * dx, 0], aspect='auto')
        a.set_title(f'First-iteration gradient: {lab} (g / max|g|)')
    fig.tight_layout(); fig.savefig(FIG / fname, dpi=120); plt.close(fig)


def diagnostics():
    d = RUNS / 'diagnostics'
    if (d / 'fig3.npz').exists():
        z = np.load(d / 'fig3.npz'); s = z['shifts_ms']
        fig, ax = plt.subplots(1, 3, figsize=(14, 4.2))
        for a, k, t in zip(ax, ['l2', 'seislm', 'random'], ['L2 misfit', 'SeisLM feature misfit', 'Random-init feature misfit']):
            im = a.imshow(z[k] / z[k].max(), cmap='RdBu_r', origin='lower', extent=[s[0], s[-1], s[0], s[-1]])
            a.set(title=t, xlabel='time shift wavelet 1 (ms)', ylabel='time shift wavelet 2 (ms)')
        fig.colorbar(im, ax=ax, shrink=0.8); fig.savefig(FIG / 'fig3_shift_landscapes.png', dpi=120); plt.close(fig)
    if (d / 'fig4.npz').exists():
        z = np.load(d / 'fig4.npz'); s = z['shifts_periods']; layers = z['layers']
        keys = ['pretrained_replicate', 'random_replicate', 'pretrained_neighbor', 'random_neighbor']
        fig, ax = plt.subplots(1, 4, figsize=(18, 4), sharey=True)
        cols = plt.cm.viridis(np.linspace(0.15, 0.9, len(layers)))
        for a, k in zip(ax, keys):
            a.plot(s, z['l2'] / z['l2'].max(), ':', color='#E8A33D', label='L2 (data)')
            for j, L in enumerate(layers):
                a.plot(s, z[k][j] / z[k][j].max(), color=cols[j], lw=1.3,
                       ls='--' if L == 0 else '-', label='conv/proj' if L == 0 else f'block {L}')
            a.set(title=k.replace('_', ', '), xlabel='time shift (dominant periods)'); a.grid(alpha=.3)
        ax[0].set_ylabel('normalized feature distance'); ax[-1].legend(frameon=False, fontsize=8)
        fig.tight_layout(); fig.savefig(FIG / 'fig4_layerwise_shift.png', dpi=120); plt.close(fig)


def table():
    lines = ['| Model | Run | Start | Stage-1 end | Stage-2 end | Stage-1 its / evals | Stage-1 termination |',
             '|---|---|---|---|---|---|---|']
    for case, cname in [('marm', 'Marmousi'), ('ot', 'Overthrust 2D')]:
        for key, lab in [('l2', 'L2'), ('seislm', 'SeisLM'), ('hybrid', 'Hybrid'), ('va', 'V-a'), ('vb', 'V-b'), ('vab', 'V-ab'),
                         ('randinit', 'Abl: random weights'), ('timeavg', 'Abl: time-averaged'), ('zeros', 'Abl: trace in Z only'),
                         ('hyb_r50', 'Abl: hybrid ramp 50'), ('hyb_r200', 'Abl: hybrid ramp 200')]:
            h = hist(f'{case}_{key}')
            if h is None:
                continue
            e0 = h['it'][0]['rms_rel']
            s1 = [r for r in h['seg'] if r['seg'].startswith('s1')]
            s2 = [r for r in h['seg'] if r['seg'] == 's2']
            last = h['it'][-1]
            e1 = f"{s1[-1]['rms_rel']:.4f}" if s1 else f"(running: {last['rms_rel']:.4f} @ it {last['it']})"
            e2 = f"{s2[-1]['rms_rel']:.4f}" if s2 else '—'
            its = f"{sum(r['nit'] for r in s1)} / {sum(r['nfev'] for r in s1)}" if s1 else '—'
            msg = '; '.join(sorted({r['message'].split(':')[-1].strip().lower()[:28] for r in s1})) if s1 else '—'
            lines.append(f'| {cname} | {lab} | {e0:.4f} | {e1} | {e2} | {its} | {msg} |')
    (ROOT / 'outputs/results_table.md').write_text('\n'.join(lines) + '\n')
    print('\n'.join(lines))


if __name__ == '__main__':
    for case, name in [('marm', 'Marmousi'), ('ot', '2D Overthrust')]:
        curves(case, BASE, f'{case}_curves_baselines.png', f'{name}: L2 vs SeisLM vs Hybrid (paper replication)')
        curves(case, NOV, f'{case}_curves_novelty.png', f'{name}: SeisLM vs novelty variants')
        models_grid(case, BASE, f'{case}_models_baselines.png', f'{name}: inverted models (replication)')
        models_grid(case, NOV, f'{case}_models_novelty.png', f'{name}: inverted models (novelty)')
        gradients(case, f'{case}_first_gradients.png')
    diagnostics()
    table()
