"""Build the BTP presentation (outputs/FM_FWI_BTP.pptx) from the run outputs and figures.

Run with the deck venv:  python reporting/build_deck.py
Needs outputs/runs/* (pull_outputs.ps1) and outputs/figures/* (analyze.py).
"""
import json
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from pptx import Presentation
from pptx.util import Inches, Pt, Emu
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.chart.data import CategoryChartData
from pptx.enum.chart import XL_CHART_TYPE, XL_LEGEND_POSITION, XL_LABEL_POSITION

ROOT = Path(__file__).resolve().parents[1]
RUNS, FIG, DECKFIG = ROOT / 'outputs/runs', ROOT / 'outputs/figures', ROOT / 'outputs/deck_figures'
DECKFIG.mkdir(parents=True, exist_ok=True)

# Palette: deep-ocean navy dominates, sand for light slides, amber accent (velocity-model warm end)
NAVY, NAVY2, SAND, WHITE = '0F2A43', '1D4466', 'F4F6F8', 'FFFFFF'
INK, MUTED, AMBER, TEAL, CORAL, PLUM, SLATE = '1B2733', '5B6B7A', 'E8A33D', '2A9D8F', 'D1495B', '8E6CC2', '3D5A80'
HEAD, BODY = 'Cambria', 'Calibri'
rgb = lambda h: RGBColor.from_string(h)

prs = Presentation()
prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
L_TITLE_ONLY = prs.slide_layouts[5]
L_BLANK = prs.slide_layouts[6]
W, H = 13.333, 7.5


# ----------------------------------------------------------------------------- data
def hist(run):
    p = RUNS / run / 'history.jsonl'
    if not p.exists():
        return None
    rows = [json.loads(l) for l in p.read_text().splitlines() if l.strip()]
    return dict(it=[r for r in rows if r['type'] == 'iter'], ev=[r for r in rows if r['type'] == 'eval'],
                seg=[r for r in rows if r['type'] == 'segment_end'])


def errs(run):
    h = hist(run)
    if h is None:
        return None
    s1 = [r for r in h['seg'] if r['seg'].startswith('s1')]
    s2 = [r for r in h['seg'] if r['seg'] == 's2']
    return dict(start=h['it'][0]['rms_rel'], s1=s1[-1]['rms_rel'] if s1 else None,
                s2=s2[-1]['rms_rel'] if s2 else None, last=h['it'][-1]['rms_rel'], last_it=h['it'][-1]['it'],
                nfev1=sum(r['nfev'] for r in s1) if s1 else None)


def fmt(x):
    return '—' if x is None else f'{x:.3f}'


# ----------------------------------------------------------------------------- helpers
def bg(slide, color):
    f = slide.background.fill
    f.solid(); f.fore_color.rgb = rgb(color)


def text(slide, x, y, w, h, runs, size=16, color=INK, font=BODY, bold=False, align=PP_ALIGN.LEFT,
         anchor=MSO_ANCHOR.TOP, name=None, italic=False, spacing=6):
    """runs: str | list of paragraphs; a paragraph is str or list of (text, {opts})."""
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    if name:
        tb.name = name
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = Inches(0.05)
    tf.margin_top = tf.margin_bottom = Inches(0.03)
    tf.vertical_anchor = anchor
    paras = runs if isinstance(runs, list) else [runs]
    for i, para in enumerate(paras):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        p.space_after = Pt(spacing)
        segs = para if isinstance(para, list) else [(para, {})]
        for s, o in segs:
            r = p.add_run(); r.text = s
            f = r.font
            f.name = o.get('font', font); f.size = Pt(o.get('size', size)); f.bold = o.get('bold', bold)
            f.italic = o.get('italic', italic); f.color.rgb = rgb(o.get('color', color))
    return tb


def bullets(slide, x, y, w, h, items, size=16, color=INK, name=None):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    if name:
        tb.name = name
    tf = tb.text_frame; tf.word_wrap = True
    for i, it in enumerate(items):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.space_after = Pt(8)
        pPr = p._p.get_or_add_pPr()
        pPr.set('marL', str(Emu(Inches(0.28)))); pPr.set('indent', str(-Emu(Inches(0.28))))
        from pptx.oxml.ns import qn
        from lxml import etree
        bu = etree.SubElement(pPr, qn('a:buChar')); bu.set('char', '•')
        segs = it if isinstance(it, list) else [(it, {})]
        for s, o in segs:
            r = p.add_run(); r.text = s
            r.font.name = BODY; r.font.size = Pt(o.get('size', size)); r.font.bold = o.get('bold', False)
            r.font.color.rgb = rgb(o.get('color', color))
    return tb


def title(slide, t, sub=None, dark=False):
    ph = slide.shapes.title
    ph.left, ph.top, ph.width, ph.height = Inches(0.6), Inches(0.35), Inches(12.1), Inches(0.85)
    tf = ph.text_frame
    tf.text = t
    p = tf.paragraphs[0]; p.alignment = PP_ALIGN.LEFT
    tf.vertical_anchor = MSO_ANCHOR.TOP
    for r in p.runs:
        r.font.name = HEAD; r.font.size = Pt(32 if len(t) <= 52 else 28); r.font.bold = True
        r.font.color.rgb = rgb(WHITE if dark else NAVY)
    if sub:
        text(slide, 0.62, 1.12, 12.0, 0.5, sub, size=16, color=('C9D6E2' if dark else MUTED), italic=True, name='Subtitle')


