"""Explanatory figures for the beginner's guide PDF (outputs/explainer_figs/*.png).

Run with the deck venv:  python reporting/explainer_figs.py
"""
import json
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'outputs/explainer_figs'
OUT.mkdir(parents=True, exist_ok=True)
NAVY, AMBER, TEAL, CORAL, PLUM, SLATE, MUTED = '#0F2A43', '#E8A33D', '#2A9D8F', '#D1495B', '#8E6CC2', '#3D5A80', '#5B6B7A'
plt.rcParams.update({'font.family': 'Calibri', 'font.size': 11, 'axes.spines.top': False, 'axes.spines.right': False})


def ricker(t, tp, f0):
    a = (np.pi * f0 * (t - tp)) ** 2
    return (1 - 2 * a) * np.exp(-a)


def box(ax, x, y, w, h, txt, fc, tc='white', fs=11, bold=True):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle='round,pad=0.02,rounding_size=0.06', fc=fc, ec='none'))
    ax.text(x + w / 2, y + h / 2, txt, ha='center', va='center', color=tc, fontsize=fs,
            fontweight='bold' if bold else 'normal', wrap=True)


def arr(ax, x0, y0, x1, y1, c=MUTED, lw=1.8, style='-|>', rad=0.0):
    ax.add_patch(FancyArrowPatch((x0, y0), (x1, y1), arrowstyle=style, mutation_scale=14, color=c, lw=lw,
                                 connectionstyle=f'arc3,rad={rad}'))


def save(fig, name):
    fig.savefig(OUT / name, dpi=200, bbox_inches='tight'); plt.close(fig)


# 1 survey ---------------------------------------------------------------------------
z = np.load(ROOT / 'data/models/marmousi.npz'); vt = z['v_true']; nz, nx = vt.shape; dx = 0.015
fig, ax = plt.subplots(figsize=(10, 3.9))
im = ax.imshow(vt / 1000, cmap='jet', aspect='auto', extent=[0, nx * dx, nz * dx, 0], vmin=1.5, vmax=5.5)
xs = np.linspace(0, nx * dx, 30); xr = np.linspace(0, nx * dx, 60)
ax.plot(xr, np.full_like(xr, 0.03), 'v', color='white', ms=4, label='receivers (300 in the real survey)')
ax.plot(xs, np.full_like(xs, 0.03), '*', color=AMBER, ms=11, mec='k', mew=0.4, label='shots / sources (30)')
s0 = xs[9]
for xe, ze in [(1.2, 1.1), (5.3, 1.6), (7.6, 0.9)]:
    ax.annotate('', xy=(xe, ze), xytext=(s0, 0.05), arrowprops=dict(arrowstyle='->', color='white', lw=1.3))
    ax.annotate('', xy=(xe + (xe - s0) * 0.6, 0.05), xytext=(xe, ze), arrowprops=dict(arrowstyle='->', color='white', lw=1.3, ls='--'))
ax.text(4.6, 3.15,'waves travel down, bounce / bend at rock layers,\nand come back up to the receivers',
        color='white', fontsize=10.5, bbox=dict(fc=NAVY, ec='none', alpha=0.8))
ax.set_xlabel('distance along the surface (km)'); ax.set_ylabel('depth (km)')
ax.legend(loc='lower left', fontsize=9.5, framealpha=0.85)
cb = fig.colorbar(im, ax=ax, pad=0.01); cb.set_label('wave speed (km/s)')
ax.set_title('A seismic survey over the Marmousi model (true velocity shown in colour)', fontsize=12)
save(fig, 'survey.png')

# 2 traces / shot gather (schematic) -------------------------------------------------
t = np.arange(0, 4.0, 0.002); f0 = 7.0
fig, axs = plt.subplots(1, 2, figsize=(10, 3.9), gridspec_kw=dict(width_ratios=[1, 1.35]))
a = axs[0]
tr = 1.0 * ricker(t, 0.9, f0) + 0.55 * ricker(t, 1.7, f0) - 0.4 * ricker(t, 2.4, f0) + 0.3 * ricker(t, 3.1, f0)
a.plot(t, tr, color=NAVY, lw=1.6)
a.annotate('first (early) arrival', xy=(0.9, 1.0), xytext=(1.25, 1.05), arrowprops=dict(arrowstyle='->', color=MUTED), fontsize=10)
a.annotate('later reflections', xy=(2.4, -0.4), xytext=(2.0, -0.95), arrowprops=dict(arrowstyle='->', color=MUTED), fontsize=10)
a.set_xlabel('time after the shot (s)'); a.set_yticks([]); a.set_title('One trace = what one receiver records', fontsize=12)
a.set_ylim(-1.15, 1.25)
a = axs[1]
offs = np.linspace(-4, 4, 41)
for i, o in enumerate(offs):
    tt = 0.35 + np.abs(o) / 3.0
    t2 = np.sqrt(1.3 ** 2 + (o / 2.6) ** 2); t3 = np.sqrt(2.3 ** 2 + (o / 3.2) ** 2)
    d = ricker(t, tt, f0) + 0.6 * ricker(t, t2, f0) - 0.4 * ricker(t, t3, f0)
    a.plot(o + 0.18 * d, t, color='k', lw=0.6)
    a.fill_betweenx(t, o, o + 0.18 * np.clip(d, 0, None), color='k', lw=0)
