"""Figures for the salt-model study, after the figure types of Zhao et al. (2022, JGR Solid Earth, e2022JB024483).

Works on finished or still-running runs (reads whatever is there), so it can be re-run during the runs.

  python fmfwi/plots_fwi.py --case seam --runs outputs/runs_seam --out outputs/figures_seam

Figures (paper analogue in brackets):
  models.png           true model and starting models                         [Fig. 9, 10, 20]
  curves.png           misfit J and RMS velocity error vs iteration, all runs   [Fig. 3, 5, 8]
  snaps_<run>.png      models at intermediate iterations                       [Fig. 12-15, 21]
  finals_<start>.png   final model of every method for one starting model      [Fig. 17, 22, 24]
  profiles_<start>.png vertical velocity profiles vs truth                     [Fig. 18, 25]
  gathers_<run>.png    observed, modelled and residual (obs - mod) gathers,
                       at the start and at the end                             [Fig. 26 + residuals]
Run directories are named <case>_<start>_<method> (e.g. seam_const_seislm).
"""
import argparse, json
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
METHOD_LABEL = {'l2': 'L2', 'seislm': 'SeisLM (paper)', 'n4': 'N4', 'n5': 'N5', 'n124': 'N1+N2+N4', 'n1': 'N1'}
METHOD_COLOR = {'l2': '#E8A33D', 'seislm': '#0F2A43', 'n4': '#8E6CC2', 'n5': '#3D5A80', 'n124': '#2A9D8F', 'n1': '#7FC8BE'}
START_LABEL = {'smooth': 'smoothed true model', 'const': 'constant below sea floor', 'lin': '1-D gradient'}


def load_model(case, start):
    z = np.load(ROOT / 'data/models' / f'{case}_{start}.npz')
    return z['v_true'], z['v_init'], z['free'] if 'free' in z.files else None, float(z['h_m']), float(z['x0_m'])


def err(v, vt, free):
    d = (v - vt)[free] / vt[free]
    return float(np.sqrt(np.mean(d ** 2)))


def show(ax, v, h, x0, title, vmin=1.5, vmax=5.0):
    nz, nx = v.shape
    im = ax.imshow(v / 1000, cmap='jet', vmin=vmin, vmax=vmax, aspect='auto',
                   extent=[x0 / 1000, (x0 + nx * h) / 1000, nz * h / 1000, 0])
    ax.set_title(title, fontsize=10); ax.tick_params(labelsize=8)
    return im


def history(run):
    p = run / 'history.jsonl'
    if not p.exists():
        return None
    rows = [json.loads(l) for l in p.read_text().splitlines() if l.strip()]
    it = [r for r in rows if r['type'] == 'iter']
    ev = [r for r in rows if r['type'] == 'eval']
    return it, ev


def runs_of(rdir, case):
    out = {}
    for d in sorted(rdir.glob(f'{case}_*')):
        parts = d.name.split('_')
        if len(parts) >= 3 and (d / 'history.jsonl').exists():
            out[(parts[1], '_'.join(parts[2:]))] = d
    return out


def latest_model(run):
    for f in ['v_final.npy', 'v_latest.npy']:
        if (run / f).exists():
            return np.load(run / f).astype(np.float32)
    return None


def fig_models(case, starts, out):
    vt, _, free, h, x0 = load_model(case, starts[0])
    fig, axs = plt.subplots(len(starts) + 1, 1, figsize=(9, 2.3 * (len(starts) + 1)), sharex=True)
    im = show(axs[0], vt, h, x0, 'True model')
    for a, s in zip(axs[1:], starts):
        _, v0, free, _, _ = load_model(case, s)
        show(a, v0, h, x0, f'Starting model: {START_LABEL.get(s, s)} (error {err(v0, vt, free):.3f})')
    for a in axs:
        a.set_ylabel('depth (km)', fontsize=9)
    axs[-1].set_xlabel('distance (km)')
    fig.colorbar(im, ax=axs, shrink=0.6, label='velocity (km/s)')
    fig.savefig(out / 'models.png', dpi=140, bbox_inches='tight'); plt.close(fig)