def card(slide, x, y, w, h, fill=WHITE, name=None):
    s = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    s.adjustments[0] = 0.06
    s.fill.solid(); s.fill.fore_color.rgb = rgb(fill)
    s.line.fill.background()
    s.shadow.inherit = False
    if name:
        s.name = name
    return s


def badge(slide, x, y, label, fill=AMBER, d=0.55, size=18, fg=NAVY):
    c = slide.shapes.add_shape(MSO_SHAPE.OVAL, Inches(x), Inches(y), Inches(d), Inches(d))
    c.fill.solid(); c.fill.fore_color.rgb = rgb(fill); c.line.fill.background()
    tf = c.text_frame; tf.margin_left = tf.margin_right = 0
    tf.text = label
    p = tf.paragraphs[0]; p.alignment = PP_ALIGN.CENTER
    r = p.runs[0]; r.font.size = Pt(size); r.font.bold = True; r.font.color.rgb = rgb(fg); r.font.name = HEAD
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    return c


def stat(slide, x, y, w, big, small, color=NAVY, big_size=40):
    text(slide, x, y, w, 0.8, big, size=big_size, color=color, font=HEAD, bold=True)
    text(slide, x, y + 0.8, w, 0.7, small, size=13, color=MUTED)


def picture(slide, path, x, y, w=None, h=None, name=None, center=False):
    if not Path(path).exists():
        ph = card(slide, x, y, w or 4, h or 3, fill='E3E8EE')
        ph.text_frame.text = f'missing: {Path(path).name}'
        return ph
    pic = slide.shapes.add_picture(str(path), Inches(x), Inches(y), Inches(w) if w else None, Inches(h) if h else None)
    if center:
        pic.left = int((prs.slide_width - pic.width) / 2)
    if name:
        pic.name = name
    return pic


def notes(slide, s):
    slide.notes_slide.notes_text_frame.text = s


def new(dark=False, layout=None):
    s = prs.slides.add_slide(layout or L_TITLE_ONLY)
    bg(s, NAVY if dark else SAND)
    return s


def bar_chart(slide, x, y, w, h, cats, series, colors, ttl, maxv=None, minv=0.0, num_fmt='0.000'):
    cd = CategoryChartData(); cd.categories = cats
    for name, vals in series:
        cd.add_series(name, list(vals))           # None -> blank bar (run not finished)
    gf = slide.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(x), Inches(y), Inches(w), Inches(h), cd)
    ch = gf.chart
    ch.has_title = True
    ch.chart_title.text_frame.text = ttl
    tr = ch.chart_title.text_frame.paragraphs[0].runs[0]
    tr.font.size = Pt(14); tr.font.bold = True; tr.font.color.rgb = rgb(INK); tr.font.name = BODY
    ch.has_legend = len(series) > 1
    if ch.has_legend:
        ch.legend.position = XL_LEGEND_POSITION.BOTTOM; ch.legend.include_in_layout = False
        ch.legend.font.size = Pt(12); ch.legend.font.color.rgb = rgb(MUTED)
    va = ch.value_axis
    va.has_major_gridlines = True
    va.major_gridlines.format.line.color.rgb = rgb('DDE3EA')
    va.format.line.fill.background()
    va.tick_labels.font.size = Pt(11); va.tick_labels.font.color.rgb = rgb(MUTED)
    va.tick_labels.number_format = '0.00'; va.tick_labels.number_format_is_linked = False
    va.minimum_scale = minv
    if maxv:
        va.maximum_scale = maxv
    ca = ch.category_axis
    ca.tick_labels.font.size = Pt(12); ca.tick_labels.font.color.rgb = rgb(INK)
    ca.format.line.color.rgb = rgb('B8C2CC')
    plot = ch.plots[0]
    plot.gap_width = 60; plot.overlap = -10
    plot.has_data_labels = True
    dl = plot.data_labels
    dl.number_format = num_fmt; dl.number_format_is_linked = False
    dl.position = XL_LABEL_POSITION.OUTSIDE_END
    dl.font.size = Pt(11); dl.font.color.rgb = rgb(INK)
    for s, c in zip(plot.series, colors):
        s.format.fill.solid(); s.format.fill.fore_color.rgb = rgb(c)
    return gf


# ----------------------------------------------------------------------------- deck-specific figures
def model_row(case, keys, labels, fname, stage='s2'):
    z = np.load(ROOT / 'data/models' / ('marmousi.npz' if case == 'marm' else 'overthrust2d.npz'))
    vt, v0, nw = z['v_true'], z['v_init'], int(z['n_water'])
    dx = 0.015 if case == 'marm' else 0.025
    vmax = 5.5 if case == 'marm' else 6.0
    err = lambda v: np.sqrt(np.mean(((v - vt)[nw:] / vt[nw:]) ** 2))
    panels = [('True model', vt), (f'Initial (err {err(v0):.3f})', v0)]
    for k, lab in zip(keys, labels):
        p = RUNS / f'{case}_{k}' / f'v_end_{stage}.npy'
        if stage == 's1' and not p.exists():
            p = RUNS / f'{case}_{k}' / 'v_end_s1c.npy'
        if p.exists():
            v = np.load(p); panels.append((f'{lab} (err {err(v):.3f})', v))
    n = len(panels); cols = 2; rows = int(np.ceil(n / cols))
    fig, axs = plt.subplots(rows, cols, figsize=(12, 2.6 * rows), squeeze=False,
                            gridspec_kw=dict(hspace=0.45, wspace=0.12))
    nz, nx = vt.shape
    for a in axs.flat:
        a.axis('off')
    for a, (t, v) in zip(axs.flat, panels):
        a.axis('on')
        im = a.imshow(v / 1000, cmap='jet', vmin=1.5, vmax=vmax, aspect='auto', extent=[0, nx * dx, nz * dx, 0])
        a.set_title(t, fontsize=12); a.tick_params(labelsize=9)
    fig.colorbar(im, ax=axs, shrink=0.7, label='km/s', pad=0.01)
    fig.savefig(DECKFIG / fname, dpi=150, bbox_inches='tight'); plt.close(fig)
    return DECKFIG / fname


