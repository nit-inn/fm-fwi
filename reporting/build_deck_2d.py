"""Build the 2-D presentation for the supervisor (outputs/FM_FWI_BTP_2D.pptx).

Run with the deck venv:  python reporting/build_deck_2d.py
Needs outputs/runs/* (pull_outputs.ps1), outputs/figures/* (analyze.py) and the deck figures written by build_deck.py
(regenerated here as well).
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
from pptx.oxml.ns import qn
from lxml import etree

ROOT = Path(__file__).resolve().parents[1]
RUNS, FIG, DECKFIG = ROOT / 'outputs/runs', ROOT / 'outputs/figures', ROOT / 'outputs/deck_figures'
DECKFIG.mkdir(parents=True, exist_ok=True)

NAVY, NAVY2, SAND, WHITE = '0F2A43', '1D4466', 'F4F6F8', 'FFFFFF'
INK, MUTED, AMBER, TEAL, CORAL, PLUM, SLATE = '1B2733', '5B6B7A', 'E8A33D', '2A9D8F', 'D1495B', '8E6CC2', '3D5A80'
PALE = 'E8EEF4'
HEAD, BODY = 'Cambria', 'Calibri'
rgb = lambda h: RGBColor.from_string(h)

prs = Presentation()
prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
L_TITLE_ONLY = prs.slide_layouts[5]
L_BLANK = prs.slide_layouts[6]
PAGE = [0]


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
                s2=s2[-1]['rms_rel'] if s2 else None)


def fmt(x):
    return '—' if x is None else f'{x:.3f}'


E = {f'{c}_{k}': errs(f'{c}_{k}') for c in ['marm', 'ot']
     for k in ['l2', 'seislm', 'hybrid', 'va', 'vb', 'vab', 'randinit', 'timeavg', 'zeros', 'hyb_r50', 'hyb_r200']}
g = lambda r, k='s2': (E.get(r) or {}).get(k)
for r in ['marm_l2', 'marm_seislm', 'marm_hybrid', 'ot_l2', 'ot_seislm', 'ot_hybrid']:
    assert g(r) is not None, f'missing run {r}'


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


def bullets(slide, x, y, w, h, items, size=16, color=INK, name=None, gap=8):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    if name:
        tb.name = name
    tf = tb.text_frame; tf.word_wrap = True
    for i, it in enumerate(items):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.space_after = Pt(gap)
        pPr = p._p.get_or_add_pPr()
        pPr.set('marL', str(Emu(Inches(0.28)))); pPr.set('indent', str(-Emu(Inches(0.28))))
        bu = etree.SubElement(pPr, qn('a:buChar')); bu.set('char', '•')
        segs = it if isinstance(it, list) else [(it, {})]
        for s, o in segs:
            r = p.add_run(); r.text = s
            r.font.name = BODY; r.font.size = Pt(o.get('size', size)); r.font.bold = o.get('bold', False)
            r.font.color.rgb = rgb(o.get('color', color))
    return tb


def title(slide, t, sub=None, kicker=None, dark=False):
    ph = slide.shapes.title
    ph.left, ph.top, ph.width, ph.height = Inches(0.6), Inches(0.42), Inches(12.1), Inches(0.8)
    tf = ph.text_frame
    tf.text = t
    p = tf.paragraphs[0]; p.alignment = PP_ALIGN.LEFT
    tf.vertical_anchor = MSO_ANCHOR.TOP
    for r in p.runs:
        r.font.name = HEAD; r.font.size = Pt(30 if len(t) <= 56 else 26); r.font.bold = True
        r.font.color.rgb = rgb(WHITE if dark else NAVY)
    if kicker:
        text(slide, 0.62, 0.14, 8.0, 0.32, kicker.upper(), size=11, bold=True, color=(AMBER if dark else TEAL), name='Section')
    if sub:
        text(slide, 0.62, 1.17, 12.0, 0.45, sub, size=15, color=('C9D6E2' if dark else MUTED), italic=True, name='Subtitle')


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
    c.shadow.inherit = False
    tf = c.text_frame; tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.text = label
    p = tf.paragraphs[0]; p.alignment = PP_ALIGN.CENTER
    r = p.runs[0]; r.font.size = Pt(size); r.font.bold = True; r.font.color.rgb = rgb(fg); r.font.name = HEAD
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    return c


def box(slide, x, y, w, h, label, fill=NAVY, fg=WHITE, size=14, bold=True):
    t = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    t.adjustments[0] = 0.12
    t.fill.solid(); t.fill.fore_color.rgb = rgb(fill); t.line.fill.background(); t.shadow.inherit = False
    tf = t.text_frame; tf.word_wrap = True
    tf.margin_left = tf.margin_right = Inches(0.06)
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    lines = label.split('\n')
    for i, line in enumerate(lines):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = PP_ALIGN.CENTER
        r = p.add_run(); r.text = line
        r.font.size = Pt(size if i == 0 else size - 2); r.font.bold = bold and i == 0; r.font.name = BODY
        r.font.color.rgb = rgb(fg)
    return t


def arrow(slide, x, y, w=0.33, h=0.3, shape=MSO_SHAPE.RIGHT_ARROW, color=MUTED):
    a = slide.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    a.fill.solid(); a.fill.fore_color.rgb = rgb(color); a.line.fill.background(); a.shadow.inherit = False
    return a


def stat(slide, x, y, w, big, small, color=NAVY, big_size=40):
    text(slide, x, y, w, 0.8, big, size=big_size, color=color, font=HEAD, bold=True)
    text(slide, x, y + 0.8, w, 0.7, small, size=13, color=MUTED)


def picture(slide, path, x, y, w=None, h=None, name=None, center=False):
    pic = slide.shapes.add_picture(str(path), Inches(x), Inches(y), Inches(w) if w else None, Inches(h) if h else None)
    if center:
        pic.left = int((prs.slide_width - pic.width) / 2)
    if name:
        pic.name = name
    return pic


def notes(slide, s):
    slide.notes_slide.notes_text_frame.text = s


def new(dark=False, layout=None, number=True):
    s = prs.slides.add_slide(layout or L_TITLE_ONLY)
    bg(s, NAVY if dark else SAND)
    PAGE[0] += 1
    if number:
        text(s, 11.9, 7.05, 1.1, 0.32, str(PAGE[0]), size=11, color=('8FA3B8' if dark else MUTED), align=PP_ALIGN.RIGHT,
             name='Slide number')
        text(s, 0.62, 7.05, 8.0, 0.32, 'Foundation Model-Assisted FWI  ·  B.Tech Project', size=11,
             color=('8FA3B8' if dark else '9AA7B4'), name='Footer')
    return s


def table(slide, x, y, colw, data, rh=0.38, size=13, bold_cells=(), fills=None):
    tb = slide.shapes.add_table(len(data), len(colw), Inches(x), Inches(y), Inches(sum(colw)), Inches(rh * len(data))).table
    for i in range(len(data)):
        tb.rows[i].height = Inches(rh)
    for j, wd in enumerate(colw):
        tb.columns[j].width = Inches(wd)
    for i, r in enumerate(data):
        for j, v in enumerate(r):
            c = tb.cell(i, j); c.text = v
            c.fill.solid()
            c.fill.fore_color.rgb = rgb(NAVY if i == 0 else ((fills or {}).get((i, j)) or (WHITE if i % 2 else 'EEF2F6')))
            c.margin_top = c.margin_bottom = Inches(0.03)
            c.vertical_anchor = MSO_ANCHOR.MIDDLE
            p = c.text_frame.paragraphs[0]
            p.alignment = PP_ALIGN.LEFT if j == 0 else PP_ALIGN.CENTER
            if p.runs:
                f = p.runs[0].font
                f.size = Pt(size); f.name = BODY; f.color.rgb = rgb(WHITE if i == 0 else INK)
                f.bold = i == 0 or (i, j) in bold_cells
    return tb


def bar_chart(slide, x, y, w, h, cats, series, colors, ttl, maxv=None, minv=0.0, num_fmt='0.000'):
    cd = CategoryChartData(); cd.categories = cats
    for name, vals in series:
        cd.add_series(name, list(vals))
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


# ----------------------------------------------------------------------------- figures
def model_row(case, keys, labels, fname, stage='s2'):
    z = np.load(ROOT / 'data/models' / ('marmousi.npz' if case == 'marm' else 'overthrust2d.npz'))
    vt, v0, nw = z['v_true'], z['v_init'], int(z['n_water'])
    dx = 0.015 if case == 'marm' else 0.025
    vmax = 5.5 if case == 'marm' else 6.0
    err = lambda v: np.sqrt(np.mean(((v - vt)[nw:] / vt[nw:]) ** 2))
    panels = [('True model', vt), (f'Initial (err {err(v0):.3f})', v0)]
    for k, lab in zip(keys, labels):
        v = np.load(RUNS / f'{case}_{k}' / f'v_end_{stage}.npy'); panels.append((f'{lab} (err {err(v):.3f})', v))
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
    for a in axs[:, 0]:
        a.set_ylabel('depth (km)', fontsize=10)
    for a in axs[-1]:
        a.set_xlabel('distance (km)', fontsize=10)
    fig.colorbar(im, ax=axs, shrink=0.7, label='velocity (km/s)', pad=0.01)
    fig.savefig(DECKFIG / fname, dpi=150, bbox_inches='tight'); plt.close(fig)
    return DECKFIG / fname


def fig3_row(fname='fig3_row.png'):
    z = np.load(RUNS / 'diagnostics' / 'fig3.npz'); sh = z['shifts_ms']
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
    z = np.load(RUNS / 'diagnostics' / 'fig4.npz'); sh = z['shifts_periods']; layers = z['layers']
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
        it = [r['it'] for r in h['it']]; e = [r['rms_rel'] for r in h['it']]
        ax.plot(it, e, color='#' + c, lw=2, label=lab)
    ax.axvline(100, color='#8899A6', ls='--', lw=1)
    ax.text(101, ax.get_ylim()[1] * 0.995, 'stage 2 (L2, full data)', fontsize=9, color='#5B6B7A', va='top')
    ax.text(2, ax.get_ylim()[1] * 0.995, 'stage 1 (early arrivals)', fontsize=9, color='#5B6B7A', va='top')
    ax.set_xlabel('iteration'); ax.set_ylabel('RMS relative velocity error')
    ax.grid(alpha=.3); ax.legend(frameon=False, fontsize=10, loc='center right')
    for s in ['top', 'right']:
        ax.spines[s].set_visible(False)
    fig.tight_layout(); fig.savefig(DECKFIG / fname, dpi=170); plt.close(fig)
    return DECKFIG / fname


def gradients(fname='ot_grad.png'):
    z = np.load(ROOT / 'data/models/overthrust2d.npz'); nw = int(z['n_water'])
    fig, axs = plt.subplots(2, 1, figsize=(9, 6.0), sharex=True)
    for a, k, t in zip(axs, ['l2', 'seislm'], ['L2 misfit', 'SeisLM feature misfit']):
        gr = np.load(RUNS / f'ot_{k}' / 'grad_first.npy')
        nz, nx = gr.shape
        clip = np.percentile(np.abs(gr[nw:]), 99)
        a.imshow(gr / clip, cmap='RdBu_r', vmin=-1, vmax=1, aspect='auto', extent=[0, nx * 0.025, nz * 0.025, 0])
        a.set_title(f'First-iteration gradient: {t}', fontsize=13); a.set_ylabel('depth (km)')
    axs[1].set_xlabel('distance (km)')
    fig.tight_layout(); fig.savefig(DECKFIG / fname, dpi=160); plt.close(fig)
    return DECKFIG / fname


# ============================================================================= slides
# 1 Title -----------------------------------------------------------------------------
s = new(dark=True, layout=L_BLANK, number=False)
text(s, 0.8, 0.9, 6, 0.4, 'B.TECH PROJECT', size=14, bold=True, color=AMBER, name='Kicker')
text(s, 0.8, 1.6, 11.5, 1.8, 'Foundation Model-Assisted Full Waveform Inversion', size=44, color=WHITE, font=HEAD, bold=True,
     name='Title')
text(s, 0.8, 3.3, 11.2, 1.0, 'Replication on 2-D benchmarks, two proposed extensions, and ablation studies',
     size=22, color='C9D6E2', name='Subtitle')
ln = s.shapes.add_connector(1, Inches(0.85), Inches(4.55), Inches(4.0), Inches(4.55))
ln.line.color.rgb = rgb(AMBER); ln.line.width = Pt(2)
text(s, 0.8, 4.8, 11, 1.2, ['Paper replicated: Alfarhan, Ravasi, Chen, Turkiyyah & Keyes, “Foundation Model-Assisted Full Waveform '
                            'Inversion”, arXiv 2608.05763 (2026)',
                            'Own implementation in PyTorch · experiments on the institute GPU cluster · November 2026'],
     size=15, color='C9D6E2')
notes(s, 'Scope of this talk: the 2-D experiments (Marmousi and 2-D Overthrust), which are complete. The 3-D Overthrust '
         'experiment is running now and is mentioned only under next steps.')

# 2 Outline -----------------------------------------------------------------------------
s = new()
title(s, 'Outline')
parts = [('1', 'Background', 'Full waveform inversion and the cycle-skipping problem'),
         ('2', 'The paper', 'Comparing seismograms inside a frozen seismic foundation model'),
         ('3', 'Our implementation', 'Pipeline, setup, and correctness checks'),
         ('4', 'Replication results', 'Marmousi and 2-D Overthrust against the paper'),
         ('5', 'Our extensions', 'Neighbouring-trace input and feature-depth continuation'),
         ('6', 'Ablations & conclusions', 'What the method depends on; next steps')]
for i, (n, h, d) in enumerate(parts):
    col, row = i % 2, i // 2
    x, y = 0.6 + col * 6.15, 1.55 + row * 1.75
    card(s, x, y, 5.95, 1.5)
    badge(s, x + 0.3, y + 0.42, n, fill=NAVY if i not in (4,) else AMBER, fg=WHITE if i not in (4,) else NAVY, d=0.66, size=20)
    text(s, x + 1.2, y + 0.28, 4.6, 0.45, h, size=20, bold=True, color=NAVY, font=HEAD)
    text(s, x + 1.2, y + 0.78, 4.6, 0.6, d, size=14, color=MUTED)

# 3 FWI background ----------------------------------------------------------------------
s = new()
title(s, 'Full waveform inversion: fit every wiggle of the recorded data',
      'Recover the subsurface velocity model m by matching simulated seismograms d(m) to the field recordings d_obs',
      kicker='Background')
steps = [('Velocity model m', 'current estimate', NAVY), ('Forward modelling', 'acoustic wave eq. → d(m)', SLATE),
         ('Misfit J(m)', 'compare d(m) with d_obs', AMBER), ('Adjoint gradient', '∂J/∂m, one extra solve', SLATE),
         ('Update m', 'L-BFGS step', NAVY)]
for i, (h, d, c) in enumerate(steps):
    x = 0.6 + i * 2.5
    box(s, x, 1.9, 2.1, 1.15, f'{h}\n{d}', fill=c, fg=NAVY if c == AMBER else WHITE, size=15)
    if i < 4:
        arrow(s, x + 2.12, 2.33)
arrow(s, 1.65, 3.25, w=10.05, h=0.32, shape=MSO_SHAPE.LEFT_ARROW, color='B8C2CC')
text(s, 4.5, 3.6, 4.4, 0.4, 'repeat until the data fit', size=13, color=MUTED, align=PP_ALIGN.CENTER, italic=True)
card(s, 0.6, 4.25, 5.95, 2.6)
text(s, 0.85, 4.4, 5.5, 0.45, 'Why it is attractive', size=18, bold=True, color=NAVY, font=HEAD)
bullets(s, 0.85, 4.9, 5.5, 1.9, ['Uses the full waveform, not just travel times → wavelength-scale resolution',
                                 'Standard misfit: J = ½ Σ (d(m) − d_obs)², sample by sample (L2)'], size=15)
card(s, 6.8, 4.25, 5.95, 2.6, fill='FBEFD9')
text(s, 7.05, 4.4, 5.5, 0.45, 'Why it is hard', size=18, bold=True, color=NAVY, font=HEAD)
bullets(s, 7.05, 4.9, 5.5, 1.9, ['J is highly non-convex in m: a local optimizer needs a start that predicts arrivals '
                                 'to within half a period',
                                 [('Otherwise: cycle skipping ', {'bold': True}), ('— the wrong wiggles are matched and the '
                                                                                  'model converges to a wrong answer', {})]],
        size=15)
notes(s, 'Tarantola (1984); Virieux & Operto (2009). The half-period criterion is the classical cycle-skipping condition.')

# 4 Cycle skipping & fig 3 --------------------------------------------------------------
s = new()
title(s, 'Cycle skipping, and why a foundation model helps',
      'Misfit as a function of time shifts of two seismic events (our reproduction of the paper’s Fig. 3)', kicker='Background')
picture(s, fig3_row(), 0.6, 1.7, w=12.1, name='Shift landscapes')
caps = [('L2: ', 'narrow valleys along each event’s shift and false minima; a gradient method locks onto the wrong cycle'),
        ('Pretrained SeisLM: ', 'one broad, smooth basin around the true alignment (0, 0)'),
        ('Random weights: ', 'same network untrained keeps the cross-shaped structure, so the basin comes from pretraining')]
for i, (b, c) in enumerate(caps):
    text(s, 0.75 + i * 3.75, 5.85, 3.55, 1.1, [[(b, {'bold': True}), (c, {})]], size=14, color=INK)
notes(s, 'Two 3 Hz Ricker events, each shifted ±2.5 periods; each map normalized by its maximum.')

# 5 Paper crux -----------------------------------------------------------------------
s = new()
title(s, 'The paper in one slide', 'Alfarhan et al., arXiv 2608.05763 (KAUST, 2026)', kicker='The paper')
cols3 = [('Idea', AMBER, ['Measure the misfit in the feature space of a frozen seismic foundation model (SeisLM), '
                          'not sample by sample',
                          'Features are tolerant to time shifts → wider basin of attraction, less cycle skipping']),
         ('How', TEAL, ['Standardize each trace, copy it into the 3 input channels, take last-layer encoder features',
                        'J = ½‖F(d) − F(d_obs)‖²; gradient by autodiff through the encoder → adjoint source',
                        'Stage 1: feature (or hybrid) loss on early arrivals · Stage 2: L2 on full data']),
         ('Claims', CORAL, ['Marmousi: SeisLM start gives a better final model than L2',
                            '2-D Overthrust from a 1-D start: L2 cycle-skips, SeisLM does not',
                            'Hybrid L2+SeisLM is not always better; 3-D Overthrust also tested'])]
for i, (h, c, items) in enumerate(cols3):
    x = 0.6 + i * 4.1
    card(s, x, 1.75, 3.9, 5.05)
    bar = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(x + 0.3), Inches(1.98), Inches(0.6), Inches(0.08))
    bar.fill.solid(); bar.fill.fore_color.rgb = rgb(c); bar.line.fill.background(); bar.shadow.inherit = False
    text(s, x + 0.25, 2.12, 3.4, 0.5, h, size=22, bold=True, color=NAVY, font=HEAD)
    bullets(s, x + 0.25, 2.75, 3.45, 4.0, items, size=15, gap=10)
notes(s, 'SeisLM: self-supervised transformer pretrained on unlabelled seismograms (Liu et al., 2024). '
         'The encoder is never trained during FWI; it is only differentiated.')

# 6 Objectives -----------------------------------------------------------------------
s = new()
title(s, 'What this project set out to do', 'Everything implemented from scratch; no code from the authors', kicker='Our work')
objs = [('Replicate', '2-D Marmousi and 2-D Overthrust with L2, SeisLM and hybrid stage-1 losses, then L2 refinement',
         'Done: 6 core runs', NAVY),
        ('Extend', '(a) neighbouring traces as the 3 input channels\n(b) depth continuation over encoder blocks\n(ab) both',
         'Done: 6 runs', AMBER),
        ('Ablate', 'Random-weight encoder · time-averaged features · trace in Z only · hybrid ramp length',
         'Done: 8 runs', TEAL)]
for i, (h, d, st, c) in enumerate(objs):
    x = 0.6 + i * 4.1
    card(s, x, 1.9, 3.9, 3.9)
    badge(s, x + 0.3, 2.15, str(i + 1), fill=c, fg=NAVY if c == AMBER else WHITE, d=0.7, size=22)
    text(s, x + 1.15, 2.23, 2.6, 0.55, h, size=24, bold=True, color=NAVY, font=HEAD)
    text(s, x + 0.3, 3.1, 3.35, 2.0, d.split('\n'), size=16, color=INK, spacing=8)
    text(s, x + 0.3, 5.15, 3.35, 0.45, st, size=15, bold=True, color=TEAL)
text(s, 0.6, 6.15, 12.1, 0.4, '20 full two-stage inversions in total, every one run to 100 + 100 iterations.', size=14, color=MUTED)

# 7 Method pipeline ---------------------------------------------------------------------
s = new()
title(s, 'The feature misfit, step by step', 'A perceptual loss for seismograms; the encoder stays frozen and is only differentiated',
      kicker='Method')
steps = [('d', 'Modelled traces d(m)\n(wave equation)'), ('𝒩', 'Per-trace\nstandardization'), ('ℛ', 'Copy into 3\nchannels (Z, N, E)'),
         ('F', 'SeisLM-base encoder\n(frozen, 11.4 M params)'), ('J', '½‖F(d) − F(d_obs)‖²\nlast-layer features')]
for i, (sym, lab) in enumerate(steps):
    x = 0.6 + i * 2.5
    card(s, x, 1.85, 2.1, 1.9)
    badge(s, x + 0.75, 2.0, sym, fill=NAVY if i != 3 else AMBER, fg=WHITE if i != 3 else NAVY, d=0.6, size=20)
    text(s, x + 0.08, 2.7, 1.95, 1.0, lab, size=13, align=PP_ALIGN.CENTER)
    if i < len(steps) - 1:
        arrow(s, x + 2.13, 2.65)
card(s, 0.6, 4.35, 12.1, 2.0, fill=PALE)
bullets(s, 0.85, 4.55, 11.6, 1.75, [
    [('Gradient: ', {'bold': True}), ('∂J/∂d by backpropagation through the encoder, ℛᵀ (sums the 3 channels) and 𝒩; '
                                      'injected as the adjoint source of the standard adjoint wave equation', {})],
    [('Observed features ', {'bold': True}), ('are computed once and cached; modelled features are recomputed every evaluation', {})],
    [('Hybrid loss: ', {'bold': True}), ('α·J_L2/J_L2(m₀) + (1−α)·J_SeisLM/J_SeisLM(m₀), α = min(1, i/100) ramps from features to L2', {})]],
        size=15)

# 8 Two-stage workflow -----------------------------------------------------------------
s = new()
title(s, 'Two-stage workflow: early arrivals first', 'Stage 1 fits only the first-arriving (refracted) energy, which carries the background model',
      kicker='Method')
picture(s, ROOT / 'outputs/mask_check/mask_check.png', 0.55, 1.8, w=7.6, name='Mask check')
text(s, 0.6, 5.95, 7.5, 0.6, 'Observed shot gathers (top Marmousi, bottom Overthrust; time in s vs receiver). '
                             'Red: end of the stage-1 window.', size=12, color=MUTED)
card(s, 8.5, 1.8, 4.25, 4.95)
box(s, 8.75, 2.05, 3.75, 0.95, 'Stage 1 · 100 iterations\nL2, SeisLM or hybrid on early arrivals', fill=AMBER, fg=NAVY, size=15)
arrow(s, 10.45, 3.08, w=0.35, h=0.35, shape=MSO_SHAPE.DOWN_ARROW)
box(s, 8.75, 3.52, 3.75, 0.95, 'Stage 2 · 100 iterations\nL2 on the full data', fill=NAVY, size=15)
bullets(s, 8.75, 4.7, 3.8, 2.0, ['Window: first break picked on d_obs + 3 periods, cosine taper',
                                 'Same stage 2 for every run, so only the stage-1 loss differs'], size=14)

# 9 Setup -------------------------------------------------------------------------------
s = new()
title(s, 'Experimental setup', 'Both 2-D benchmarks of the paper; parameters follow the paper unless noted', kicker='Implementation')
rows = [('', 'Marmousi', '2-D Overthrust'),
        ('Grid', '221 × 601 at 15 m', '207 × 501 at 25 m'),
        ('Sources / receivers', '30 / 300', '30 / 501'),
        ('Source wavelet', '7 Hz Ricker', '5 Hz Ricker'),
        ('Record length, dt', '4.1 s, 1 ms', '4.0 s, 1.5 ms'),
        ('Start model', 'Gaussian-smoothed (σ 450 m)', 'linear v(z), 2.0 → 6.0 km/s'),
        ('Start error (paper)', '0.141 (0.14)', '0.172 (≈0.17)'),
        ('Iterations', '100 stage 1 + 100 stage 2', '100 stage 1 + 100 stage 2')]
table(s, 0.6, 1.8, [2.4, 2.7, 2.7], rows, rh=0.52, size=14, bold_cells={(i, 0) for i in range(len(rows))})
card(s, 8.75, 1.8, 4.0, 4.16)
text(s, 8.95, 1.95, 3.6, 0.4, 'Software & compute', size=18, bold=True, color=NAVY, font=HEAD)
bullets(s, 8.95, 2.45, 3.65, 3.5, [
    'Deepwave: 8th-order finite differences on GPU, adjoint via autograd',
    'SeisLM-base weights from Hugging Face; bf16 autocast',
    'SciPy L-BFGS-B with velocity bounds; water layer fixed',
    'Slurm cluster, RTX 6000 Ada (48 GB) GPUs, 4–5 inversions per GPU'], size=14)
text(s, 0.6, 6.15, 12.1, 0.6, 'Error metric throughout: RMS relative velocity error below the water layer, '
                              '√mean(((m − m_true)/m_true)²); lower is better.', size=14, color=INK)
notes(s, 'Marmousi: original model resampled. Overthrust: slice of the SEG/EAGE 3-D model chosen to match the paper Fig. 9. '
         'The paper used Devito; we use Deepwave for speed. Same physics (constant-density acoustic).')

# 10 Verification -----------------------------------------------------------------------
s = new()
title(s, 'Verified before trusting any result', 'Each check targets a failure that would silently invalidate the comparison',
      kicker='Implementation')
stat(s, 0.7, 1.75, 3.8, '1.0001', 'L2 adjoint gradient ÷ finite difference\n(Marmousi; Overthrust 1.0004)')
stat(s, 4.75, 1.75, 3.8, '0.999', 'SeisLM-loss gradient ÷ finite difference,\nfloat64 end to end')
stat(s, 8.8, 1.75, 3.8, '0.141 / 0.172', 'starting errors, matching the paper’s\n0.14 / ≈0.17', big_size=36)
card(s, 0.6, 3.85, 12.1, 2.3)
text(s, 0.85, 3.98, 11.5, 0.45, 'Three problems found by these checks and fixed (affected runs restarted)', size=18, bold=True,
     color=NAVY, font=HEAD)
bullets(s, 0.85, 4.5, 11.6, 2.25, [
    [('Mask: ', {'bold': True}), ('a water direct-wave cut kept far-offset reflections → first-arrival window picked on d_obs (+3 periods)', {})],
    [('Time step: ', {'bold': True}), ('dt = 2 ms made the solver sub-step and resample, wrapping late energy to t = 0 → dt = 1.5 ms', {})],
    [('Standardization ε: ', {'bold': True}), ('traces with no arrival (std ≈ 1e-36) amplified noise and made J rough → ε = 1e-3·max|d_obs|', {})]],
        size=15)

# 11 Layerwise diagnostic -------------------------------------------------------------
s = new()
title(s, 'Deeper pretrained layers tolerate larger time shifts',
      'Distance between a shot gather and its time-shifted copy at every encoder depth (paper Fig. 4, plus our neighbour-trace input)',
      kicker='Diagnostics')
picture(s, fig4_grid(), 0.5, 1.7, h=5.3, name='Layerwise shift')
card(s, 8.55, 1.85, 4.2, 4.95)
bullets(s, 8.75, 2.05, 3.85, 4.6, [
    [('Data L2 ', {'bold': True}), ('turns over at ±0.5 period: beyond that the gradient points the wrong way', {})],
    [('Pretrained blocks ', {'bold': True}), ('keep rising for larger shifts, most smoothly at blocks 4–6', {})],
    [('Random weights ', {'bold': True}), ('plateau after ~0.5 period at every depth', {})],
    [('Motivates our extension (b): ', {'bold': True}), ('start with the deepest block, add shallower ones later', {})]], size=15)

# 12 Gradients ----------------------------------------------------------------------
s = new()
title(s, 'The first update already differs', '2-D Overthrust, first-iteration gradient from the same linear start model',
      kicker='Diagnostics')
picture(s, FIG / 'ot_first_gradients.png', 0.55, 1.75, h=4.85, name='First gradients')
text(s, 0.6, 6.62, 7.8, 0.3, 'Axes: distance and depth in km; each gradient normalized by its maximum.', size=11, color=MUTED)
card(s, 8.55, 1.85, 4.2, 4.95)
bullets(s, 8.75, 2.05, 3.85, 4.6, [
    [('L2: ', {'bold': True}), ('update confined to the top ~1.5 km, where the early arrivals already nearly match', {})],
    [('SeisLM: ', {'bold': True}), ('adds a smooth, laterally coherent update at 2–3 km depth', {})],
    'That deep, low-wavenumber update is the background-model correction a 1-D start lacks'], size=15)

# 13 Marmousi curves -----------------------------------------------------------------
s = new()
title(s, 'Marmousi: feature losses give a better start', 'In stage 1 L2 moves away from the true model; SeisLM and hybrid move towards it',
      kicker='Replication results')
picture(s, error_curves('marm', ['l2', 'seislm', 'hybrid'], ['L2', 'SeisLM', 'Hybrid'], [AMBER, TEAL, PLUM], 'marm_err.png'),
        0.5, 1.75, w=6.3)
bar_chart(s, 7.0, 1.75, 5.8, 4.4, ['L2', 'SeisLM', 'Hybrid'],
          [('After stage 1', [g('marm_l2', 's1'), g('marm_seislm', 's1'), g('marm_hybrid', 's1')]),
           ('After stage 2', [g('marm_l2'), g('marm_seislm'), g('marm_hybrid')])],
          ['9FB3C8', NAVY], 'RMS relative velocity error (lower is better)')
text(s, 7.0, 6.25, 5.8, 0.7, 'Paper: L2 rises 0.14 → ~0.155 in stage 1; SeisLM / hybrid reach ~0.12, then ~0.08 after stage 2.',
     size=12, color=MUTED)

# 14 Marmousi models ----------------------------------------------------------------
s = new()
title(s, 'Marmousi: inverted models', 'Same stage-2 recipe for every workflow; only the stage-1 loss differs', kicker='Replication results')
picture(s, model_row('marm', ['l2', 'seislm', 'hybrid', 'vb'], ['L2 → L2', 'SeisLM → L2', 'Hybrid → L2', 'V-b (ours) → L2'],
                     'marm_models.png'), 1.3, 1.65, h=5.35, center=True)

# 15 Overthrust curves --------------------------------------------------------------
s = new()
title(s, '2-D Overthrust: L2 cycle-skips, SeisLM does not',
      'Linear v(z) start with no lateral information: the hardest 2-D case in the paper', kicker='Replication results')
picture(s, error_curves('ot', ['l2', 'seislm', 'hybrid'], ['L2', 'SeisLM', 'Hybrid'], [AMBER, TEAL, PLUM], 'ot_err.png'),
        0.5, 1.75, w=6.3)
bar_chart(s, 7.0, 1.75, 5.8, 4.4, ['L2', 'SeisLM', 'Hybrid'],
          [('After stage 1', [g('ot_l2', 's1'), g('ot_seislm', 's1'), g('ot_hybrid', 's1')]),
           ('After stage 2', [g('ot_l2'), g('ot_seislm'), g('ot_hybrid')])],
          ['9FB3C8', NAVY], 'RMS relative velocity error (lower is better)')
text(s, 7.0, 6.25, 5.8, 0.7, 'Paper: L2 ends ~0.21, hybrid ~0.135, SeisLM ~0.097 after stage 2.', size=12, color=MUTED)

# 16 Overthrust models --------------------------------------------------------------
s = new()
title(s, '2-D Overthrust: inverted models', 'Thrust sheets and the high-velocity basement appear only when stage 1 is not L2',
      kicker='Replication results')
picture(s, model_row('ot', ['l2', 'seislm', 'hybrid', 'vb'], ['L2 → L2', 'SeisLM → L2', 'Hybrid → L2', 'V-b (ours) → L2'],
                     'ot_models.png'), 1.3, 1.65, h=5.35, center=True)

# 17 Ours vs paper -----------------------------------------------------------------
s = new()
title(s, 'Replication against the paper', 'Paper values read from its figures (≈); ours from the run logs', kicker='Replication results')
YES, PART, NO = 'D8F0EC', 'FBEFD9', 'F7DDE1'
rows = [('Quantity', 'Paper', 'Ours', 'Verdict'),
        ('Marmousi: L2 error rises in stage 1', '0.14 → ≈0.155', f'0.141 → {g("marm_l2", "s1"):.3f}', 'Reproduced'),
        ('Marmousi: SeisLM → L2 final', '≈0.08', f'{g("marm_seislm"):.3f}', 'Same trend, higher'),
        ('Marmousi: hybrid → L2 final', '≈0.08', f'{g("marm_hybrid"):.3f}', 'Same trend, higher'),
        ('Overthrust: L2 → L2 final (cycle skip)', '≈0.21', f'{g("ot_l2"):.3f}', 'Reproduced'),
        ('Overthrust: SeisLM → L2 final', '≈0.097', f'{g("ot_seislm"):.3f}', 'Reproduced, better'),
        ('Overthrust: hybrid clearly worse than SeisLM', '≈0.135', f'{g("ot_hybrid"):.3f}', 'Not reproduced')]
fills = {(1, 3): YES, (2, 3): PART, (3, 3): PART, (4, 3): YES, (5, 3): YES, (6, 3): NO}
table(s, 0.6, 1.8, [5.0, 2.2, 2.2, 2.7], rows, rh=0.55, size=15, fills=fills)
card(s, 0.6, 5.85, 12.1, 1.0, fill=PALE)
text(s, 0.85, 5.95, 11.6, 0.85, [[('Main claim holds: ', {'bold': True}),
                                  ('a frozen foundation-model misfit avoids the cycle skipping that L2 suffers from a 1-D start. '
                                   'Our hybrid only lags SeisLM slightly; ramping L2 in faster (50 its) does hurt (0.092), '
                                   'as the paper explains.', {})]], size=14)

# 18 Extensions idea ------------------------------------------------------------------
s = new()
title(s, 'Our two extensions, at no extra modelling cost', 'Both change only the data-comparison term; the wave-equation work is identical',
      kicker='Our extensions')
card(s, 0.6, 1.8, 5.9, 5.0)
for i, (lab, col) in enumerate([('r−1 → N', SLATE), ('r → Z', AMBER), ('r+1 → E', SLATE)]):
    box(s, 1.0 + i * 1.75, 5.65, 1.5, 0.6, lab, fill=col, fg=WHITE if col == SLATE else NAVY, size=14)
text(s, 0.85, 6.3, 5.5, 0.4, 'input to the encoder for receiver r', size=12, color=MUTED)
card(s, 6.85, 1.8, 5.9, 5.0)
for i, lab in enumerate(['{6}', '{6, 4}', '{6, 4, 2}']):
    box(s, 7.2 + i * 1.85, 5.65, 1.5, 0.6, lab, fill=[NAVY, SLATE, '7F95AE'][i], size=14)
    if i < 2:
        arrow(s, 7.2 + i * 1.85 + 1.53, 5.8, w=0.28)
text(s, 7.1, 6.3, 5.5, 0.4, 'encoder blocks used in iterations 1–34 · 35–67 · 68–100', size=12, color=MUTED)
badge(s, 0.85, 2.0, 'a')
text(s, 1.55, 2.02, 4.8, 0.5, 'Neighbouring traces as channels', size=20, bold=True, color=NAVY, font=HEAD)
bullets(s, 0.85, 2.8, 5.45, 2.8, [
    'The paper copies one trace into all three input channels (Z, N, E)',
    [('Ours: ', {'bold': True}), ('Z = trace r, N = r−1, E = r+1, each standardized', {})],
    'Gives the encoder lateral context (local moveout) that one trace cannot carry'], size=15)
badge(s, 7.1, 2.0, 'b')
text(s, 7.8, 2.02, 4.8, 0.5, 'Feature-depth continuation', size=20, bold=True, color=NAVY, font=HEAD)
bullets(s, 7.1, 2.8, 5.45, 2.8, [
    'Deep blocks: widest basin; shallow blocks: finer timing detail (slide 11)',
    [('Ours: ', {'bold': True}), ('stage 1 in three phases, adding shallower blocks, like frequency continuation', {})],
    [('V-ab: ', {'bold': True}), ('both ideas together', {})]], size=15)

# 19 Extension results -------------------------------------------------------------
s = new()
title(s, 'Neither extension beat the paper’s SeisLM loss', 'RMS relative velocity error after stage 1 and after stage-2 L2 refinement',
      kicker='Our extensions')
cats = ['SeisLM (paper)', 'V-a neighbour', 'V-b depth', 'V-ab both']
nk = ['seislm', 'va', 'vb', 'vab']
bar_chart(s, 0.6, 1.7, 6.0, 4.0, cats, [('After stage 1', [g(f'marm_{k}', 's1') for k in nk]),
                                        ('After stage 2', [g(f'marm_{k}') for k in nk])], ['9FB3C8', TEAL], 'Marmousi')
bar_chart(s, 6.75, 1.7, 6.0, 4.0, cats, [('After stage 1', [g(f'ot_{k}', 's1') for k in nk]),
                                         ('After stage 2', [g(f'ot_{k}') for k in nk])], ['9FB3C8', NAVY], '2-D Overthrust')
card(s, 0.6, 5.85, 12.15, 1.1)
d = lambda c, k: g(f'{c}_{k}') - g(f'{c}_seislm')
text(s, 0.8, 5.92, 11.8, 1.0, [
    [('Change in final error vs SeisLM: ', {'bold': True}),
     (f'Marmousi V-a {d("marm", "va"):+.3f}, V-b {d("marm", "vb"):+.3f}, V-ab {d("marm", "vab"):+.3f}   ·   '
      f'Overthrust V-a {d("ot", "va"):+.3f}, V-b {d("ot", "vb"):+.3f}, V-ab {d("ot", "vab"):+.3f}', {})],
    [('Likely reasons (untested): ', {'bold': True, 'color': MUTED}),
     ('neighbour traces may be read as 3-component polarization cues from pretraining; adding shallow blocks brings back their '
      'narrower basins before the background model is close enough.', {'color': MUTED})]], size=13)

# 20 Ablations -------------------------------------------------------------------------
s = new()
title(s, 'Ablations: what the feature loss depends on', 'One change at a time from the paper’s SeisLM workflow; none of these were run in the paper',
      kicker='Ablations')
abl_keys = [('seislm', 'Paper setup'), ('randinit', 'Random weights'), ('timeavg', 'Time-averaged'), ('zeros', 'Trace in Z only')]
bar_chart(s, 0.6, 1.75, 7.4, 4.9, [lab for _, lab in abl_keys],
          [('Marmousi', [g(f'marm_{k}') for k, _ in abl_keys]), ('2-D Overthrust', [g(f'ot_{k}') for k, _ in abl_keys])],
          [TEAL, NAVY], 'Error after stage 2 (lower is better)')
card(s, 8.35, 1.8, 4.4, 4.95)
dd = lambda k: f'Marm. {d("marm", k):+.3f}, OT {d("ot", k):+.3f}'
bullets(s, 8.55, 1.98, 4.05, 4.7, [
    [('Pretraining is essential. ', {'bold': True}), (f'Random weights: {dd("randinit")}; on Overthrust no better than L2', {})],
    [('Keep the full sequence. ', {'bold': True}), (f'Averaging features over time: {dd("timeavg")}', {})],
    [('Replicating the trace helps. ', {'bold': True}), (f'Z only, N = E = 0: {dd("zeros")}', {})],
    [('Ramp L2 in slowly. ', {'bold': True}),
     (f'Hybrid fully L2 by iteration 50 / 100 / 200: {g("ot_hyb_r50"):.3f} / {g("ot_hybrid"):.3f} / {g("ot_hyb_r200"):.3f} (OT)', {})]],
        size=14, gap=10)

# 21 All runs table ------------------------------------------------------------------
s = new()
title(s, 'All 2-D runs at a glance', 'RMS relative velocity error (start: 0.141 Marmousi, 0.172 Overthrust); bold = best final',
      kicker='Summary')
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
    best = min(float(r[2]) for r in data[1:])
    bold = {(i, 2) for i, r in enumerate(data) if i and float(r[2]) == best}
    table(s, 0.6 + ti * 6.2, 1.75, [2.7, 1.6, 1.6], data, rh=0.38, size=13, bold_cells=bold)
text(s, 0.6, 6.5, 12.1, 0.45, 'Every run completed 100 stage-1 + 100 stage-2 L-BFGS iterations; hybrid-ramp ablations on Overthrust only.',
     size=12, color=MUTED)

# 22 Conclusions -------------------------------------------------------------------
s = new(dark=True)
title(s, 'Conclusions', dark=True, kicker='Summary')
conc = [(f'{g("ot_seislm"):.3f}', 'Replicated the main claim',
         f'2-D Overthrust: L2 → L2 ends worse than its start ({g("ot_l2"):.3f} vs 0.172); SeisLM → L2 reaches '
         f'{g("ot_seislm"):.3f} (paper ≈0.097)'),
        (f'{g("marm_seislm"):.3f}', 'Marmousi follows the paper',
         f'SeisLM → L2 {g("marm_seislm"):.3f} vs L2 → L2 {g("marm_l2"):.3f}; paper ≈0.08'),
        (f'{g("ot_randinit"):.3f}', 'Pretraining is what matters',
         'A random-weight encoder fails on Overthrust, no better than L2'),
        (f'{d("ot", "vb"):+.3f}', 'Our extensions gave no gain',
         f'Best one (V-b, depth continuation) ties on Marmousi and is {d("ot", "vb"):+.3f} on Overthrust; '
         'neighbour-trace input hurts more'),
        (f'{g("ot_timeavg"):.3f}', 'Full feature sequence > time average',
         f'Time-averaged features {g("ot_timeavg"):.3f} vs {g("ot_seislm"):.3f} on Overthrust (relevant for 3-D)')]
for i, (big, h, d_) in enumerate(conc):
    y = 1.45 + i * 1.08
    text(s, 0.6, y, 1.6, 0.6, big, size=26, bold=True, color=AMBER, font=HEAD)
    text(s, 2.3, y - 0.02, 10.3, 0.4, h, size=18, bold=True, color=WHITE)
    text(s, 2.3, y + 0.38, 10.3, 0.5, d_, size=14, color='C9D6E2')

# 23 Next steps --------------------------------------------------------------------
s = new()
title(s, 'Next steps', kicker='Summary')
nxt = [('3-D Overthrust', 'Paper Sec. 3.3.2: 200 × 140 × 100 grid, 70 shots, 28 000 receivers. L2, SeisLM, full-sequence and depth-'
                          'continuation runs are in progress on the cluster', AMBER),
       ('Adaptive loss switch', 'Move from feature loss to L2 when their gradients agree, instead of a fixed iteration count', NAVY),
       ('Robustness', 'Noisy data, wrong source wavelet, resampling to SeisLM’s 100 Hz training rate', NAVY),
       ('Better lateral context', 'Repeat extension (a) with an encoder that is pretrained on shot gathers, not single stations', NAVY)]
for i, (h, d_, c) in enumerate(nxt):
    col, row = i % 2, i // 2
    x, y = 0.6 + col * 6.15, 1.5 + row * 2.6
    card(s, x, y, 5.95, 2.35)
    bar = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(x + 0.3), Inches(y + 0.25), Inches(0.6), Inches(0.08))
    bar.fill.solid(); bar.fill.fore_color.rgb = rgb(c); bar.line.fill.background(); bar.shadow.inherit = False
    text(s, x + 0.25, y + 0.42, 5.4, 0.5, h, size=20, bold=True, color=NAVY, font=HEAD)
    text(s, x + 0.25, y + 0.98, 5.45, 1.3, d_, size=15, color=INK)

# 24 References ----------------------------------------------------------------------
s = new()
title(s, 'References', kicker='Summary')
refs = ['A. Alfarhan, M. Ravasi, F. Chen, G. Turkiyyah, D. Keyes. Foundation Model-Assisted Full Waveform Inversion. arXiv 2608.05763, 2026.',
        'T. Liu, J. Münchmeyer, L. Laurenti, C. Marone, M. V. de Hoop, I. Dokmanić. SeisLM: a foundation model for seismic waveforms. '
        'arXiv 2410.15765, 2024.',
        'A. Tarantola. Inversion of seismic reflection data in the acoustic approximation. Geophysics 49(8), 1984.',
        'J. Virieux, S. Operto. An overview of full-waveform inversion in exploration geophysics. Geophysics 74(6), 2009.',
        'R. Versteeg. The Marmousi experience: velocity model determination on a synthetic complex data set. The Leading Edge 13(9), 1994.',
        'F. Aminzadeh, J. Brac, T. Kunz. 3-D Salt and Overthrust Models. SEG/EAGE 3-D Modeling Series No. 1, 1997.',
        'A. Richardson. Deepwave: wave propagation modules for PyTorch. Zenodo / GitHub (ar4/deepwave).']
bullets(s, 0.6, 1.5, 12.1, 5.4, refs, size=15, gap=12)

# 25 Thank you ---------------------------------------------------------------------
s = new(dark=True, layout=L_BLANK, number=False)
text(s, 0.8, 2.5, 11.5, 1.2, 'Thank you', size=54, color=WHITE, font=HEAD, bold=True)
text(s, 0.8, 3.7, 11.5, 0.8, 'Questions and feedback welcome', size=22, color='C9D6E2')
ln = s.shapes.add_connector(1, Inches(0.85), Inches(4.65), Inches(4.0), Inches(4.65))
ln.line.color.rgb = rgb(AMBER); ln.line.width = Pt(2)
text(s, 0.8, 4.9, 11.5, 0.8, 'Code: fmfwi/ (PyTorch)  ·  all run logs, models and figures in the project folder', size=15, color='8FA3B8')

out = ROOT / 'outputs/FM_FWI_BTP_2D.pptx'
prs.save(out)
print('saved', out, 'slides:', len(prs.slides))