oo = np.linspace(-4, 4, 100)
a.plot(oo, 0.35 + np.abs(oo) / 3.0, color=AMBER, lw=2.2, alpha=0.8, label='early arrivals (used in stage 1)')
a.plot(oo, np.sqrt(1.3 ** 2 + (oo / 2.6) ** 2), color=TEAL, lw=2.2, alpha=0.8, label='a reflection')
a.invert_yaxis(); a.set_ylim(3.2, 0)
a.set_xlabel('receiver position relative to the shot (km)'); a.set_ylabel('time (s)')
a.set_title('A shot gather = all traces from one shot (schematic)', fontsize=12)
a.legend(loc='lower center', fontsize=9.5, framealpha=0.9)
fig.tight_layout(); save(fig, 'traces_gather.png')

# 3 period / time scale --------------------------------------------------------------
t = np.arange(-0.3, 0.3, 0.0005)
fig, ax = plt.subplots(figsize=(10, 3.0))
for f, c, lab in [(3.0, TEAL, '3 Hz (1-D test): period 333 ms'), (5.0, PLUM, '5 Hz (Overthrust): period 200 ms'),
                  (7.0, CORAL, '7 Hz (Marmousi): period 143 ms')]:
    ax.plot(t * 1000, ricker(t, 0, f), color=c, lw=2, label=lab)
ax.annotate('', xy=(-166.7, -0.55), xytext=(166.7, -0.55), arrowprops=dict(arrowstyle='<->', color=TEAL, lw=1.5))
ax.text(0, -0.67, 'one period of the 3 Hz pulse = 1/3 s = 333 ms', ha='center', color=TEAL, fontsize=10)
ax.set_xlabel('time (ms)'); ax.set_yticks([]); ax.legend(frameon=False, fontsize=10, loc='upper right')
ax.set_ylim(-0.8, 1.1); ax.set_title('Ricker wavelets: the pulse shape used everywhere in this project', fontsize=12)
save(fig, 'periods.png')

# 4 FWI loop -------------------------------------------------------------------------
fig, ax = plt.subplots(figsize=(10, 3.1)); ax.set_xlim(0, 10); ax.set_ylim(0, 3.1); ax.axis('off')
steps = [('Velocity model m\n(current guess)', NAVY), ('Forward modelling\nsimulate waves -> d(m)', SLATE),
         ('Misfit J(m)\ncompare d(m) with d_obs', AMBER), ('Gradient dJ/dm\n(adjoint simulation)', SLATE),
         ('Update m\n(L-BFGS step)', NAVY)]
for i, (s, c) in enumerate(steps):
    box(ax, 0.1 + i * 2.0, 1.55, 1.75, 1.15, s, c, tc=NAVY if c == AMBER else 'white', fs=10.5)
    if i < 4:
        arr(ax, 1.87 + i * 2.0, 2.12, 2.08 + i * 2.0, 2.12)
arr(ax, 9.0, 1.5, 1.0, 1.5, c='#9AA7B4', rad=-0.35)
ax.text(5.0, 0.35, 'repeat ~200 times (iterations) until simulated and recorded data agree',
        ha='center', fontsize=11, color=MUTED, style='italic')
save(fig, 'fwi_loop.png')

# 5 cycle skipping -------------------------------------------------------------------
t = np.arange(-0.8, 0.8, 0.001); f0 = 3.0; P = 1 / f0
fig, axs = plt.subplots(1, 3, figsize=(11, 3.3), gridspec_kw=dict(width_ratios=[1, 1, 1.15]))
for a, sh, ttl in [(axs[0], 0.35 * P, 'Shift < ½ period: L2 pulls the right way'),
                   (axs[1], 0.85 * P, 'Shift > ½ period: L2 matches the WRONG peak')]:
    a.plot(t, ricker(t, 0, f0), color=NAVY, lw=2, label='observed')
    a.plot(t, ricker(t, sh, f0), color=CORAL, lw=2, ls='--', label='simulated')
    a.set_title(ttl, fontsize=11); a.set_yticks([]); a.set_xlabel('time (s)')
    a.legend(frameon=False, fontsize=9, loc='lower left')