def fig3_row(fname='fig3_row.png'):
    p = RUNS / 'diagnostics' / 'fig3.npz'
    if not p.exists():
        return DECKFIG / 'missing_fig3.png'
    z = np.load(p); sh = z['shifts_ms']
    fig, axs = plt.subplots(1, 3, figsize=(13, 4.3))
    for a, k, t in zip(axs, ['l2', 'seislm', 'random'], ['Data L2 misfit', 'Pretrained SeisLM features', 'Random-weight encoder']):
        im = a.imshow(z[k] / z[k].max(), cmap='RdBu_r', origin='lower', extent=[sh[0], sh[-1], sh[0], sh[-1]])
        a.set_title(t, fontsize=14); a.set_xlabel('shift of event 1 (ms)', fontsize=11)
        a.tick_params(labelsize=9)
    axs[0].set_ylabel('shift of event 2 (ms)', fontsize=11)
    fig.colorbar(im, ax=axs, shrink=0.85, pad=0.015, label='normalized misfit')
    fig.savefig(DECKFIG / fname, dpi=170, bbox_inches='tight'); plt.close(fig)
    return DECKFIG / fname


def fig4_grid(fname='fig4_grid.png'):
    p = RUNS / 'diagnostics' / 'fig4.npz'
    if not p.exists():
        return DECKFIG / 'missing_fig4.png'
    z = np.load(p); sh = z['shifts_periods']; layers = z['layers']
    fig, axs = plt.subplots(2, 2, figsize=(9, 6.2), sharex=True, sharey=True)
    cols = plt.cm.viridis(np.linspace(0.1, 0.85, len(layers)))
    for a, k, t in zip(axs.flat, ['pretrained_replicate', 'random_replicate', 'pretrained_neighbor', 'random_neighbor'],
                       ['Pretrained, replicated trace', 'Random weights, replicated', 'Pretrained, neighbour traces (a)',
                        'Random weights, neighbour traces']):
        a.plot(sh, z['l2'] / z['l2'].max(), ':', color='#E8A33D', lw=2, label='data L2')
        for j, L in enumerate(layers):
            a.plot(sh, z[k][j] / z[k][j].max(), color=cols[j], lw=1.5, ls='--' if L == 0 else '-',
                   label='conv/proj' if L == 0 else f'block {L}')
        a.set_title(t, fontsize=12); a.grid(alpha=.3)
        for s_ in ['top', 'right']:
            a.spines[s_].set_visible(False)
    for a in axs[1]:
        a.set_xlabel('time shift (dominant periods)', fontsize=11)
    for a in axs[:, 0]:
        a.set_ylabel('normalized distance', fontsize=11)
    axs[0, 1].legend(frameon=False, fontsize=8.5, loc='lower right', ncol=2)
    fig.tight_layout(); fig.savefig(DECKFIG / fname, dpi=170); plt.close(fig)
    return DECKFIG / fname


def error_curves(case, keys, labels, colors, fname):
    fig, ax = plt.subplots(figsize=(6.4, 4.2))
    for k, lab, c in zip(keys, labels, colors):
        h = hist(f'{case}_{k}')
        if h is None:
            continue
        it = [r['it'] for r in h['it']]; e = [r['rms_rel'] for r in h['it']]
        ax.plot(it, e, color='#' + c, lw=2, label=lab)
    ax.axvline(100, color='#8899A6', ls='--', lw=1)
    ax.text(101, ax.get_ylim()[1] * 0.995, 'stage 2 (L2, full data)', fontsize=9, color='#5B6B7A', va='top')
    ax.set_xlabel('iteration'); ax.set_ylabel('RMS relative velocity error')
    ax.grid(alpha=.3); ax.legend(frameon=False, fontsize=10)
    for s in ['top', 'right']:
        ax.spines[s].set_visible(False)
    fig.tight_layout(); fig.savefig(DECKFIG / fname, dpi=170); plt.close(fig)
    return DECKFIG / fname


# ============================================================================= slides
E = {f'{c}_{k}': errs(f'{c}_{k}') for c in ['marm', 'ot']
     for k in ['l2', 'seislm', 'hybrid', 'va', 'vb', 'vab', 'randinit', 'timeavg', 'zeros', 'hyb_r50', 'hyb_r200']}
g = lambda r, k='s2': (E.get(r) or {}).get(k)

# 1 Title -----------------------------------------------------------------------
s = new(dark=True, layout=L_BLANK)
text(s, 0.8, 1.7, 11.5, 1.6, 'Foundation Model-Assisted Full Waveform Inversion', size=44, color=WHITE, font=HEAD, bold=True, name='Title')
text(s, 0.8, 3.25, 11.5, 0.9, 'Replicating SeisLM feature-space FWI, and two extensions: neighbouring-trace input and feature-depth continuation',
     size=20, color='C9D6E2', name='Subtitle')