def fig_curves(runs, out):
    starts = sorted({s for s, _ in runs})
    fig, axs = plt.subplots(2, len(starts), figsize=(5.2 * len(starts), 6.4), squeeze=False)
    for j, s in enumerate(starts):
        for (s2, m), d in runs.items():
            if s2 != s:
                continue
            h = history(d)
            if not h:
                continue
            it, ev = h
            c = METHOD_COLOR.get(m, 'gray'); lab = METHOD_LABEL.get(m, m)
            axs[0, j].plot([r['it'] for r in it], [r['rms_rel'] for r in it], color=c, lw=1.8, label=lab)
            # misfit: J of the evaluations, normalized per segment (each segment starts at 1)
            axs[1, j].plot(np.arange(len(ev)), [r['J'] for r in ev], color=c, lw=1.0, label=lab)
        axs[0, j].set_title(f'Start: {START_LABEL.get(s, s)}', fontsize=11)
        axs[0, j].set_ylabel('RMS relative velocity error'); axs[0, j].set_xlabel('iteration')
        axs[1, j].set_ylabel('normalized misfit J'); axs[1, j].set_xlabel('function evaluation'); axs[1, j].set_yscale('log')
        for a in axs[:, j]:
            a.grid(alpha=.3)
        axs[0, j].legend(frameon=False, fontsize=8)
    fig.tight_layout(); fig.savefig(out / 'curves.png', dpi=140); plt.close(fig)


def fig_snaps(case, run, start, method, out, n=6):
    snaps = sorted((run / 'snaps').glob('v_*.npy'))
    if not snaps:
        return
    vt, _, free, h, x0 = load_model(case, start)
    pick = [snaps[int(round(i))] for i in np.linspace(0, len(snaps) - 1, min(n, len(snaps)))]
    fig, axs = plt.subplots(int(np.ceil(len(pick) / 2)), 2, figsize=(11, 2.4 * np.ceil(len(pick) / 2)), squeeze=False,
                            gridspec_kw=dict(hspace=0.45, wspace=0.12))
    for a in axs.flat:
        a.axis('off')
    for a, f in zip(axs.flat, pick):
        a.axis('on'); v = np.load(f).astype(np.float32); it = int(f.stem.split('_')[1])
        im = show(a, v, h, x0, f'iteration {it} (error {err(v, vt, free):.3f})')
    fig.colorbar(im, ax=axs, shrink=0.6, label='velocity (km/s)')
    fig.suptitle(f'{METHOD_LABEL.get(method, method)}, start: {START_LABEL.get(start, start)}', fontsize=12)
    fig.savefig(out / f'snaps_{run.name}.png', dpi=130, bbox_inches='tight'); plt.close(fig)


def fig_finals(case, runs, start, out):
    items = [(m, d) for (s, m), d in runs.items() if s == start and latest_model(d) is not None]
    if not items:
        return
    vt, v0, free, h, x0 = load_model(case, start)
    panels = [('True model', vt), (f'Start (error {err(v0, vt, free):.3f})', v0)]
    for m, d in items:
        v = latest_model(d); tag = '' if (d / 'v_final.npy').exists() else ' [running]'
        panels.append((f'{METHOD_LABEL.get(m, m)} (error {err(v, vt, free):.3f}){tag}', v))
    rows = int(np.ceil(len(panels) / 2))
    fig, axs = plt.subplots(rows, 2, figsize=(11, 2.4 * rows), squeeze=False, gridspec_kw=dict(hspace=0.45, wspace=0.12))
    for a in axs.flat:
        a.axis('off')
    for a, (t, v) in zip(axs.flat, panels):
        a.axis('on'); im = show(a, v, h, x0, t)
    fig.colorbar(im, ax=axs, shrink=0.6, label='velocity (km/s)')
    fig.savefig(out / f'finals_{start}.png', dpi=130, bbox_inches='tight'); plt.close(fig)