axs[0].annotate('', xy=(0.0, 1.08), xytext=(0.35 * P, 1.08), arrowprops=dict(arrowstyle='->', color=TEAL, lw=2))
axs[1].annotate('', xy=(1.0 * P, 1.08), xytext=(0.85 * P, 1.08), arrowprops=dict(arrowstyle='->', color=CORAL, lw=2))
axs[1].text(0.62 * P, 1.15, 'pushed away', color=CORAL, fontsize=9)
for a in axs[:2]:
    a.set_ylim(-0.75, 1.25)
a = axs[2]
sh = np.linspace(-2.5, 2.5, 801) * P
tl = np.arange(-3, 3, 0.001)
l2 = np.array([np.sum((ricker(tl, s, f0) - ricker(tl, 0, f0)) ** 2) for s in sh]); l2 /= l2.max()
smooth = 1 - np.exp(-(sh / (1.3 * P)) ** 2)
a.plot(sh / P, l2, color=AMBER, lw=2, label='L2 misfit')
a.plot(sh / P, smooth, color=TEAL, lw=2, label='ideal shift-tolerant misfit')
a.axvspan(-0.5, 0.5, color='#E8EEF4', zorder=0)
a.text(0, 1.05, 'basin of\nL2', ha='center', fontsize=9, color=MUTED)
a.set_xlabel('time shift (periods)'); a.set_ylabel('misfit'); a.set_ylim(0, 1.2)
a.set_title('Misfit vs shift: L2 has false valleys', fontsize=11); a.legend(frameon=False, fontsize=9, loc='lower right')
fig.tight_layout(); save(fig, 'cycle_skip.png')

# 6 architecture ---------------------------------------------------------------------
fig, ax = plt.subplots(figsize=(11, 5.6)); ax.set_xlim(0, 11); ax.set_ylim(0, 5.6); ax.axis('off')
y = 3.9; h = 1.1
blocks = [('Trace\n1 x T samples', NAVY, 1.15), ('Standardize\nmean 0, std 1', SLATE, 1.25),
          ('Copy to 3\nchannels Z,N,E\n3 x T', SLATE, 1.25), ('2 conv layers\nkernel 3, stride 2\n-> 256 x T/4', PLUM, 1.45),
          ('Projection\n-> 240 x T/4', PLUM, 1.2), ('6 Transformer\nblocks\n12 heads, 240-d', AMBER, 1.45),
          ('Features\nT/4 x 240', TEAL, 1.15)]
x = 0.1
xs_ = []
for s, c, w in blocks:
    box(ax, x, y, w, h, s, c, tc=NAVY if c == AMBER else 'white', fs=10)
    xs_.append((x, w)); x += w + 0.27
for (x0, w0), (x1, _) in zip(xs_[:-1], xs_[1:]):
    arr(ax, x0 + w0 + 0.02, y + h / 2, x1 - 0.02, y + h / 2)
ax.add_patch(FancyBboxPatch((xs_[3][0] - 0.1, y - 0.25), xs_[5][0] + xs_[5][1] - xs_[3][0] + 0.2, h + 0.62,
                            boxstyle='round,pad=0.02,rounding_size=0.08', fc='none', ec=PLUM, lw=1.6, ls='--'))
ax.text((xs_[3][0] + xs_[5][0] + xs_[5][1]) / 2, y + h + 0.45, 'SeisLM-base encoder: pretrained, FROZEN (weights never change)',
        ha='center', color=PLUM, fontsize=11, fontweight='bold')
# lower row: misfit
box(ax, 0.6, 1.25, 2.6, 1.1, 'Simulated data d(m)\n-> encoder -> F(d(m))', SLATE, fs=10.5)
box(ax, 0.6, 0.05, 2.6, 1.0, 'Recorded data d_obs\n-> encoder -> F(d_obs)', SLATE, fs=10.5)
box(ax, 4.2, 0.55, 3.0, 1.3, 'Feature misfit\nJ = ½ || F(d(m)) - F(d_obs) ||²\nsummed over all traces', AMBER, tc=NAVY, fs=10.5)
box(ax, 8.2, 0.55, 2.6, 1.3, 'Backpropagate through\nencoder -> adjoint source\n-> gradient dJ/dm', TEAL, fs=10.5)
arr(ax, 3.25, 1.8, 4.15, 1.4); arr(ax, 3.25, 0.55, 4.15, 1.0); arr(ax, 7.25, 1.2, 8.15, 1.2)
ax.text(0.6, 2.6, 'Both the simulated and the recorded traces go through the same frozen encoder:',
        fontsize=10.5, color=MUTED, style='italic')