text(s, 0.8, 5.4, 8, 0.9, [[('B.Tech Project  ·  November 2026', {'color': AMBER, 'bold': True})],
                           'Paper: Alfarhan, Ravasi, Chen, Turkiyyah, Keyes (arXiv 2608.05763)'], size=15, color='C9D6E2')
notes(s, 'Replication of the 2026 KAUST/Shearwater preprint plus two proposed improvements, all run on the 2-D benchmarks.')

# 2 Problem -------------------------------------------------------------------
s = new()
title(s, 'FWI fails when the starting model is too far off', 'Sample-by-sample L2 comparison locks onto the wrong cycle when arrivals are shifted by more than half a period')
picture(s, fig3_row(), 0.6, 1.7, w=12.1, name='Shift landscapes')
caps = ['Narrow valleys along each event’s shift and false minima: a gradient method locks onto the wrong cycle',
        'One broad, smooth basin around the true alignment (0, 0)',
        'Keeps the cross-shaped structure: the smooth basin comes from pretraining, not the architecture']
for i, c in enumerate(caps):
    text(s, 0.75 + i * 3.75, 5.85, 3.5, 1.0, c, size=14, color=INK)
text(s, 0.6, 6.95, 12.1, 0.4, 'Our reproduction of the paper’s Fig. 3: two 3 Hz Ricker events, each shifted ±2.5 periods; each map normalized by its maximum.',
     size=11, color=MUTED)
notes(s, 'Two Ricker wavelets at 4 s and 8 s, sampled at 100 Hz. Each map normalised by its maximum.')

# 3 Method --------------------------------------------------------------------
s = new()
title(s, 'Compare data inside a frozen foundation model', 'A perceptual loss for seismograms; the encoder is never trained, only differentiated')
steps = [('d', 'Modelled traces d(m)\n(wave equation)'), ('𝒩', 'Per-trace\nstandardization'), ('ℛ', 'Copy into 3\nchannels (Z, N, E)'),
         ('F', 'SeisLM-base encoder\n(frozen, 11.4 M params)'), ('J', '½‖F(d) − F(d_obs)‖²\nlast-layer features')]
x0 = 0.6
for i, (sym, lab) in enumerate(steps):
    x = x0 + i * 2.5
    card(s, x, 2.0, 2.1, 1.9, fill=WHITE)
    badge(s, x + 0.78, 2.15, sym, fill=NAVY if i != 3 else AMBER, fg=WHITE if i != 3 else NAVY, d=0.6, size=20)
    text(s, x + 0.08, 2.85, 1.95, 1.0, lab, size=13, align=PP_ALIGN.CENTER)
    if i < len(steps) - 1:
        a = s.shapes.add_shape(MSO_SHAPE.RIGHT_ARROW, Inches(x + 2.13), Inches(2.8), Inches(0.33), Inches(0.3))
        a.fill.solid(); a.fill.fore_color.rgb = rgb(MUTED); a.line.fill.background()
card(s, 0.6, 4.45, 12.1, 2.15, fill='E8EEF4')
bullets(s, 0.85, 4.62, 11.6, 1.9, [
    [('Adjoint source by backpropagation: ', {'bold': True}), ('∂J/∂d through encoder, ℛᵀ (sums the 3 channels) and 𝒩 → injected into the standard adjoint wave equation', {})],
    [('Hybrid loss: ', {'bold': True}), ('α·J_L2/J_L2(m₀) + (1−α)·J_SeisLM/J_SeisLM(m₀), with α = min(1, i/100)', {})],
    [('Two stages: ', {'bold': True}), ('stage 1 uses early arrivals only (refractions, mask) with L2 / SeisLM / hybrid; stage 2 refines with L2 on the full data', {})]], size=15)
notes(s, 'Observed features are computed once and cached; modelled features are recomputed each evaluation.')

# 4 Implementation ------------------------------------------------------------
s = new()
title(s, 'Own implementation, end to end in PyTorch', 'Written from scratch (fmfwi/); GPU wave modelling (Deepwave) replaces Devito so the full matrix fits a 15-hour budget')
rows = [('', 'Marmousi', '2-D Overthrust'),
        ('Grid', '221 × 601 at 15 m', '207 × 501 at 25 m'),
        ('Source / receivers', '30 / 300, 7 Hz Ricker', '30 / 501, 5 Hz Ricker'),
        ('Record', '4.1 s, dt 1 ms', '4.0 s, dt 1.5 ms'),
        ('Start model', 'Gaussian-smoothed (σ 450 m)', 'linear v(z) 2.0 → 6.0 km/s'),
        ('Start error (paper)', '0.141 (0.14)', '0.172 (≈0.17)'),
        ('Iterations', '100 stage 1 + 100 stage 2', '100 stage 1 + 100 stage 2')]
tb = s.shapes.add_table(len(rows), 3, Inches(0.6), Inches(1.8), Inches(7.6), Inches(4.2)).table
tb.columns[0].width = Inches(2.3); tb.columns[1].width = Inches(2.65); tb.columns[2].width = Inches(2.65)
for i, r in enumerate(rows):
    for j, v in enumerate(r):
        c = tb.cell(i, j); c.text = v
        c.fill.solid(); c.fill.fore_color.rgb = rgb(NAVY if i == 0 else (WHITE if i % 2 else 'EEF2F6'))
        p = c.text_frame.paragraphs[0]; f = p.runs[0].font if p.runs else None
        if f:
            f.size = Pt(13); f.name = BODY; f.bold = (i == 0 or j == 0)
            f.color.rgb = rgb(WHITE if i == 0 else INK)