def fig_profiles(case, runs, start, out, xs_km=None):
    items = [(m, d) for (s, m), d in runs.items() if s == start and latest_model(d) is not None]
    if not items:
        return
    vt, v0, free, h, x0 = load_model(case, start)
    nz, nx = vt.shape
    xs_km = xs_km or list(np.linspace(x0 / 1000 + 3, (x0 + nx * h) / 1000 - 3, 5))
    z = np.arange(nz) * h / 1000
    fig, axs = plt.subplots(1, len(xs_km), figsize=(2.6 * len(xs_km), 4.8), sharey=True)
    for a, xk in zip(axs, xs_km):
        j = int(round((xk * 1000 - x0) / h))
        a.plot(vt[:, j] / 1000, z, 'r-', lw=2, label='true')
        a.plot(v0[:, j] / 1000, z, 'k--', lw=1.2, label='start')
        for m, d in items:
            a.plot(latest_model(d)[:, j] / 1000, z, color=METHOD_COLOR.get(m, 'gray'), lw=1.4, label=METHOD_LABEL.get(m, m))
        a.set_title(f'x = {xk:.1f} km', fontsize=10); a.set_xlabel('velocity (km/s)'); a.grid(alpha=.3)
    axs[0].invert_yaxis(); axs[0].set_ylabel('depth (km)')
    axs[-1].legend(frameon=False, fontsize=8, loc='lower left')
    fig.suptitle(f'Vertical velocity profiles, start: {START_LABEL.get(start, start)}', fontsize=12)
    fig.tight_layout(); fig.savefig(out / f'profiles_{start}.png', dpi=140); plt.close(fig)


def fig_gathers(case, run, start, method, out):
    x0 = load_model(case, start)[4]
    gi = run / 'gathers_init.npz'
    ends = sorted(run.glob('gathers_end_*.npz'))
    if not gi.exists():
        return
    g0 = np.load(gi); gf = np.load(ends[-1]) if ends else None
    shots = g0['shots']; dt = float(g0['dt'])
    cols = ['observed', 'modelled (start)', 'residual (start)'] + (['modelled (end)', 'residual (end)'] if gf is not None else [])
    fig, axs = plt.subplots(len(shots), len(cols), figsize=(2.5 * len(cols), 2.9 * len(shots)), squeeze=False)
    for i, s in enumerate(shots):
        obs = g0['d_obs'][i].astype(np.float32)
        panels = [obs, g0['d_mod'][i].astype(np.float32), obs - g0['d_mod'][i].astype(np.float32)]
        if gf is not None:
            panels += [gf['d_mod'][i].astype(np.float32), obs - gf['d_mod'][i].astype(np.float32)]
        clip = np.percentile(np.abs(obs), 99) + 1e-12                 # same clip for all panels of a shot
        T = obs.shape[-1] * dt; X = (g0['rec_x'] + x0) / 1000
        for j, (p, c) in enumerate(zip(panels, cols)):
            a = axs[i, j]
            a.imshow(p.T, cmap='gray_r', vmin=-clip, vmax=clip, aspect='auto', extent=[X[0], X[-1], T, 0])
            a.set_title(f'{c}' + (f'\nshot at x = {(g0["src_x"][i] + x0) / 1000:.1f} km' if j == 0 else ''), fontsize=9)
            if i == len(shots) - 1:
                a.set_xlabel('receiver x (km)', fontsize=8)
            a.tick_params(labelsize=7)
            if j == 0:
                a.set_ylabel('time (s)')
            if c.startswith('residual'):
                a.text(0.02, 0.02, f'||r||/||d|| = {np.linalg.norm(p) / np.linalg.norm(obs):.2f}', transform=a.transAxes,
                       fontsize=8, color='#D1495B', backgroundcolor='white')
    fig.suptitle(f'Shot gathers and residuals: {METHOD_LABEL.get(method, method)}, start: {START_LABEL.get(start, start)}',
                 fontsize=11)
    fig.tight_layout(); fig.savefig(out / f'gathers_{run.name}.png', dpi=120); plt.close(fig)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--case', default='seam')
    ap.add_argument('--runs', default=str(ROOT / 'outputs/runs_seam'))
    ap.add_argument('--out', default=str(ROOT / 'outputs/figures_seam'))
    ap.add_argument('--starts', default='smooth,const,lin')
    a = ap.parse_args()
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    starts = a.starts.split(',')
    fig_models(a.case, starts, out)
    runs = runs_of(Path(a.runs), a.case) if Path(a.runs).exists() else {}
    if runs:
        fig_curves(runs, out)
        for s in sorted({s for s, _ in runs}):
            fig_finals(a.case, runs, s, out); fig_profiles(a.case, runs, s, out)
        for (s, m), d in runs.items():
            fig_snaps(a.case, d, s, m, out); fig_gathers(a.case, d, s, m, out)
    print(f'figures for {len(runs)} runs in {out}')


if __name__ == '__main__':
    main()