save(fig, 'architecture.png')

# 7 schedules ------------------------------------------------------------------------
fig, ax = plt.subplots(figsize=(10.5, 4.3)); ax.set_xlim(-38, 205); ax.set_ylim(-1.0, 6.4); ax.axis('off')
rows = [('L2 (baseline)', [(0, 100, 'L2, early arrivals', AMBER), (100, 200, 'L2, full data', NAVY)]),
        ('SeisLM (paper)', [(0, 100, 'SeisLM features, early arrivals', TEAL), (100, 200, 'L2, full data', NAVY)]),
        ('N1 freq. cont.', [(0, 34, '0.5 f0', '#7FC8BE'), (34, 67, '0.7 f0', '#4FB0A4'), (67, 100, '1.0 f0', TEAL),
                            (100, 200, 'L2, full data', NAVY)]),
        ('N4 stage-2 hybrid', [(0, 100, 'SeisLM features, early arrivals', TEAL), (100, 150, 'SeisLM -> L2 ramp', PLUM),
                               (150, 200, 'L2', NAVY)]),
        ('N5 adaptive', [(0, 77, 'SeisLM until it stalls', TEAL), (77, 200, 'L2, full data (rest of 200)', NAVY)]),
        ('N1+N2+N4', [(0, 34, '0.5 f0', '#7FC8BE'), (34, 67, '0.7 f0', '#4FB0A4'), (67, 100, '1.0 f0', TEAL),
                      (100, 150, 'blocks 4-6 -> L2', PLUM), (150, 200, 'L2', NAVY)])]
for i, (lab, segs) in enumerate(rows):
    yy = 5.4 - i * 1.0
    ax.text(-3, yy + 0.35, lab, ha='right', va='center', fontsize=10.5, fontweight='bold', color=NAVY)
    for a0, a1, s, c in segs:
        ax.add_patch(plt.Rectangle((a0 + 0.6, yy), a1 - a0 - 1.2, 0.7, fc=c, ec='none'))
        ax.text((a0 + a1) / 2, yy + 0.35, s, ha='center', va='center', color='white', fontsize=9)
for xx in [0, 50, 100, 150, 200]:
    ax.text(xx, -0.35, str(xx), ha='center', fontsize=9.5, color=MUTED)
ax.axvline(100, ymin=0.06, ymax=0.97, color=MUTED, ls=':', lw=1)
ax.text(100, -0.8, 'iteration number', ha='center', fontsize=9.5, color=MUTED)
ax.text(50, 6.25, 'STAGE 1', ha='center', fontsize=10, color=MUTED, fontweight='bold')
ax.text(150, 6.25, 'STAGE 2', ha='center', fontsize=10, color=MUTED, fontweight='bold')
save(fig, 'schedules.png')

# 8 frequency continuation -----------------------------------------------------------
t = np.arange(0, 4.0, 0.002); f0 = 7.0
d = ricker(t, 1.0, f0) + 0.6 * ricker(t, 1.25, f0) - 0.5 * ricker(t, 2.3, f0)


def lowpass(x, fc, dt):
    n = 2 * len(x); f = np.fft.rfftfreq(n, d=dt); h = 1 / (1 + (f / fc) ** 8)
    return np.fft.irfft(np.fft.rfft(x, n=n) * h, n=n)[:len(x)]


fig, axs = plt.subplots(1, 2, figsize=(11, 3.2), gridspec_kw=dict(width_ratios=[1.5, 1]))
a = axs[0]
for k, (fc, c) in enumerate([(None, NAVY), (0.7, '#4FB0A4'), (0.5, '#7FC8BE')]):
    y = d if fc is None else lowpass(d, fc * f0, 0.002)
    a.plot(t, y / np.abs(y).max() - 2.4 * k, color=c, lw=1.8)
    a.text(3.05, -2.4 * k + 0.25, ['full band (1.0 f0)', 'low-pass 0.7 f0', 'low-pass 0.5 f0'][k], color=c, fontsize=10)