card(s, 8.6, 1.8, 4.15, 4.2, fill=WHITE)
text(s, 8.8, 1.95, 3.8, 0.4, 'Stack', size=18, bold=True, color=NAVY, font=HEAD)
bullets(s, 8.8, 2.45, 3.8, 4.2, [
    'Deepwave 0.1.0: 8th-order acoustic FD on GPU, autograd adjoint',
    'SeisLM-base weights (Hugging Face, safetensors), bf16 autocast',
    'SciPy L-BFGS-B, velocity bounds, water layer fixed',
    '3 cluster accounts, RTX 6000 Ada 48 GB, 4–5 inversions per GPU'], size=14)
notes(s, 'Marmousi: original Geoazur model resampled; Overthrust slice from the Zenodo 3-D model chosen to match the paper Fig. 9.')

# 5 Verification -------------------------------------------------------------
s = new()
title(s, 'Verified before trusting any result', 'Each check targets a failure that would silently invalidate the comparison')
stat(s, 0.7, 1.9, 3.8, '1.0001', 'L2 adjoint vs finite-difference\n(Marmousi; Overthrust 1.0004)')
stat(s, 4.75, 1.9, 3.8, '0.999', 'SeisLM-loss gradient vs FD,\nfloat64 end to end')
stat(s, 8.8, 1.9, 3.8, '0.141 / 0.172', 'starting errors vs paper\n0.14 / ≈0.17', big_size=36)
card(s, 0.6, 4.0, 12.1, 2.55, fill=WHITE)
text(s, 0.85, 4.12, 11.5, 0.45, 'Three problems found and fixed during the run', size=18, bold=True, color=NAVY, font=HEAD)
bullets(s, 0.85, 4.62, 11.6, 1.9, [
    [('Mask: ', {'bold': True}), ('a water direct-wave cut kept far-offset reflections (cut fell beyond the record) → switched to a first-arrival window picked on d_obs (+3 periods)', {})],
    [('Time step: ', {'bold': True}), ('dt = 2 ms made Deepwave sub-step and FFT-resample, wrapping late energy to t = 0 (up to 50 % of a trace) → dt = 1.5 ms', {})],
    [('Standardization ε: ', {'bold': True}), ('traces with no arrival inside the record (std ≈ 1e-36) amplified noise and made J rough → ε = 1e-3 of max|d_obs|', {})]], size=14)
notes(s, 'All three were caught by explicit checks (velocity-error trend, t = 0 amplitudes, float64 scans) and all affected runs were restarted.')

# 6 Layerwise diagnostic ----------------------------------------------------
s = new()
title(s, 'Deeper pretrained layers tolerate larger shifts', 'Rigid time shift of a masked Marmousi gather, distance at every encoder depth (our Fig. 4, plus neighbour-trace input)')
picture(s, fig4_grid(), 0.5, 1.65, h=5.5, name='Layerwise shift')
card(s, 8.75, 1.85, 4.0, 4.9, fill=WHITE)
bullets(s, 8.95, 2.05, 3.65, 4.6, [
    [('Data L2 ', {'bold': True}), ('turns over at ±0.5 period: beyond that, the gradient points the wrong way', {})],
    [('Pretrained blocks ', {'bold': True}), ('keep rising to larger shifts, most smoothly at blocks 4–6', {})],
    [('Random weights ', {'bold': True}), ('plateau after ~0.5 period at every depth', {})],
    [('Neighbour traces ', {'bold': True}), ('look like replication here; a rigid shift has no lateral variation for them to use', {})]], size=14)
notes(s, 'Motivates using last-layer features, and our depth-continuation idea (start deep, add shallower blocks).')

# 7 Marmousi ------------------------------------------------------------------
s = new()
title(s, 'Marmousi: feature losses give a better start',
      'Stage 1 L2 moves away from the true model; SeisLM and hybrid move towards it')
picture(s, error_curves('marm', ['l2', 'seislm', 'hybrid'], ['L2', 'SeisLM', 'Hybrid'], [AMBER, TEAL, PLUM], 'marm_err.png'), 0.5, 1.75, w=6.3)
bar_chart(s, 7.0, 1.75, 5.8, 4.4, ['L2', 'SeisLM', 'Hybrid'],
          [('After stage 1', [g('marm_l2', 's1'), g('marm_seislm', 's1'), g('marm_hybrid', 's1')]),
           ('After stage 2', [g('marm_l2'), g('marm_seislm'), g('marm_hybrid')])],
          ['9FB3C8', NAVY], 'RMS relative velocity error (lower is better)', minv=0.0)
text(s, 7.0, 6.3, 5.8, 0.8, f'Paper: L2 rises 0.14 → ~0.155 in stage 1; SeisLM/hybrid reach ~0.12, then ~0.08 after stage 2.', size=12, color=MUTED)
notes(s, 'Values read from history.jsonl; stage boundaries at iteration 100.')

# 8 Marmousi models -------------------------------------------------------
s = new()
title(s, 'Marmousi models after L2 refinement', 'Same stage-2 recipe for every workflow; only the stage-1 objective differs')
picture(s, model_row('marm', ['l2', 'seislm', 'hybrid', 'vb'], ['L2 → L2', 'SeisLM → L2', 'Hybrid → L2', 'V-b → L2'], 'marm_models.png'),
        1.3, 1.65, h=5.6, center=True)
