"""Shared slide helpers (styles, text, tables, charts) extracted from build_deck_12.py; creates the Presentation prs."""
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