a.set_xlim(0.4, 3.9); a.set_yticks([]); a.set_xlabel('time (s)')
a.set_title('Same trace, filtered: low frequencies = longer, smoother wiggles', fontsize=11)
a = axs[1]
P = 1 / f0; sh = np.linspace(-1.5, 1.5, 601) * P; tt = np.arange(-1, 1, 0.001)
for fc, c, lab in [(None, NAVY, 'full band'), (0.5, '#7FC8BE', 'low-pass 0.5 f0')]:
    ref = ricker(tt, 0, f0) if fc is None else lowpass(ricker(tt, 0, f0), fc * f0, 0.001)
    m = []
    for s in sh:
        x = ricker(tt, s, f0) if fc is None else lowpass(ricker(tt, s, f0), fc * f0, 0.001)
        m.append(np.sum((x - ref) ** 2))
    m = np.array(m); a.plot(sh / P, m / m.max(), color=c, lw=2, label=lab)
a.set_xlabel('time shift (periods of f0)'); a.set_ylabel('L2 misfit'); a.legend(frameon=False, fontsize=9.5)
a.set_title('Low-passed data: wider valley', fontsize=11)
fig.tight_layout(); save(fig, 'freq_cont.png')

# 9 1-D results charts ---------------------------------------------------------------
R = json.loads((ROOT / 'outputs/runs/diagnostics/oned_r2.json').read_text())['results']
keys = ['l2', 'seislm', 'hybrid', 'n1', 'n4', 'n5', 'n124', 'n1l2']
labs = ['L2', 'SeisLM\n(paper)', 'Hybrid\n(paper)', 'N1', 'N4', 'N5', 'N1+N2+N4', 'Control:\nN1 with L2']
cols = [AMBER, NAVY, SLATE, TEAL, PLUM, PLUM, TEAL, '#C9A66B']
fig, a = plt.subplots(figsize=(10, 3.6))
xx = np.arange(len(keys)); w = 0.38
b0 = a.bar(xx - w / 2, [100 * R['clean_R2.5'][k]['success'] for k in keys], w, color='#9FB7CC', label='starts up to ±2.5 periods off')
b = a.bar(xx + w / 2, [100 * R['clean_R4'][k]['success'] for k in keys], w, color=TEAL, label='starts up to ±4 periods off')
a.bar_label(b0, fmt='%.1f', fontsize=8); a.bar_label(b, fmt='%.1f', fontsize=8)
a.set_xticks(xx, labs, fontsize=9); a.set_ylabel('success rate (%)'); a.set_ylim(0, 128)
a.set_title('Share of 200 starts that recover all 3 arrival times', fontsize=11)
a.legend(frameon=False, fontsize=9, loc='upper center', ncol=2)
fig.tight_layout(); save(fig, 'oned_results.png')

# 10 2-D comparison chart ------------------------------------------------------------


def final(run):
    rows = [json.loads(l) for l in (ROOT / 'outputs/runs' / run / 'history.jsonl').read_text().splitlines() if l.strip()]
    return [r for r in rows if r['type'] == 'segment_end' and r['seg'] == 's2'][-1]['rms_rel']


m2 = [('l2', 'L2'), ('seislm', 'SeisLM\n(paper)'), ('r2_n1', 'N1'), ('r2_n4', 'N4'), ('r2_n5', 'N5'), ('r2_n124', 'N1+N2+N4'),
      ('r2_n1l2', 'Control:\nN1 with L2')]
fig, ax = plt.subplots(figsize=(11, 3.6))
xx = np.arange(len(m2)); w = 0.38
vm = [final(f'marm_{k}') for k, _ in m2]; vo = [final(f'ot_{k}') for k, _ in m2]
b1 = ax.bar(xx - w / 2, vm, w, color=TEAL, label='Marmousi (start 0.141)')
b2 = ax.bar(xx + w / 2, vo, w, color=NAVY, label='Overthrust (start 0.172)')
ax.bar_label(b1, fmt='%.3f', fontsize=8); ax.bar_label(b2, fmt='%.3f', fontsize=8)
ax.axhline(final('marm_seislm'), color=TEAL, ls=':', lw=1); ax.axhline(final('ot_seislm'), color=NAVY, ls=':', lw=1)
ax.set_xticks(xx, [l for _, l in m2], fontsize=9); ax.set_ylabel('final RMS relative error')
ax.set_title('2-D final error (lower is better); dotted lines = paper\'s method', fontsize=11)
ax.set_ylim(0, 0.24)
ax.legend(frameon=False, fontsize=9.5, loc='upper center', ncol=2)
save(fig, '2d_results.png')
print('figures in', OUT)