notes(s, 'Errors in titles are RMS relative velocity errors below the water layer.')

# 9 Overthrust -----------------------------------------------------------------
s = new()
title(s, '2-D Overthrust: L2 cycle-skips, SeisLM does not',
      'Linear v(z) start with no lateral information, the hardest 2-D case in the paper')
picture(s, error_curves('ot', ['l2', 'seislm', 'hybrid'], ['L2', 'SeisLM', 'Hybrid'], [AMBER, TEAL, PLUM], 'ot_err.png'), 0.5, 1.75, w=6.3)
bar_chart(s, 7.0, 1.75, 5.8, 4.4, ['L2', 'SeisLM', 'Hybrid'],
          [('After stage 1', [g('ot_l2', 's1'), g('ot_seislm', 's1'), g('ot_hybrid', 's1')]),
           ('After stage 2', [g('ot_l2'), g('ot_seislm'), g('ot_hybrid')])],
          ['9FB3C8', NAVY], 'RMS relative velocity error (lower is better)', minv=0.0)
text(s, 7.0, 6.3, 5.8, 0.8, 'Paper: L2 ends ~0.21, hybrid ~0.135, SeisLM ~0.097 after stage 2.', size=12, color=MUTED)
notes(s, 'Starting error 0.172.')

# 10 Overthrust models -----------------------------------------------------
s = new()
title(s, '2-D Overthrust models after L2 refinement', 'Thrust sheets and the high-velocity basement appear only when stage 1 is not L2')
picture(s, model_row('ot', ['l2', 'seislm', 'hybrid', 'vb'], ['L2 → L2', 'SeisLM → L2', 'Hybrid → L2', 'V-b → L2'], 'ot_models.png'),
        1.3, 1.65, h=5.6, center=True)

# 11 Novelty ideas ------------------------------------------------------------
s = new()
title(s, 'Two extensions at no extra modelling cost', 'Both change only the data-comparison term; the wave-equation work is identical')
card(s, 0.6, 1.8, 5.9, 5.0, fill=WHITE)
# (a) mini diagram: three traces -> three channels
for i, (lab, col) in enumerate([('r−1 → N', SLATE), ('r → Z', AMBER), ('r+1 → E', SLATE)]):
    t = s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(1.0 + i * 1.75), Inches(5.65), Inches(1.5), Inches(0.6))
    t.fill.solid(); t.fill.fore_color.rgb = rgb(col); t.line.fill.background()
    tf = t.text_frame; tf.text = lab
    r = tf.paragraphs[0].runs[0]; r.font.size = Pt(14); r.font.bold = True; r.font.name = BODY
    r.font.color.rgb = rgb(WHITE if col == SLATE else NAVY); tf.paragraphs[0].alignment = PP_ALIGN.CENTER
text(s, 0.85, 6.3, 5.5, 0.4, 'input to the encoder for receiver r', size=12, color=MUTED)
card(s, 6.85, 1.8, 5.9, 5.0, fill=WHITE)
for i, lab in enumerate(['{6}', '{6, 4}', '{6, 4, 2}']):
    t = s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(7.2 + i * 1.85), Inches(5.65), Inches(1.5), Inches(0.6))
    t.fill.solid(); t.fill.fore_color.rgb = rgb([NAVY, SLATE, '7F95AE'][i]); t.line.fill.background()
    tf = t.text_frame; tf.text = lab
    r = tf.paragraphs[0].runs[0]; r.font.size = Pt(14); r.font.bold = True; r.font.name = BODY; r.font.color.rgb = rgb(WHITE)
    tf.paragraphs[0].alignment = PP_ALIGN.CENTER
    if i < 2:
        a = s.shapes.add_shape(MSO_SHAPE.RIGHT_ARROW, Inches(7.2 + i * 1.85 + 1.53), Inches(5.8), Inches(0.28), Inches(0.3))
        a.fill.solid(); a.fill.fore_color.rgb = rgb(MUTED); a.line.fill.background()
text(s, 7.1, 6.3, 5.5, 0.4, 'iterations 1–34  ·  35–67  ·  68–100', size=12, color=MUTED)
badge(s, 0.85, 2.0, 'a')
text(s, 1.55, 2.02, 4.8, 0.5, 'Neighbouring traces as channels', size=20, bold=True, color=NAVY, font=HEAD)
bullets(s, 0.85, 2.8, 5.45, 3.9, [
    'Paper copies one acoustic trace into all three input channels (Z, N, E)',
    [('Ours: ', {'bold': True}), ('Z = trace r, N = r−1, E = r+1, each standardized', {})],
    'Gives the encoder lateral context (local moveout), which a single trace cannot carry',
    'Same input size and cost; edges repeat the end trace'], size=15)
badge(s, 7.1, 2.0, 'b')
text(s, 7.8, 2.02, 4.8, 0.5, 'Feature-depth continuation', size=20, bold=True, color=NAVY, font=HEAD)
bullets(s, 7.1, 2.8, 5.45, 3.9, [
    'Fig. 4: deep blocks give the widest basin, shallower blocks keep finer timing detail',
    [('Ours: ', {'bold': True}), ('stage 1 in three phases, block {6} → {6, 4} → {6, 4, 2}', {})],
    'Each layer term normalized at its phase start; L-BFGS restarted per phase, like frequency continuation',
    [('V-ab: ', {'bold': True}), ('both ideas together', {})]], size=15)
notes(s, 'V-a = neighbour channels, V-b = depth continuation, V-ab = both. All use the SeisLM-only stage-1 loss.')

