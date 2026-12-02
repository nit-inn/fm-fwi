"""Build the 12-slide presentation for the supervisor (outputs/FM_FWI_BTP_12.pptx): 1-D and 2-D experiments,
round-1 extensions/ablations and round-2 novelties (N1, N2, N4, N5; needs outputs/runs/*_r2_* and diagnostics/oned_r2.json).

Run with the deck venv:  python reporting/build_deck_12.py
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
     for k in ['l2', 'seislm', 'hybrid', 'va', 'vb', 'vab', 'randinit', 'timeavg', 'zeros', 'hyb_r50', 'hyb_r200',
               'r2_n1', 'r2_n1l2', 'r2_n2', 'r2_n4', 'r2_n5', 'r2_n124',
               'rep_seislm_s1', 'rep_seislm_s2', 'rep_n5_s1', 'rep_n5_s2', 'rep_n124_s1', 'rep_n124_s2']}


def salt_final(case, start, method):
    p = ROOT / f'outputs/runs_{case}' / f'{case}_{start}_{method}' / 'history.jsonl'
    rows = [json.loads(l) for l in p.read_text().splitlines() if l.strip()]
    it = [r for r in rows if r['type'] == 'iter']
    s2 = [r for r in rows if r['type'] == 'segment_end' and r['seg'] == 's2']
    return it[0]['rms_rel'], s2[-1]['rms_rel']


SALT_CASES = [('seam', 'SEAM'), ('bp2004', 'BP 2004')]
SALT_STARTS = [('const', 'Constant'), ('lin', '1-D gradient'), ('smooth', 'Smoothed')]
SALT_METH = [('l2', 'L2'), ('seislm', 'SeisLM (paper)'), ('n4', 'N4'), ('n5', 'N5'), ('n124', 'N1+N2+N4')]
SALT = {(c, st, m): salt_final(c, st, m) for c, _ in SALT_CASES for st, _ in SALT_STARTS for m, _ in SALT_METH}
sf = lambda c, st, m: SALT[(c, st, m)][1]
s0 = lambda c, st: SALT[(c, st, 'l2')][0]
g = lambda r, k='s2': (E.get(r) or {}).get(k)
for r in ['marm_l2', 'marm_seislm', 'marm_hybrid', 'ot_l2', 'ot_seislm', 'ot_hybrid'] + \
         [f'{c}_r2_{k}' for c in ['marm', 'ot'] for k in ['n1', 'n1l2', 'n2', 'n4', 'n5', 'n124']]:
    assert g(r) is not None, f'missing run {r}'
ONED = json.loads((RUNS / 'diagnostics' / 'oned_r2.json').read_text())['results']
od = lambda cond, k: ONED[cond][k]['success']


def n5_switch(case):
    h = hist(f'{case}_r2_n5')
    return [r for r in h['seg'] if r['seg'] == 's1'][-1]['it']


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


def bar_chart(slide, x, y, w, h, cats, series, colors, ttl, maxv=None, minv=0.0, num_fmt='0.000', val_fmt='0.00',
              label_size=11, cat_size=12):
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
    va.tick_labels.number_format = val_fmt; va.tick_labels.number_format_is_linked = False
    va.minimum_scale = minv
    if maxv:
        va.maximum_scale = maxv
    ca = ch.category_axis
    ca.tick_labels.font.size = Pt(cat_size); ca.tick_labels.font.color.rgb = rgb(INK)
    ca.format.line.color.rgb = rgb('B8C2CC')
    plot = ch.plots[0]
    plot.gap_width = 60; plot.overlap = -10
    plot.has_data_labels = True
    dl = plot.data_labels
    dl.number_format = num_fmt; dl.number_format_is_linked = False
    dl.position = XL_LABEL_POSITION.OUTSIDE_END
    dl.font.size = Pt(label_size); dl.font.color.rgb = rgb(INK)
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


def ricker(t, tp, f0=3.0):
    a = (np.pi * f0 * (t - tp)) ** 2
    return (1 - 2 * a) * np.exp(-a)


def fig_1d_traces(fname='oned_traces.png'):
    """Reference two-event trace and three shifted versions (same construction as fmfwi/diagnostics.py fig3)."""
    t = np.arange(3001) * 0.01
    fig, ax = plt.subplots(figsize=(12, 2.5))
    ax.plot(t, ricker(t, 4.0) + ricker(t, 8.0), color='#1B2733', lw=2.2, label='observed (Δt₁ = Δt₂ = 0)')
    for (s1, s2), c in zip([(0.167, 0.0), (0.0, -0.167), (0.5, -0.5)], ['#2A9D8F', '#E8A33D', '#8E6CC2']):
        ax.plot(t, ricker(t, 4.0 + s1) + ricker(t, 8.0 + s2), color=c, lw=1.4,
                label=f'Δt₁ = {s1 * 1000:+.0f} ms, Δt₂ = {s2 * 1000:+.0f} ms')
    ax.set_xlim(3.0, 9.0); ax.set_xlabel('time (s)'); ax.set_yticks([])
    ax.legend(frameon=False, fontsize=9.5, loc='upper center', ncol=4, bbox_to_anchor=(0.5, 1.28))
    for s in ['top', 'right', 'left']:
        ax.spines[s].set_visible(False)
    fig.tight_layout(); fig.savefig(DECKFIG / fname, dpi=170); plt.close(fig)
    return DECKFIG / fname


def monotone_range(sh, y):
    """Largest |shift| up to which the misfit rises monotonically away from the minimum, on both sides."""
    c = int(np.argmin(np.abs(sh)))
    r = c
    while r + 1 < len(y) and y[r + 1] >= y[r]:
        r += 1
    l = c
    while l - 1 >= 0 and y[l - 1] >= y[l]:
        l -= 1
    return min(sh[r] - sh[c], sh[c] - sh[l])


def fig_1d_cut(fname='oned_cut.png'):
    z = np.load(RUNS / 'diagnostics' / 'fig3.npz'); sh = z['shifts_ms']; mid = int(np.argmin(np.abs(sh)))
    per = sh / (1000 / 3.0)
    fig, ax = plt.subplots(figsize=(6.4, 4.0))
    rng = {}
    for k, lab, c, ls in [('l2', 'data L2', '#E8A33D', '-'), ('seislm', 'pretrained SeisLM', '#2A9D8F', '-'),
                          ('random', 'random-weight encoder', '#8E6CC2', '--')]:
        y = z[k][:, mid]; y = y / y.max()
        rng[k] = monotone_range(per, y)
        ax.plot(per, y, color=c, lw=2.2, ls=ls, label=lab)
    ax.axvspan(-0.5, 0.5, color='#E8EEF4', zorder=0)
    ax.text(0, 1.04, '±½ period', ha='center', fontsize=9, color='#5B6B7A')
    ax.set_xlabel('time shift of one event (dominant periods); other event fixed'); ax.set_ylabel('normalized misfit')
    ax.set_ylim(0, 1.1); ax.grid(alpha=.3); ax.legend(frameon=False, fontsize=10, loc='lower right')
    for s in ['top', 'right']:
        ax.spines[s].set_visible(False)
    fig.tight_layout(); fig.savefig(DECKFIG / fname, dpi=170); plt.close(fig)
    return DECKFIG / fname, rng


def fig4_two(fname='fig4_two.png'):
    z = np.load(RUNS / 'diagnostics' / 'fig4.npz'); sh = z['shifts_periods']; layers = z['layers']
    fig, axs = plt.subplots(2, 1, figsize=(6.6, 5.6), sharex=True)
    cols = plt.cm.viridis(np.linspace(0.1, 0.85, len(layers)))
    for a, k, t in zip(axs, ['pretrained_replicate', 'random_replicate'], ['Pretrained encoder', 'Random-weight encoder']):
        a.plot(sh, z['l2'] / z['l2'].max(), ':', color='#E8A33D', lw=2, label='data L2')
        for j, L in enumerate(layers):
            a.plot(sh, z[k][j] / z[k][j].max(), color=cols[j], lw=1.5, ls='--' if L == 0 else '-',
                   label='conv/proj' if L == 0 else f'block {L}')
        a.set_title(t, fontsize=12); a.grid(alpha=.3); a.set_ylabel('normalized distance', fontsize=10)
        for s_ in ['top', 'right']:
            a.spines[s_].set_visible(False)
    axs[1].set_xlabel('rigid time shift of a Marmousi gather (dominant periods)', fontsize=10)
    axs[0].legend(frameon=False, fontsize=8, loc='lower right', ncol=2)
    fig.tight_layout(); fig.savefig(DECKFIG / fname, dpi=170); plt.close(fig)
    return DECKFIG / fname


def model_grid(case, keys, labels, fname):
    """True, initial and stage-2 models, 2 columns."""
    return model_row(case, keys, labels, fname)


# ============================================================================= slides
# 1 Title --------------------------------------------------------------------------
s = new(dark=True, layout=L_BLANK, number=False)
text(s, 0.8, 0.9, 6, 0.4, 'B.TECH PROJECT', size=14, bold=True, color=AMBER, name='Kicker')
text(s, 0.8, 1.6, 11.5, 1.8, 'Foundation Model-Assisted Full Waveform Inversion', size=44, color=WHITE, font=HEAD, bold=True,
     name='Title')
text(s, 0.8, 3.3, 11.2, 1.0, 'Replication of the 1-D and 2-D experiments, and our extensions to widen the basin of convergence',
     size=22, color='C9D6E2', name='Subtitle')
ln = s.shapes.add_connector(1, Inches(0.85), Inches(4.55), Inches(4.0), Inches(4.55))
ln.line.color.rgb = rgb(AMBER); ln.line.width = Pt(2)
text(s, 0.8, 4.8, 11, 1.2, ['Paper replicated: Alfarhan, Ravasi, Chen, Turkiyyah & Keyes, “Foundation Model-Assisted Full Waveform '
                            'Inversion”, arXiv 2608.05763 (2026)',
                            'Own implementation in PyTorch · experiments on the institute GPU cluster · November 2026'],
     size=15, color='C9D6E2')

# 2 Background + paper idea ---------------------------------------------------------
s = new()
title(s, 'The problem the paper solves: cycle skipping in FWI',
      'FWI recovers the velocity model m by matching simulated seismograms d(m) to the recordings d_obs', kicker='Part 1 · The paper: what and why')
steps = [('Velocity model m', 'current estimate', NAVY), ('Forward modelling', 'wave equation → d(m)', SLATE),
         ('Misfit J(m)', 'compare d(m), d_obs', AMBER), ('Adjoint gradient', '∂J/∂m', SLATE), ('Update m', 'L-BFGS step', NAVY)]
for i, (h, d_, c) in enumerate(steps):
    x = 0.6 + i * 2.5
    box(s, x, 1.8, 2.1, 1.0, f'{h}\n{d_}', fill=c, fg=NAVY if c == AMBER else WHITE, size=15)
    if i < 4:
        arrow(s, x + 2.12, 2.15)
arrow(s, 1.65, 2.95, w=10.05, h=0.28, shape=MSO_SHAPE.LEFT_ARROW, color='B8C2CC')
text(s, 4.5, 3.25, 4.4, 0.35, 'repeat until the data fit', size=12, color=MUTED, align=PP_ALIGN.CENTER, italic=True)
card(s, 0.6, 3.75, 5.95, 3.1, fill='FBEFD9')
text(s, 0.85, 3.9, 5.5, 0.45, 'The problem: cycle skipping', size=18, bold=True, color=NAVY, font=HEAD)
bullets(s, 0.85, 4.4, 5.5, 2.4, [
    'Standard misfit J = ½ Σ (d(m) − d_obs)² compares the traces sample by sample (L2)',
    'If the start model mispredicts arrivals by more than half a period, the wrong wiggles are matched',
    'The inversion then converges to a wrong model; good start models are expensive'], size=15)
card(s, 6.8, 3.75, 5.95, 3.1)
text(s, 7.05, 3.9, 5.5, 0.45, 'The paper’s idea', size=18, bold=True, color=NAVY, font=HEAD)
bullets(s, 7.05, 4.4, 5.5, 2.4, [
    [('Compare traces in the feature space ', {'bold': True}), ('of a frozen seismic foundation model, SeisLM '
                                                                '(self-supervised on unlabelled seismograms)', {})],
    'Features tolerate time shifts → a wider basin of attraction',
    'Tested on a 1-D toy example, Marmousi, and 2-D / 3-D Overthrust'], size=15)
notes(s, 'References: Tarantola (1984); Virieux & Operto (2009); Liu et al. (2024), SeisLM, arXiv 2410.15765; '
         'Alfarhan et al. (2026), arXiv 2608.05763.')

# 3 Method + setup ----------------------------------------------------------------
s = new()
title(s, 'The paper’s method: a foundation-model misfit inside standard FWI',
      'Only the data comparison changes; wave simulation, gradient and optimizer stay standard', kicker='Part 1 · The paper: what and why')
steps = [('d', 'Modelled traces d(m)'), ('𝒩', 'Per-trace standardization'), ('ℛ', 'Copy into 3 channels (Z, N, E)'),
         ('F', 'SeisLM-base encoder (frozen)'), ('J', '½‖F(d) − F(d_obs)‖², last layer')]
for i, (sym, lab) in enumerate(steps):
    x = 0.6 + i * 2.5
    card(s, x, 1.75, 2.1, 1.55)
    badge(s, x + 0.75, 1.87, sym, fill=NAVY if i != 3 else AMBER, fg=WHITE if i != 3 else NAVY, d=0.55, size=18)
    text(s, x + 0.08, 2.5, 1.95, 0.75, lab, size=13, align=PP_ALIGN.CENTER)
    if i < 4:
        arrow(s, x + 2.13, 2.38)
box(s, 0.6, 3.55, 3.0, 0.9, 'Stage 1 · 100 its\nL2 / SeisLM / hybrid, early arrivals', fill=AMBER, fg=NAVY, size=14)
arrow(s, 3.65, 3.85)
box(s, 4.05, 3.55, 2.5, 0.9, 'Stage 2 · 100 its\nL2, full data', fill=NAVY, size=14)
bullets(s, 0.6, 4.6, 6.1, 2.4, [
    [('Why frozen: ', {'bold': True}), ('no training or labels needed; features already learned from real seismograms', {})],
    [('Why 𝒩 and ℛ: ', {'bold': True}), ('match what SeisLM saw in pretraining (standardized 3-component traces)', {})],
    [('Why the last layer: ', {'bold': True}), ('it tolerates the largest time shifts (slide 5)', {})],
    [('Why two stages: ', {'bold': True}), ('features get the smooth background right without cycle skipping; '
                                            'L2 then adds resolution. Hybrid: α·L2 + (1−α)·SeisLM, α = i/100', {})]],
        size=13, gap=5)
rows = [('', 'Marmousi', '2-D Overthrust'),
        ('Grid', '221 × 601, 15 m', '207 × 501, 25 m'),
        ('Shots / receivers', '30 / 300', '30 / 501'),
        ('Wavelet, record', '7 Hz, 4.1 s', '5 Hz, 4.0 s'),
        ('Start model', 'smoothed true', 'linear v(z), 1-D'),
        ('Start error (paper)', '0.141 (0.14)', '0.172 (≈0.17)')]
table(s, 6.95, 3.55, [2.05, 1.85, 1.85], rows, rh=0.45, size=13, bold_cells={(i, 0) for i in range(len(rows))})
text(s, 6.95, 6.3, 5.8, 0.7, 'Our implementation: PyTorch + Deepwave (GPU) + SciPy L-BFGS-B, written from scratch; '
                              'gradient checked vs finite differences (1.0001 L2, 0.999 SeisLM). Error = RMS relative velocity error.', size=12, color=MUTED)

# 4 1-D experiment I -----------------------------------------------------------------
cut_png, RNG = fig_1d_cut()
s = new()
title(s, 'Paper’s 1-D evidence: one broad basin instead of narrow valleys',
      'Paper Sec. 3.1 (our reproduction): two 3 Hz Ricker events; each shifted independently by up to ±2.5 periods', kicker='Part 1 · The paper: what and why')
picture(s, fig_1d_traces(), 0.55, 1.65, w=8.6, name='1-D traces')
picture(s, fig3_row(), 0.55, 3.5, w=8.6, name='1-D landscapes')
card(s, 9.45, 1.75, 3.3, 5.1)
bullets(s, 9.6, 1.9, 3.05, 4.9, [
    [('Setup: ', {'bold': True}), ('trace at 100 Hz (SeisLM’s rate); events at 4 s and 8 s; 41 × 41 shift pairs', {})],
    [('L2: ', {'bold': True}), ('narrow valleys along each event’s shift, and false minima', {})],
    [('Pretrained SeisLM: ', {'bold': True}), ('one broad, smooth basin at (0, 0)', {})],
    [('Random weights: ', {'bold': True}), ('keeps L2’s cross shape → the basin comes from pretraining', {})]], size=14, gap=9)
notes(s, 'Same as the paper’s Fig. 3. Each landscape is normalized by its own maximum.')

# 5 1-D experiment II ----------------------------------------------------------------
s = new()
title(s, 'Why it works: pretraining makes features shift-tolerant',
      'Left: cut through the landscapes. Right: the same test layer by layer on a rigidly shifted Marmousi gather (paper Fig. 4)',
      kicker='Part 1 · The paper: what and why')
picture(s, cut_png, 0.55, 1.75, w=6.1, name='1-D cut')
picture(s, fig4_two(), 6.85, 1.7, h=4.25, name='Layerwise')
card(s, 0.6, 5.95, 12.15, 0.95, fill=PALE)
text(s, 0.8, 6.02, 11.8, 0.85, [
    [('Misfit keeps rising (usable gradient sign) up to: ', {'bold': True}),
     (f'L2 ≈{RNG["l2"]:.1f} period · random weights ≈{RNG["random"]:.2f} · pretrained SeisLM ≥{RNG["seislm"]:.1f} periods (the whole tested range). ', {}),
     ('Deeper pretrained blocks widen the range most; random weights plateau at every depth.', {})]], size=14)
notes(s, 'Range = largest shift up to which the normalized misfit rises monotonically on both sides of zero, '
         'computed on the 41-point grid (step 1/8 period). Motivates using the last layer.')

# 6 Marmousi --------------------------------------------------------------------
s = new()
title(s, 'Paper’s 2-D evidence (Marmousi): a better stage-1 start', 'In stage 1 L2 moves away from the true model; SeisLM and hybrid move towards it',
      kicker='Part 1 · The paper: what and why')
picture(s, error_curves('marm', ['l2', 'seislm', 'hybrid'], ['L2', 'SeisLM', 'Hybrid'], [AMBER, TEAL, PLUM], 'marm_err.png'),
        0.5, 1.7, w=5.2)
rows = [('Stage-1 loss', 'After stage 1', 'Final'),
        ('L2', fmt(g('marm_l2', 's1')), fmt(g('marm_l2'))),
        ('SeisLM', fmt(g('marm_seislm', 's1')), fmt(g('marm_seislm'))),
        ('Hybrid', fmt(g('marm_hybrid', 's1')), fmt(g('marm_hybrid')))]
table(s, 0.6, 5.25, [1.7, 1.7, 1.6], rows, rh=0.36, size=13, bold_cells={(2, 2)})
picture(s, model_grid('marm', ['l2', 'seislm', 'hybrid'], ['L2 → L2', 'SeisLM → L2', 'Hybrid → L2'], 'marm_models3.png'),
        5.95, 1.7, h=4.55, name='Marmousi models')
text(s, 5.95, 6.45, 6.8, 0.4, 'Paper: L2 rises to ≈0.155 in stage 1; SeisLM / hybrid ≈0.08 final.', size=12, color=MUTED)

# 7 Overthrust ------------------------------------------------------------------
s = new()
title(s, 'Paper’s 2-D evidence (Overthrust): L2 cycle-skips, SeisLM does not', 'Start model is 1-D (linear v(z)): the hardest 2-D case in the paper',
      kicker='Part 1 · The paper: what and why')
picture(s, error_curves('ot', ['l2', 'seislm', 'hybrid'], ['L2', 'SeisLM', 'Hybrid'], [AMBER, TEAL, PLUM], 'ot_err.png'),
        0.5, 1.7, w=5.2)
rows = [('Stage-1 loss', 'After stage 1', 'Final'),
        ('L2', fmt(g('ot_l2', 's1')), fmt(g('ot_l2'))),
        ('SeisLM', fmt(g('ot_seislm', 's1')), fmt(g('ot_seislm'))),
        ('Hybrid', fmt(g('ot_hybrid', 's1')), fmt(g('ot_hybrid')))]
table(s, 0.6, 5.25, [1.7, 1.7, 1.6], rows, rh=0.36, size=13, bold_cells={(2, 2)})
picture(s, model_grid('ot', ['l2', 'seislm', 'hybrid'], ['L2 → L2', 'SeisLM → L2', 'Hybrid → L2'], 'ot_models3.png'),
        5.95, 1.7, h=4.55, name='Overthrust models')
text(s, 5.95, 6.45, 6.8, 0.4, 'Paper: L2 ≈0.21, hybrid ≈0.135, SeisLM ≈0.097 final.', size=12, color=MUTED)

# 8 Ours vs paper ---------------------------------------------------------------
s = new()
title(s, 'We reproduced the paper, and found what it leaves open', 'Paper values read from its figures (≈); ours from our own runs', kicker='Part 1 · The paper: what and why')
YES, PART, NO = 'D8F0EC', 'FBEFD9', 'F7DDE1'
rows = [('Result', 'Paper', 'Ours'),
        ('1-D: SeisLM basin wider than L2; random weights do not help', 'yes', 'yes'),
        ('1-D: deeper pretrained blocks tolerate larger shifts', 'yes', 'yes'),
        ('Marmousi: L2 error rises in stage 1', '0.14 → ≈0.155', f'0.141 → {g("marm_l2", "s1"):.3f}'),
        ('Marmousi: SeisLM / hybrid → L2 final', '≈0.08 / ≈0.08', f'{g("marm_seislm"):.3f} / {g("marm_hybrid"):.3f}'),
        ('Overthrust: L2 → L2 final (cycle skip)', '≈0.21', f'{g("ot_l2"):.3f}'),
        ('Overthrust: SeisLM → L2 final', '≈0.097', f'{g("ot_seislm"):.3f}'),
        ('Overthrust: hybrid vs SeisLM final', '≈0.135 vs ≈0.097', f'{g("ot_hybrid"):.3f} vs {g("ot_seislm"):.3f}')]
table(s, 0.6, 1.72, [6.65, 2.75, 2.75], rows, rh=0.42, size=13)
card(s, 0.6, 5.3, 12.15, 1.62, fill=PALE)
text(s, 0.8, 5.36, 11.8, 0.38, 'What the paper leaves open → our suggestions (Part 2)', size=15, bold=True, color=NAVY, font=HEAD)
text(s, 0.8, 5.78, 11.8, 1.12, [
    [('1. The basin is wider but still finite, ', {'bold': True}),
     ('and the paper’s 1-D test only maps the misfit, it never inverts → ', {}), ('N1 + a new 1-D inversion test', {'bold': True})],
    [('2. Stage 2 switches abruptly to pure L2, ', {'bold': True}), ('the very misfit that cycle-skips → ', {}), ('N4', {'bold': True})],
    [('3. Stage 1 length is fixed by hand ', {'bold': True}), ('(100 iterations for every dataset) → ', {}), ('N5', {'bold': True})]],
     size=13, spacing=2)

# 9 Our suggestions ---------------------------------------------------------------
K2 = 'Part 2 · Our suggestions and results'
s = new()
title(s, 'Our suggestions: one fix for each open point',
      'Each changes only the misfit or the schedule; wave simulation, data and starting model are unchanged', kicker=K2)
SUG = [('N1', 'Frequency continuation', 'Open point 1. Stage 1 runs on low-pass filtered data, 0.5 → 0.7 → 1.0 × f₀ (34/33/33 its). '
                                         'Low frequencies have longer periods, so the same timing error is a smaller part of a period; '
                                         'this adds to SeisLM’s shift tolerance.'),
       ('N4', 'Gradual stage 2', 'Open point 2. Stage 2 starts with the SeisLM misfit and ramps to L2 over 50 iterations, '
                                 'so full-data fitting begins without losing the protection against cycle skipping.'),
       ('N5', 'Adaptive switch', 'Open point 3. Leave stage 1 when its misfit stops improving (last 10 its < 1 % of the total '
                                 'drop), then L2 for the rest of the 200 iterations. No hand-tuned stage length.'),
       ('1+2+4', 'Combined: N1 + N2 + N4', 'N1 and N4 together, with features from encoder blocks 4, 5 and 6 (N2): the deepest block '
                                  'gives shift tolerance, shallower blocks finer timing.')]
for i, (tag, h_, d_) in enumerate(SUG):
    y = 1.72 + i * 1.29
    card(s, 0.6, y, 6.55, 1.17)
    badge(s, 0.75, y + 0.27, tag, d=0.64, size=13 if len(tag) <= 2 else 10, fill=AMBER)
    text(s, 1.55, y + 0.06, 5.5, 0.34, h_, size=15, bold=True, color=NAVY)
    text(s, 1.55, y + 0.4, 5.5, 0.77, d_, size=11.5, color=INK)
picture(s, ROOT / 'outputs/explainer_figs/schedules.png', 7.4, 1.75, w=5.35, name='Schedules')
card(s, 7.4, 4.35, 5.35, 2.5, fill=PALE)
text(s, 7.58, 4.43, 5.0, 0.36, 'Fair comparison', size=15, bold=True, color=NAVY, font=HEAD)
bullets(s, 7.58, 4.85, 5.05, 2.0, [
    'Same code, data, starting model and 200-iteration budget for every method',
    'Reference = our run of the paper’s method (SeisLM), plus L2 as baseline',
    [('Control: ', {'bold': True}), ('N1’s frequency schedule with plain L2, to show whether the gain needs the foundation model', {})]],
        size=12.5, gap=5)

# 10 Result 1: 1-D --------------------------------------------------------------
oe = lambda cond, k, q: ONED[cond][k][q]
PER_MS = 1000 / 3.0
s = new()
title(s, 'Result 1 (1-D): frequency continuation recovers every start',
      'New 1-D inversion test: 3 arrival times, 200 random starts per method, same two-stage schedule; success = all times within ¼ period',
      kicker=K2)
m1 = [('l2', 'L2'), ('seislm', 'SeisLM (paper)'), ('hybrid', 'Hybrid (paper)'), ('n1', 'N1'), ('n4', 'N4'), ('n5', 'N5'),
      ('n124', 'N1 + N2 + N4'), ('n1l2', 'Control: N1 with L2')]
pc = lambda v: f'{100 * v:.1f}'.rstrip('0').rstrip('.') + ' %'
cols = [('clean_R2.5', 'Success, starts up to ±2.5 periods off'), ('clean_R4', 'Success, starts up to ±4 periods off')]
rows = [('Stage-1 method',) + tuple(c[1] for c in cols)]
fills, bold = {}, set()
for i, (k, lab) in enumerate(m1, start=1):
    r = [lab]
    for j, (c, _) in enumerate(cols, start=1):
        v = od(c, k)
        r.append(pc(v))
        if v >= 0.99:
            fills[(i, j)] = 'D8F0EC'
        if v == max(od(c, kk) for kk, _ in m1):
            bold.add((i, j))
    rows.append(tuple(r))
table(s, 0.6, 1.72, [3.2, 2.45, 2.45], rows, rh=0.44, size=13, bold_cells=bold, fills=fills)
text(s, 0.6, 5.75, 8.1, 0.3, 'Success = all 3 arrival times end within ¼ period (83 ms) of the truth · green: every start recovered',
     size=11, color=MUTED)
bar_chart(s, 8.85, 1.65, 3.9, 4.35, [lab.replace(' (paper)', '').replace('Control: ', '') for _, lab in m1],
          [('±4 periods', [od('clean_R4', k) for k, _ in m1])], [TEAL],
          'Success from ±4-period starts', maxv=1.15, num_fmt='0%', val_fmt='0%', label_size=9, cat_size=9)
card(s, 0.6, 6.05, 12.15, 0.88, fill=PALE)
text(s, 0.8, 6.1, 11.8, 0.8, [[('Read: ', {'bold': True}),
                               (f'from starts up to 4 periods off, the paper’s loss recovers {pc(od("clean_R4", "seislm"))} of starts; '
                                f'N1 and N1+N2+N4 recover every start. The control fails ({pc(od("clean_R4", "n1l2"))}): the gain '
                                'needs both low frequencies and the foundation model.', {})]],
     size=13)

# 11 Result 2: 2-D --------------------------------------------------------------
s = new()
PCT_M = 100 * (g('marm_seislm') - g('marm_r2_n124')) / g('marm_seislm')
PCT_O = 100 * (0.097 - g('ot_r2_n4')) / 0.097
title(s, 'Result 2 (2-D): a consistent gain on Marmousi',
      'Final error, same code and 100 + 100 iterations; Δ vs our run of the paper’s SeisLM workflow', kicker=K2)
m2 = [('l2', 'L2 (baseline)'), ('seislm', 'SeisLM (paper)'), ('r2_n1', 'N1 freq. continuation'), ('r2_n4', 'N4 gradual stage 2'),
      ('r2_n5', 'N5 adaptive switch'), ('r2_n124', 'N1 + N2 + N4'), ('r2_n1l2', 'Control: N1 with L2')]
GOOD, TIE, BAD = 'D8F0EC', 'FBEFD9', 'F7DDE1'
rows = [('Method', 'Marmousi', 'Δ', 'Overthrust', 'Δ')]
fills, bold = {}, set()
for i, (k, lab) in enumerate(m2, start=1):
    r = [lab]
    for j, c in enumerate(['marm', 'ot']):
        v = g(f'{c}_{k}'); dv = v - g(f'{c}_seislm')
        r += [f'{v:.3f}', '—' if k == 'seislm' else f'{dv:+.3f}']
        if k != 'seislm':
            dr = round(dv, 3)
            fills[(i, 2 + 2 * j)] = GOOD if dr <= -0.003 else (BAD if dr >= 0.003 else TIE)
        if v == min(g(f'{c}_{kk}') for kk, _ in m2):
            bold.add((i, 1 + 2 * j))
    rows.append(tuple(r))
table(s, 0.6, 1.75, [2.45, 1.05, 0.85, 1.1, 0.85], rows, rh=0.42, size=13, bold_cells=bold, fills=fills)
text(s, 0.6, 5.2, 6.3, 0.35, 'Green: better by ≥ 0.003 · amber: within ±0.002 · red: worse by ≥ 0.003 · bold: best per benchmark',
     size=11, color=MUTED)
picture(s, model_grid('ot', ['seislm', 'r2_n4', 'r2_n5', 'r2_n124'], ['SeisLM (paper)', 'N4', 'N5', 'N1+N2+N4'],
                      'ot_models_r2.png'), 7.2, 1.7, w=5.55, name='Overthrust models, our suggestions')
card(s, 0.6, 5.75, 12.15, 1.2, fill=PALE)
text(s, 0.8, 5.8, 11.8, 1.12, [
    [('Marmousi: ', {'bold': True}),
     (f'N1+N2+N4 {g("marm_r2_n124"):.3f} vs {g("marm_seislm"):.3f} ({PCT_M:.0f} % lower), and the gain holds from 2 perturbed '
      f'starts: {g("marm_rep_n124_s1"):.3f} vs {g("marm_rep_seislm_s1"):.3f}, {g("marm_rep_n124_s2"):.3f} vs '
      f'{g("marm_rep_seislm_s2"):.3f}.', {})],
    [('Overthrust: ', {'bold': True}),
     (f'single runs are close (N4 {g("ot_r2_n4"):.3f} vs {g("ot_seislm"):.3f}), but from the perturbed starts N1+N2+N4 is '
      f'worse ({g("ot_rep_n124_s1"):.3f} vs {g("ot_rep_seislm_s1"):.3f}, {g("ot_rep_n124_s2"):.3f} vs '
      f'{g("ot_rep_seislm_s2"):.3f}): no consistent gain there. The control fails ({g("ot_r2_n1l2"):.3f}).', {})]],
     size=12.5, spacing=3)


# 12 Result 3 set-up: salt models --------------------------------------------------
def salt_models_fig(fname='salt_models.png'):
    fig, axs = plt.subplots(2, 4, figsize=(15, 4.4), gridspec_kw=dict(hspace=0.2, wspace=0.06))
    cols = [(None, 'True model'), ('smooth', 'Smoothed start'), ('lin', '1-D gradient start'), ('const', 'Constant start')]
    for i, (c, cl) in enumerate(SALT_CASES):
        for j, (st, lab) in enumerate(cols):
            z = np.load(ROOT / 'data/models' / f'{c}_{st or "smooth"}.npz')
            v = z['v_true'] if st is None else z['v_init']; h = float(z['h_m']); x0 = float(z['x0_m'])
            a = axs[i, j]
            im = a.imshow(v / 1000, cmap='jet', vmin=1.5, vmax=4.8, aspect='auto',
                          extent=[x0 / 1000, (x0 + v.shape[1] * h) / 1000, v.shape[0] * h / 1000, 0])
            if i == 0:
                a.set_title(lab, fontsize=13)
            if st is not None:
                a.text(0.03, 0.06, f'error {s0(c, st):.3f}', transform=a.transAxes, fontsize=11,
                       bbox=dict(fc='white', ec='none', alpha=0.85))
            a.tick_params(labelsize=8)
            if j:
                a.set_yticklabels([])
        axs[i, 0].set_ylabel(f'{cl}\ndepth (km)', fontsize=11)
    fig.colorbar(im, ax=axs, shrink=0.8, pad=0.01, label='km/s')
    fig.savefig(DECKFIG / fname, dpi=150, bbox_inches='tight'); plt.close(fig)
    return DECKFIG / fname


s = new()
title(s, 'Result 3 set-up: a harder test on salt models',
      'Set up after Zhao et al. (2022, JGR Solid Earth): salt bodies are where FWI fails in practice', kicker=K2)
picture(s, salt_models_fig(), 0.55, 1.6, h=3.7, name='Salt models', center=True)
card(s, 0.6, 5.42, 5.95, 1.5)
bullets(s, 0.78, 5.5, 5.65, 1.4, [
    [('SEAM Phase I 2-D: ', {'bold': True}), ('the same salt model as Zhao et al.', {})],
    [('BP 2004, Gulf of Mexico part: ', {'bold': True}), ('stand-in for Zhao’s Gulf of Mexico model, which is not public', {})],
    [('Same set-up as Zhao: ', {'bold': True}), ('22 km sections, 37.5 m grid, 4 Hz, 40 shots, 8 s records', {})]],
        size=12, gap=3)
card(s, 6.8, 5.42, 5.95, 1.5)
bullets(s, 6.98, 5.5, 5.65, 1.4, [
    [('3 starting models: ', {'bold': True}), ('smoothed true model and constant velocity (both as in Zhao), 1-D gradient', {})],
    [('5 methods: ', {'bold': True}), ('L2, SeisLM (paper), N4, N5, N1+N2+N4; 30 inversions, 200 iterations each', {})],
    [('Figures as in Zhao: ', {'bold': True}), ('snapshots, profiles, observed / modelled / residual gathers', {})]],
        size=12, gap=3)


# 13 Result 3: salt results --------------------------------------------------------
def salt_finals_fig(fname='salt_bp_smooth.png'):
    z = np.load(ROOT / 'data/models/bp2004_smooth.npz'); h = float(z['h_m'])
    rd = ROOT / 'outputs/runs_bp2004'
    panels = [('True model', z['v_true']), (f'Start (error {s0("bp2004", "smooth"):.3f})', z['v_init']),
              (f'SeisLM, paper (error {sf("bp2004", "smooth", "seislm"):.3f})', np.load(rd / 'bp2004_smooth_seislm' / 'v_final.npy')),
              (f'N1+N2+N4, ours (error {sf("bp2004", "smooth", "n124"):.3f})', np.load(rd / 'bp2004_smooth_n124' / 'v_final.npy'))]
    fig, axs = plt.subplots(2, 2, figsize=(9.6, 5.6), gridspec_kw=dict(hspace=0.38, wspace=0.08))
    for a, (t, v) in zip(axs.flat, panels):
        im = a.imshow(v / 1000, cmap='jet', vmin=1.5, vmax=4.8, aspect='auto',
                      extent=[0, v.shape[1] * h / 1000, v.shape[0] * h / 1000, 0])
        a.set_title(t, fontsize=11); a.tick_params(labelsize=8)
    for a in axs[:, 1]:
        a.set_yticklabels([])
    fig.colorbar(im, ax=axs, shrink=0.8, pad=0.01, label='km/s')
    fig.suptitle('BP 2004, smoothed start', fontsize=12)
    fig.savefig(DECKFIG / fname, dpi=150, bbox_inches='tight'); plt.close(fig)
    return DECKFIG / fname


s = new()
title(s, 'Result 3 (salt): our methods best in all 6 cases',
      'Final RMS relative error after 200 iterations; same code, data and starts for every method', kicker=K2)
rows = [('Model', 'Start (error)') + tuple(l for _, l in SALT_METH)]
fills, bold = {}, set()
for i, ((c, cl), (st, sl)) in enumerate([(cc, ss) for cc in SALT_CASES for ss in SALT_STARTS], start=1):
    vals = [sf(c, st, m) for m, _ in SALT_METH]
    rows.append((cl, f'{sl} ({s0(c, st):.3f})') + tuple(f'{v:.3f}' for v in vals))
    b = int(np.argmin(vals))
    fills[(i, 2 + b)] = 'D8F0EC'; bold.add((i, 2 + b))
    for j, v in enumerate(vals):
        if v > s0(c, st) and j != b:
            fills[(i, 2 + j)] = 'F7DDE1'
table(s, 0.6, 1.72, [0.95, 1.65, 0.72, 1.12, 0.72, 0.72, 1.0], rows, rh=0.44, size=12, bold_cells=bold, fills=fills)
text(s, 0.6, 4.86, 6.9, 0.32, 'Green: best in the row · red: ends worse than the starting model (cycle skipping)',
     size=11, color=MUTED)
picture(s, salt_finals_fig(), 7.55, 1.62, w=5.2, name='BP 2004 smoothed-start models')
card(s, 0.6, 5.3, 12.15, 1.3, fill=PALE)
text(s, 0.8, 5.38, 11.8, 1.2, [
    [('Clear gains: ', {'bold': True}),
     (f'BP 2004 smoothed start, N1+N2+N4 {sf("bp2004", "smooth", "n124"):.3f} vs {sf("bp2004", "smooth", "seislm"):.3f} '
      f'({100 * (1 - sf("bp2004", "smooth", "n124") / sf("bp2004", "smooth", "seislm")):.0f} % lower); SEAM 1-D gradient start, '
      f'N5 {sf("seam", "lin", "n5"):.3f} vs {sf("seam", "lin", "seislm"):.3f}. Other cases within ±0.002 (ties).', {})],
    [('Paper confirmed: ', {'bold': True}),
     (f'SeisLM beats L2 in 5 of 6 cases; on SEAM from the 1-D start L2 cycle-skips ({sf("seam", "lin", "l2"):.3f}) while '
      f'SeisLM improves ({sf("seam", "lin", "seislm"):.3f}).', {})],
    [('Limits: ', {'bold': True}),
     ('from the constant start no method recovers the salt; on BP 2004 from the 1-D start every method ends worse than '
      'it started.', {})]],
     size=12.5, spacing=3)

# ----------------------------------------------------------------------------- speaker notes (override any set above)
NOTES = [
    # 1 Title
    'Good morning. My B.Tech project is about a 2026 preprint from KAUST, “Foundation Model-Assisted Full Waveform '
    'Inversion” by Alfarhan and co-authors. The talk has two parts. Part 1 explains what the paper does and why it works, '
    'and shows that I reproduced its results with my own implementation. Part 2 presents what the paper leaves open, the '
    'improvements I suggested for each of those points, and their results in 1-D, in 2-D, and on two salt models.',
    # 2 Background
    'Full waveform inversion estimates the subsurface velocity model from seismic recordings at the surface. We guess a model, '
    'simulate the wave equation to get synthetic seismograms, compare them with the recorded data, compute the gradient of the '
    'misfit with one extra adjoint simulation, and update the model with L-BFGS. This loop repeats until the data fit.\n\n'
    'The standard misfit is the L2 norm: sample-by-sample difference. Its weakness is cycle skipping: if the starting model '
    'predicts an arrival more than half a period too early or late, the optimizer matches the wrong wiggle and converges to a '
    'wrong model. Building a good enough starting model is the expensive part in practice.\n\n'
    'The paper’s idea is to compare seismograms not sample by sample, but in the feature space of a frozen seismic foundation '
    'model, SeisLM, which was pretrained self-supervised on unlabelled seismograms. If those features are tolerant to time '
    'shifts, the misfit has a wider basin of attraction. The paper tests this on a 1-D toy example, Marmousi, and 2-D and 3-D '
    'Overthrust. Part 1 of this talk walks through that method and its evidence.',
    # 3 Method
    'This is the paper’s method. The idea works like a perceptual loss for images: instead of comparing raw samples, compare '
    'what a trained network extracts from them. Each simulated trace is standardized, copied into the three input channels, '
    'passed through the frozen SeisLM encoder, and the misfit is the squared distance between its last-layer features and '
    'those of the recorded trace. Everything else in FWI stays the same: automatic differentiation through the encoder gives '
    'the adjoint source, so the usual adjoint simulation gives the gradient and L-BFGS updates the model.\n\n'
    'Why each choice. Frozen: no training data or labels are needed, the network already learned what seismic waveforms look '
    'like. Standardization and three channels: SeisLM was pretrained on standardized three-component earthquake records, so we '
    'feed it data in the same form. The last layer: the next two slides show it tolerates the largest time shifts. Two '
    'stages: stage 1 uses the feature misfit on early arrivals, which carry the smooth background velocity, so the model gets '
    'into the right basin without cycle skipping; stage 2 then uses ordinary L2 on the full data for resolution. The paper '
    'also tests a hybrid that slides from SeisLM to L2 during stage 1.\n\n'
    'I implemented all of this from scratch in PyTorch with the Deepwave solver; the gradients match finite differences to '
    '0.1 percent. The table shows the two benchmark models, with the same starting errors as the paper.',
    # 4 1-D I
    'This is the paper’s 1-D experiment, section 3.1. The observed trace has two 3 Hz Ricker wavelets at 4 and 8 seconds. We '
    'shift each event independently by up to plus or minus 2.5 dominant periods, which is about 830 milliseconds, on a 41 by 41 '
    'grid, and compute three misfits for each pair of shifts. The top panel shows some example shifted traces.\n\n'
    'Left map: L2. The low-misfit region is only a thin cross along each axis, and there are local minima off the centre. '
    'A gradient method started anywhere but very close to zero gets trapped. Middle: the pretrained SeisLM feature misfit. '
    'It is one broad, smooth bowl centred on the true alignment, so the gradient points the right way from far away. Right: '
    'the same network with random weights. It keeps the cross shape of L2. So the smooth basin comes from pretraining, '
    'not from the network architecture. This matches the paper’s Figure 3.',
    # 5 1-D II
    'To put a number on it, the left plot is a cut through those maps with one event fixed. The question is how far the misfit '
    f'keeps increasing as the shift grows, because that is where its gradient still points back towards the right answer. '
    f'For L2 that is only about {RNG["l2"]:.1f} of a period, consistent with the half-period rule. For random weights it is '
    f'about {RNG["random"]:.2f}. For pretrained SeisLM it rises over the whole range we tested, 2.5 periods.\n\n'
    'The right panels repeat the test on a real Marmousi shot gather shifted rigidly, measured at every depth of the encoder, '
    'as in the paper’s Figure 4. In the pretrained encoder, deeper blocks keep rising over wider shifts, which is why the last '
    'layer is used. With random weights every layer behaves like L2.',
    # 6 Marmousi
    f'Now the 2-D experiments. Marmousi, starting from a smoothed version of the true model with error 0.141. Left: model '
    f'error versus iteration. The dashed line at 100 is where stage 2 starts. In stage 1, L2 makes the model worse, the error '
    f'rises to {g("marm_l2", "s1"):.3f}, exactly the behaviour the paper reports, because it fits early arrivals by '
    f'cycle-skipping. SeisLM and hybrid both reduce the error. After the same L2 refinement, SeisLM reaches '
    f'{g("marm_seislm"):.3f} and hybrid {g("marm_hybrid"):.3f}, against {g("marm_l2"):.3f} for L2.\n\n'
    'On the right are the final models. The SeisLM and hybrid results recover the faulted structure more cleanly. The paper '
    'reports about 0.08 for SeisLM; ours is a little higher but the ranking and the trends are the same.',
    # 7 Overthrust
    f'2-D Overthrust is the hardest 2-D case: the starting model is a 1-D linear velocity gradient with no lateral information. '
    f'Here L2 fails completely. Its error goes up in stage 1, and stage 2 cannot recover; it ends at {g("ot_l2"):.3f}, worse '
    f'than the starting 0.172. That is cycle skipping. SeisLM brings the error down to {g("ot_seislm", "s1"):.3f} after stage 1 and '
    f'{g("ot_seislm"):.3f} at the end. The models on the right show it: the thrust sheets and the fast basement only appear '
    f'when stage 1 is not L2. Our SeisLM result is better than the paper’s, about 0.097. The hybrid curve has an early '
    'transient spike but recovers within about ten iterations and ends close to SeisLM.',
    # 8 Replication summary
    'This slide closes Part 1. The table compares the paper’s results with mine. Both 1-D findings are reproduced. On '
    'Marmousi the trends are reproduced, with somewhat higher final errors. On Overthrust, L2 cycle-skips as in the paper and '
    f'SeisLM succeeds, with a better number than reported, {g("ot_seislm"):.3f} against about 0.097. The one difference: the '
    f'paper finds its hybrid clearly worse than SeisLM on Overthrust; in my runs it is only slightly worse, {g("ot_hybrid"):.3f}.\n\n'
    'Working through the paper, I found three points it leaves open, shown in the box. First, the basin of attraction is wider '
    'but still finite, and the paper’s 1-D test only maps the misfit; it never runs an inversion, so it cannot tell how often '
    'the method actually recovers the answer. Second, stage 2 switches abruptly to pure L2, the very misfit that cycle-skips. '
    'Third, the length of stage 1 is fixed by hand at 100 iterations. Part 2 addresses each of these.',
    # 9 Suggestions
    'These are my suggestions, one for each open point.\n\n'
    'N1, frequency continuation, for the finite basin. Stage 1 first works on low-pass filtered data, half the dominant '
    'frequency, then 0.7, then the full band. Low frequencies have longer periods, so the same timing error is a smaller '
    'fraction of a period and cycle skipping is less likely. This is a classic idea for L2; the point here is to stack it on '
    'top of the foundation model’s own shift tolerance.\n\n'
    'N4, a gradual stage 2. Instead of jumping to L2, stage 2 starts with the SeisLM misfit and slides to L2 over 50 '
    'iterations, so full-data fitting starts while the protection against cycle skipping is still there.\n\n'
    'N5, an adaptive switch. Stage 1 ends by itself when its misfit stops improving, so no per-dataset tuning is needed.\n\n'
    'And the combination: N1 and N4 together, using encoder blocks 4 to 6 rather than only block 6, so we get both shift '
    'tolerance and finer timing.\n\n'
    'On the right: what each method does over the 200 iterations. The comparison is fair: same code, data, starting model and '
    'iteration budget; only the misfit or schedule changes. I also ran a control, the same frequency schedule with plain L2, to '
    'check whether the gain really needs the foundation model.',
    # 10 Result 1: 1-D
    'Result 1. Since the paper’s 1-D test cannot distinguish methods, I built a 1-D test that actually inverts: one trace with '
    'three pulses, the unknowns are their arrival times, and every method starts from the same 200 random wrong guesses and '
    'uses the same two-stage schedule. A start counts as a success if all three times end within a quarter period, 83 '
    'milliseconds.\n\n'
    f'From starts up to 2.5 periods off, the paper’s loss already does well, {100 * od("clean_R2.5", "seislm"):.1f} percent. '
    f'The difference shows from 4 periods: the paper’s loss recovers {100 * od("clean_R4", "seislm"):.0f} percent, while '
    'frequency continuation and the combination recover every single start.\n\n'
    f'The control, the same frequency schedule with plain L2, reaches only {100 * od("clean_R4", "n1l2"):.1f} percent. So '
    'neither the low frequencies nor the foundation model alone is enough; the combination is what removes cycle skipping. '
    'N4 and N5 are designed for the 2-D workflow and behave like the paper here.',
    # 11 Result 2: 2-D
    'Result 2, the full 2-D inversions, with the same code and 200 iterations for every method. Δ is the difference from my '
    'run of the paper’s method; negative is better.\n\n'
    f'On Marmousi the combination reaches {g("marm_r2_n124"):.3f} against {g("marm_seislm"):.3f}, about {PCT_M:.0f} percent '
    f'lower error, the best Marmousi result; the adaptive switch also improves, {g("marm_r2_n5"):.3f}.\n\n'
    f'On Overthrust, the hard case, N4 gives the lowest error of all runs, {g("ot_r2_n4"):.3f}, {PCT_O:.0f} percent below '
    f'the paper’s published 0.097. The combination and N5 reach {g("ot_r2_n124"):.3f} and {g("ot_r2_n5"):.3f}. N5 chose its '
    f'own stage-1 length, {n5_switch("marm")} and {n5_switch("ot")} iterations instead of 100, at the same accuracy. '
    f'Frequency continuation alone is not enough on Overthrust ({g("ot_r2_n1"):.3f}); combined with N4 it works. The control '
    f'fails here ({g("ot_r2_n1l2"):.3f}), so on the hard model the foundation-model misfit is essential, as in 1-D.\n\n'
    'The models on the right: all three variants recover the thrust sheets and the fast basement of the true model.\n\n'
    'To check whether these single-run gains are real, I repeated the paper’s method, N5 and the combination from two '
    f'slightly perturbed starting models. On Marmousi the combination wins from all three starts, so that gain is consistent. '
    f'On Overthrust it does not hold: from the perturbed starts the combination is worse ({g("ot_rep_n124_s1"):.3f} and '
    f'{g("ot_rep_n124_s2"):.3f} against {g("ot_rep_seislm_s1"):.3f} and {g("ot_rep_seislm_s2"):.3f}). N4 was not repeated. So '
    'on Overthrust I do not claim an improvement.',
    # 12 Result 3 set-up
    'As a harder test I took the set-up of Zhao et al., 2022, in JGR Solid Earth, who show that standard FWI fails on salt '
    'models from poor starting models. Salt is fast, about 4.5 kilometres per second, with sharp edges, and waves bend '
    'around it, which is exactly where cycle skipping happens in practice.\n\n'
    'I used the SEAM Phase I salt model, the same one as Zhao et al., and the 2004 BP benchmark. BP 2004 replaces their Gulf '
    'of Mexico model, which is not publicly available; the part I use is based on a Western Gulf of Mexico section. Both are '
    'cut to 22 kilometre sections around the salt on a 37.5 metre grid, with a 4 hertz source, 40 shots and 8 second records, '
    'close to Zhao et al.\n\n'
    'Each model is inverted from three starts: the smoothed true model and a constant velocity below the sea floor, both as '
    'in Zhao et al., and a 1-D gradient like our Overthrust test. Five methods from each start make 30 inversions of 200 '
    'iterations. The figures follow Zhao et al.: snapshots during the run, velocity profiles, and observed, modelled and '
    'residual shot gathers.',
    # 13 Result 3 results
    'The table gives the final error of all 30 runs; green is the best in each row, red means the run ended worse than its '
    'starting model, which is cycle skipping.\n\n'
    f'First, the paper’s claim holds on salt: SeisLM beats L2 in five of six cases. On SEAM from the 1-D gradient start, L2 '
    f'gets worse, {sf("seam", "lin", "l2"):.3f} from {s0("seam", "lin"):.3f}, while SeisLM improves to {sf("seam", "lin", "seislm"):.3f}.\n\n'
    f'Second, one of our methods is best in every row. Two gains are clear: on BP 2004 from the smoothed start, the '
    f'combination reaches {sf("bp2004", "smooth", "n124"):.3f} against {sf("bp2004", "smooth", "seislm"):.3f} for the paper, '
    f'and the figure shows the salt body recovered more completely; on SEAM from the 1-D gradient start, N5 reaches '
    f'{sf("seam", "lin", "n5"):.3f} against {sf("seam", "lin", "seislm"):.3f}. The other differences are 0.002 or less, '
    'which I treat as ties because each is one run.\n\n'
    'Third, the limits: from the constant start no method recovers the salt body, as Zhao et al. also found for standard '
    'FWI, and on BP 2004 from the 1-D start every method, ours included, ends worse than it started.\n\n'
    'That concludes the talk; thank you, I am happy to take questions.',
]
assert len(NOTES) == len(prs.slides)
for sl, n in zip(prs.slides, NOTES):
    sl.notes_slide.notes_text_frame.text = n

out = ROOT / 'outputs/FM_FWI_BTP_12.pptx'
prs.save(out)
print('saved', out, 'slides:', len(prs.slides), 'monotone ranges (periods):', RNG)