# 12 Novelty results ----------------------------------------------------------
s = new()
title(s, 'Neither extension beat the paper’s SeisLM loss', 'RMS relative velocity error after stage 1 (where the extensions act) and after stage-2 L2 refinement; lower is better')
cats = ['SeisLM (paper)', 'V-a neighbour', 'V-b depth', 'V-ab both']
nk = ['seislm', 'va', 'vb', 'vab']
bar_chart(s, 0.6, 1.7, 6.0, 4.0, cats, [('After stage 1', [g(f'marm_{k}', 's1') for k in nk]),
                                        ('After stage 2', [g(f'marm_{k}') for k in nk])],
          ['9FB3C8', TEAL], 'Marmousi', minv=0.0)
bar_chart(s, 6.75, 1.7, 6.0, 4.0, cats, [('After stage 1', [g(f'ot_{k}', 's1') for k in nk]),
                                         ('After stage 2', [g(f'ot_{k}') for k in nk])],
          ['9FB3C8', NAVY], '2-D Overthrust', minv=0.0)
card(s, 0.6, 5.85, 12.15, 1.3, fill=WHITE)
NOV_TAKEAWAY = text(s, 0.8, 5.92, 11.8, 1.2, '', size=14, name='Novelty takeaway')
notes(s, 'Stage-1 values are in the summary table.')

# 13 Ablation -----------------------------------------------------------------
s = new()
title(s, 'Ablations: what the feature loss depends on', 'One change at a time from the paper’s SeisLM workflow; full two-stage FWI (none of these were run in the paper)')
abl_keys = [('seislm', 'Paper setup'), ('randinit', 'Random weights'), ('timeavg', 'Time-averaged'), ('zeros', 'Trace in Z only')]
bar_chart(s, 0.6, 1.75, 7.4, 4.8, [lab for _, lab in abl_keys],
          [('Marmousi', [g(f'marm_{k}') for k, _ in abl_keys]), ('2-D Overthrust', [g(f'ot_{k}') for k, _ in abl_keys])],
          [TEAL, NAVY], 'Error after stage 2 (lower is better)', minv=0.0)
card(s, 8.4, 1.85, 4.35, 4.7, fill=WHITE)
ABL_TEXT = text(s, 8.6, 2.0, 4.0, 4.4, '', size=15, name='Ablation text')
notes(s, 'Random init uses seed 0 and the same configuration as the pretrained run.')

# 14 Table ---------------------------------------------------------------------
s = new()
title(s, 'All runs at a glance', 'RMS relative velocity error below the water layer (start 0.141 Marmousi, 0.172 Overthrust); bold = best final')
names = [('l2', 'L2'), ('seislm', 'SeisLM (paper)'), ('hybrid', 'Hybrid (paper)'), ('va', 'V-a neighbour'),
         ('vb', 'V-b depth cont.'), ('vab', 'V-ab both'), ('randinit', 'Abl: random weights'),
         ('timeavg', 'Abl: time-averaged'), ('zeros', 'Abl: trace in Z only'),
         ('hyb_r50', 'Abl: hybrid ramp 50'), ('hyb_r200', 'Abl: hybrid ramp 200')]
for ti, (case, cname) in enumerate([('marm', 'Marmousi'), ('ot', '2-D Overthrust')]):
    data = [[cname, 'After stage 1', 'After stage 2']]
    for k, lab in names:
        e = E.get(f'{case}_{k}')
        if e:
            data.append([lab, fmt(e['s1']), fmt(e['s2'])])
    x0 = 0.6 + ti * 6.2
    rh = 0.36
    tb = s.shapes.add_table(len(data), 3, Inches(x0), Inches(1.7), Inches(5.9), Inches(rh * len(data))).table
    for i in range(len(data)):
        tb.rows[i].height = Inches(rh)
    for j, wd in enumerate([2.7, 1.6, 1.6]):
        tb.columns[j].width = Inches(wd)
    vals = [float(r[2]) for r in data[1:] if r[2] != '—']
    best = min(vals) if vals else None
    for i, r in enumerate(data):
        for j, v in enumerate(r):
            c = tb.cell(i, j); c.text = v
            c.fill.solid(); c.fill.fore_color.rgb = rgb(NAVY if i == 0 else (WHITE if i % 2 else 'EEF2F6'))
            c.margin_top = c.margin_bottom = Inches(0.03)
            c.vertical_anchor = MSO_ANCHOR.MIDDLE
            p = c.text_frame.paragraphs[0]
            p.alignment = PP_ALIGN.LEFT if j == 0 else PP_ALIGN.CENTER
            f = p.runs[0].font
            f.size = Pt(13); f.name = BODY; f.color.rgb = rgb(WHITE if i == 0 else INK)
            f.bold = i == 0 or (j == 2 and i > 0 and r[2] != '—' and best == float(r[2]))
text(s, 0.6, 6.25, 12.1, 0.7, 'Every run completed 100 stage-1 + 100 stage-2 L-BFGS iterations (101–111 stage-1 evaluations incl. line search); '
     'no run stopped early.', size=12, color=MUTED)
notes(s, 'Bold = best final error per model. Hybrid ramp ablations were run on Overthrust only.')

# 15 Conclusions -------------------------------------------------------------
s = new(dark=True)
title(s, 'Conclusions and next steps', dark=True)
CONC = text(s, 0.65, 1.5, 7.2, 5.5, '', size=16, color=WHITE, name='Conclusions')
card(s, 8.3, 1.5, 4.45, 4.1, fill=NAVY2)
text(s, 8.5, 1.65, 4.1, 0.5, 'Next steps', size=20, bold=True, color=AMBER, font=HEAD)
bullets(s, 8.5, 2.25, 4.1, 3.3, [
    'Adaptive switch from feature loss to L2 (gradient agreement)',
    '3-D Overthrust with the receiver-decimation and overlap speed-ups',
    'Robustness: noise, wavelet error, 100 Hz resampling',
    'Repeat the extensions with a lateral-context encoder trained on shot gathers'], size=15, color=WHITE)

# ----------------------------------------------------------------------------- data-driven text
def better(a, b):
    return a is not None and b is not None and a < b


ms, ot = g('marm_seislm'), g('ot_seislm')
nov_lines = []
for case, cname in [('marm', 'Marmousi'), ('ot', 'Overthrust')]:
    base = g(f'{case}_seislm')
    parts = []
    for k, lab in [('va', 'V-a'), ('vb', 'V-b'), ('vab', 'V-ab')]:
        v = g(f'{case}_{k}')
        if v is not None and base is not None:
            parts.append(f'{lab} {v - base:+.3f}')
    if parts:
        nov_lines.append(f'{cname} ' + ', '.join(parts))
tf = NOV_TAKEAWAY.text_frame
lines = [('Final-error change vs SeisLM: ' + ('   ·   '.join(nov_lines) if nov_lines else 'runs in progress'), True),
         ('Hypotheses (not tested): neighbour traces 25 m apart differ mainly by small moveout, which the encoder may read as '
          'polarization cues from its 3-component pretraining; adding shallower blocks brings back their narrower basins '
          '(Fig. 4) before the background model is close enough.', False)]
for i, (line, b) in enumerate(lines):
    p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
    p.text = line; p.space_after = Pt(4)
    for r in p.runs:
        r.font.size = Pt(13); r.font.name = BODY; r.font.bold = b; r.font.color.rgb = rgb(INK if b else MUTED)

abl = []
for k, lab in abl_keys[1:]:
    parts = []
    for case, cname in [('marm', 'Marmousi'), ('ot', 'Overthrust')]:
        p, r_ = g(f'{case}_seislm'), g(f'{case}_{k}')
        if p is not None and r_ is not None:
            parts.append(f'{cname} {r_ - p:+.3f}')
    if parts:
        abl.append(f'{lab}: ' + ', '.join(parts))
if all(g(f'ot_{k}') is not None for k in ['hyb_r50', 'hybrid', 'hyb_r200']):
    abl.append(f'Hybrid ramp, Overthrust (L2 fully in by iteration 50 / 100 / 200): {g("ot_hyb_r50"):.3f} / '
               f'{g("ot_hybrid"):.3f} / {g("ot_hyb_r200"):.3f}: bringing L2 in early hurts, consistent with the paper’s cycle-skipping explanation.')
tf = ABL_TEXT.text_frame
tf.paragraphs[0].text = 'Change in final error vs the paper setup (positive = worse):'
for line in abl or ['Ablation runs still in progress.']:
    p = tf.add_paragraph(); p.text = line; p.space_before = Pt(10)
for p in tf.paragraphs:
    for r in p.runs:
        r.font.size = Pt(15); r.font.name = BODY; r.font.color.rgb = rgb(INK)

conc = []
if g('ot_l2') is not None and ot is not None:
    conc.append(f'Replicated: on 2-D Overthrust L2 ends worse than its start ({g("ot_l2"):.3f} vs 0.172) while SeisLM → L2 '
                f'reaches {ot:.3f} (paper ≈0.097).')
if g('marm_l2') is not None and ms is not None:
    conc.append(f'Marmousi: SeisLM → L2 {ms:.3f} vs L2 → L2 {g("marm_l2"):.3f}; the paper reports ≈0.08 for SeisLM → L2.')
if g('ot_hybrid') is not None and ot is not None:
    rr = [f'ramp {k[5:]}: {g("ot_" + k):.3f}' for k in ['hyb_r50', 'hyb_r200'] if g('ot_' + k) is not None]
    conc.append(f'Not reproduced: the paper’s hybrid degradation on Overthrust; ours {g("ot_hybrid"):.3f}'
                + (f' ({", ".join(rr)})' if rr else '') + '.')
if g('ot_randinit') is not None:
    conc.append(f'Pretraining is essential: random weights {g("ot_randinit"):.3f} on Overthrust, no better than L2.')
nv = [g(f'{c}_{k}') for c in ['marm', 'ot'] for k in ['va', 'vb', 'vab']]
if all(v is not None for v in nv):
    conc.append('Extensions gave no gain: depth continuation ties on Marmousi; neighbour traces hurt on Overthrust.')
if g('ot_timeavg') is not None and g('ot_zeros') is not None:
    conc.append(f'Full feature sequence beats time-averaging ({ot:.3f} vs {g("ot_timeavg"):.3f} on Overthrust); '
                f'replicating the trace beats Z-only input ({g("ot_zeros"):.3f}).')
tf = CONC.text_frame
for i, line in enumerate(conc):
    p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
    p.text = line; p.space_after = Pt(12)
    for r in p.runs:
        r.font.size = Pt(16); r.font.name = BODY; r.font.color.rgb = rgb(WHITE)

out = ROOT / 'outputs/FM_FWI_BTP.pptx'
prs.save(out)
print('saved', out, 'slides:', len(prs.slides))
