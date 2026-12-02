"""B.Tech project report (PDF): outputs/FM_FWI_BTP_Report.pdf.

All numbers are read from the saved run outputs (outputs/runs*, data/models); figures come from outputs/* and are
made here where missing. Equations are rendered with matplotlib mathtext.
Run with the deck venv:  python reporting/build_report.py
"""
import json
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from PIL import Image as PILImage
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import cm
from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfbase.pdfmetrics import registerFontFamily
from reportlab.platypus import (BaseDocTemplate, PageTemplate, Frame, Paragraph, Spacer, Image, Table, TableStyle,
                                PageBreak, KeepTogether, ListFlowable, ListItem, NextPageTemplate, CondPageBreak)
from reportlab.platypus.tableofcontents import TableOfContents

ROOT = Path(__file__).resolve().parents[1]
RUNS, DF, EF, FG = ROOT / 'outputs/runs', ROOT / 'outputs/deck_figures', ROOT / 'outputs/explainer_figs', ROOT / 'outputs/figures'
RF = ROOT / 'outputs/report_figs'; RF.mkdir(parents=True, exist_ok=True)
OUT = ROOT / 'outputs/FM_FWI_BTP_Report.pdf'

# ----------------------------------------------------------------------------- title-page details (placeholders)
INFO = dict(students='Nitin Nigam (23125024)<br/>Ishit Kalra (23125014)',
            supervisor='Prof. Simanchal Padhy',
            department='Mehta Family School of Data Science &amp; Artificial Intelligence',
            institute='Indian Institute of Technology Roorkee', month='November 2026')

F_ = 'C:/Windows/Fonts/'
for n, f in [('Body', 'calibri.ttf'), ('Body-B', 'calibrib.ttf'), ('Body-I', 'calibrii.ttf'), ('Body-BI', 'calibriz.ttf'),
             ('Head', 'cambriab.ttf')]:
    pdfmetrics.registerFont(TTFont(n, F_ + f))
registerFontFamily('Body', normal='Body', bold='Body-B', italic='Body-I', boldItalic='Body-BI')
NAVY, TEAL, MUTED, PALE = (colors.HexColor(h) for h in ['#0F2A43', '#2A9D8F', '#5B6B7A', '#E8EEF4'])
GREEN, RED, SAND = colors.HexColor('#D8F0EC'), colors.HexColor('#F7DDE1'), colors.HexColor('#FBEFD9')

# ----------------------------------------------------------------------------- data


def hist(path):
    rows = [json.loads(l) for l in (Path(path) / 'history.jsonl').read_text().splitlines() if l.strip()]
    return ([r for r in rows if r['type'] == 'iter'], [r for r in rows if r['type'] == 'eval'],
            [r for r in rows if r['type'] == 'segment_end'])


def fin(path, stage='s2'):
    seg = hist(path)[2]
    p = [r for r in seg if (r['seg'] == stage if stage == 's2' else r['seg'].startswith('s1'))]
    return p[-1]['rms_rel']


def start_err(path):
    return hist(path)[0][0]['rms_rel']


G = {f'{c}_{k}': fin(RUNS / f'{c}_{k}') for c in ['marm', 'ot']
     for k in ['l2', 'seislm', 'hybrid', 'r2_n1', 'r2_n1l2', 'r2_n2', 'r2_n4', 'r2_n5', 'r2_n124',
               'rep_seislm_s1', 'rep_seislm_s2', 'rep_n5_s1', 'rep_n5_s2', 'rep_n124_s1', 'rep_n124_s2']}
S1 = {f'{c}_{k}': fin(RUNS / f'{c}_{k}', 's1') for c in ['marm', 'ot'] for k in ['l2', 'seislm', 'hybrid']}
REPS0 = {f'{c}_rep_{k}_s{s}': start_err(RUNS / f'{c}_rep_{k}_s{s}') for c in ['marm', 'ot'] for k in ['seislm'] for s in (1, 2)}
ONED = json.loads((RUNS / 'diagnostics/oned_r2.json').read_text())['results']
od = lambda c, k, q='success': ONED[c][k][q]
SM = [('l2', 'L2'), ('seislm', 'SeisLM (paper)'), ('n4', 'N4'), ('n5', 'N5'), ('n124', 'N1+N2+N4')]
SALT = {(c, st, m): (start_err(ROOT / f'outputs/runs_{c}' / f'{c}_{st}_{m}'), fin(ROOT / f'outputs/runs_{c}' / f'{c}_{st}_{m}'))
        for c in ['seam', 'bp2004'] for st in ['const', 'lin', 'smooth'] for m, _ in SM}
f3 = lambda x: f'{x:.3f}'
pc = lambda v: f'{100 * v:.1f}'.rstrip('0').rstrip('.') + ' %'


def n5_switch(c):
    return [r for r in hist(RUNS / f'{c}_r2_n5')[2] if r['seg'] == 's1'][-1]['it']


def monotone_range(x, y):
    c = int(np.argmin(np.abs(x))); r = c
    while r + 1 < len(y) and y[r + 1] >= y[r]:
        r += 1
    l = c
    while l - 1 >= 0 and y[l - 1] >= y[l]:
        l -= 1
    return min(x[r] - x[c], x[c] - x[l])


z3 = np.load(RUNS / 'diagnostics/fig3.npz'); _mid = int(np.argmin(np.abs(z3['shifts_ms']))); _per = z3['shifts_ms'] / (1000 / 3)
RNG = {k: monotone_range(_per, z3[k][:, _mid] / z3[k][:, _mid].max()) for k in ['l2', 'seislm', 'random']}

# ----------------------------------------------------------------------------- new figures


def eq_png(name, tex, fs=15):
    p = RF / f'eq_{name}.png'
    fig = plt.figure(figsize=(0.01, 0.01))
    fig.text(0, 0, f'${tex}$', fontsize=fs)
    fig.savefig(p, dpi=220, bbox_inches='tight', pad_inches=0.04, transparent=True); plt.close(fig)
    return p


def models_fig(case, keys, labels, fname, src='v_end_s2.npy', dx=None, vmax=5.5):
    f = {'marm': ('marmousi', 15), 'ot': ('overthrust2d', 25)}[case]
    z = np.load(ROOT / 'data/models' / f'{f[0]}.npz'); vt = z['v_true']; nw = int(z['n_water']); dx = dx or f[1]
    err = lambda v: np.sqrt(np.mean(((v - vt)[nw:] / vt[nw:]) ** 2))
    panels = [('True model', vt)] + [(f'{l} (error {err(np.load(RUNS / f"{case}_{k}" / src)):.3f})',
                                       np.load(RUNS / f'{case}_{k}' / src)) for k, l in zip(keys, labels)]
    rows = int(np.ceil(len(panels) / 2))
    fig, axs = plt.subplots(rows, 2, figsize=(12, 2.6 * rows), squeeze=False, gridspec_kw=dict(hspace=0.4, wspace=0.1))
    for a in axs.flat:
        a.axis('off')
    for a, (t, v) in zip(axs.flat, panels):
        a.axis('on')
        im = a.imshow(v / 1000, cmap='jet', vmin=1.5, vmax=vmax, aspect='auto',
                      extent=[0, v.shape[1] * dx / 1000, v.shape[0] * dx / 1000, 0])
        a.set_title(t, fontsize=11); a.tick_params(labelsize=8)
    fig.colorbar(im, ax=axs, shrink=0.7, label='velocity (km/s)')
    fig.savefig(RF / fname, dpi=150, bbox_inches='tight'); plt.close(fig)
    return RF / fname


def repeats_fig(fname='repeats.png'):
    fig, axs = plt.subplots(1, 2, figsize=(11, 3.6))
    for a, (c, cn) in zip(axs, [('marm', 'Marmousi'), ('ot', 'Overthrust')]):
        meth = [('seislm', 'seislm', 'SeisLM (paper)', '#0F2A43'), ('n5', 'r2_n5', 'N5', '#3D5A80'),
                ('n124', 'r2_n124', 'N1+N2+N4', '#2A9D8F')]
        x = np.arange(3); w = 0.26
        for i, (k, kk, lab, col) in enumerate(meth):
            vals = [G[f'{c}_{kk}'], G[f'{c}_rep_{k}_s1'], G[f'{c}_rep_{k}_s2']]
            b = a.bar(x + (i - 1) * w, vals, w, color=col, label=lab)
            a.bar_label(b, fmt='%.3f', fontsize=7.5)
        a.set_xticks(x, ['original start', 'perturbed start 1', 'perturbed start 2'])
        a.set_title(cn); a.set_ylabel('final RMS relative error')
        lo = min(G[f'{c}_{kk}'] for _, kk, _, _ in meth) * 0.85; a.set_ylim(lo, None)
        a.spines[['top', 'right']].set_visible(False)
    axs[0].legend(frameon=False, fontsize=9)
    fig.tight_layout(); fig.savefig(RF / fname, dpi=150); plt.close(fig)
    return RF / fname


def curves_fig(fname='curves_r2.png'):
    meth = [('seislm', 'SeisLM (paper)', '#0F2A43'), ('r2_n1', 'N1', '#7FC8BE'), ('r2_n4', 'N4', '#8E6CC2'),
            ('r2_n5', 'N5', '#3D5A80'), ('r2_n124', 'N1+N2+N4', '#2A9D8F'), ('l2', 'L2', '#E8A33D')]
    fig, axs = plt.subplots(1, 2, figsize=(12, 3.8))
    for a, (c, cn) in zip(axs, [('marm', 'Marmousi'), ('ot', 'Overthrust')]):
        for k, lab, col in meth:
            it = hist(RUNS / f'{c}_{k}')[0]
            a.plot([r['it'] for r in it], [r['rms_rel'] for r in it], color=col, lw=1.6, label=lab)
        a.axvline(100, color='gray', ls='--', lw=1); a.set_title(cn); a.set_xlabel('iteration')
        a.set_ylabel('RMS relative error'); a.spines[['top', 'right']].set_visible(False)
    axs[1].legend(frameon=False, fontsize=8)
    fig.tight_layout(); fig.savefig(RF / fname, dpi=150); plt.close(fig)
    return RF / fname


FIG_MARM_R2 = models_fig('marm', ['seislm', 'r2_n1', 'r2_n5', 'r2_n124'], ['SeisLM (paper)', 'N1', 'N5', 'N1+N2+N4'],
                         'marm_models_r2.png', vmax=5.5)
FIG_REP = repeats_fig()
FIG_CURVES_R2 = curves_fig()

EQ = {}
EQ['wave'] = eq_png('wave', r'\frac{1}{v^2(\mathbf{x})}\,\frac{\partial^2 u_s(\mathbf{x},t)}{\partial t^2}-\nabla^2 u_s(\mathbf{x},t)=w(t)\,\delta(\mathbf{x}-\mathbf{x}_s)')
EQ['l2'] = eq_png('l2', r'J_{L2}(m)=\frac{1}{2}\sum_{s}\sum_{r}\int_0^T\left(d_{s,r}(m;t)-d^{\,obs}_{s,r}(t)\right)^2\,dt')
EQ['grad'] = eq_png('grad', r'\nabla_v J(\mathbf{x})=-\frac{2}{v^3(\mathbf{x})}\sum_s\int_0^T\lambda_s(\mathbf{x},t)\,\frac{\partial^2 u_s(\mathbf{x},t)}{\partial t^2}\,dt')
EQ['norm'] = eq_png('norm', r'\mathcal{N}(d)=\frac{d-\mu_d}{\max(\sigma_d,\ \epsilon)},\qquad \mathcal{R}(d)=[\,d,\ d,\ d\,]\ \ (Z,\,N,\,E)')
EQ['feat'] = eq_png('feat', r'J_F(m)=\frac{1}{2}\sum_s\sum_r\left\Vert F_k\!\left(\mathcal{R}\,\mathcal{N}\,d_{s,r}(m)\right)-F_k\!\left(\mathcal{R}\,\mathcal{N}\,d^{\,obs}_{s,r}\right)\right\Vert_F^2,\qquad k=6')
EQ['adj'] = eq_png('adj', r'\frac{\partial J_F}{\partial d}=\left(\frac{\partial F_k(\mathcal{R}\mathcal{N}d)}{\partial d}\right)^{\!T}\left(F_k(\mathcal{R}\mathcal{N}d)-F_k(\mathcal{R}\mathcal{N}d^{\,obs})\right)')
EQ['hyb'] = eq_png('hyb', r'J_H^{(i)}=\alpha_i\,\frac{J_{L2}}{J_{L2}(m_0)}+(1-\alpha_i)\,\frac{J_F}{J_F(m_0)},\qquad \alpha_i=\min(1,\ i/100)')
EQ['rms'] = eq_png('rms', r'E(v)=\sqrt{\frac{1}{|\Omega|}\sum_{\mathbf{x}\in\Omega}\left(\frac{v(\mathbf{x})-v_{true}(\mathbf{x})}{v_{true}(\mathbf{x})}\right)^2}')
EQ['fd'] = eq_png('fd', r'\rho(h)=\frac{J(m+h\,\delta m)-J(m-h\,\delta m)}{2h\,\langle\nabla J(m),\ \delta m\rangle}')
EQ['lp'] = eq_png('lp', r'|H(f)|^2=\frac{1}{1+(f/f_c)^8},\qquad f_c\in\{0.5f_0,\ 0.7f_0,\ 1.0f_0\}')
EQ['ml'] = eq_png('ml', r'J_{N2}(m)=\sum_{k\in\{4,5,6\}}\frac{1}{3}\,\frac{J_{F_k}(m)}{J_{F_k}(m_0)}')
EQ['n4'] = eq_png('n4', r'J^{(j)}_{stage\,2}=\beta_j\,\frac{J_{L2}}{J_{L2}(m_{100})}+(1-\beta_j)\,\frac{J_F}{J_F(m_{100})},\qquad \beta_j=\min(1,\ j/50)')
EQ['n5'] = eq_png('n5', r'J_{n-10}-J_n<\tau\,(J_0-J_n),\qquad \tau=0.01,\quad 30\leq n\leq 150')

# ----------------------------------------------------------------------------- styles and helpers
ss = {}
ss['body'] = ParagraphStyle('body', fontName='Body', fontSize=11, leading=15.4, spaceAfter=7, alignment=TA_JUSTIFY,
                            textColor=colors.HexColor('#1B2733'))
ss['bodyl'] = ParagraphStyle('bodyl', parent=ss['body'], alignment=0)
ss['h1'] = ParagraphStyle('h1', fontName='Head', fontSize=20, leading=25, textColor=NAVY, spaceBefore=2, spaceAfter=12, keepWithNext=1)
ss['h2'] = ParagraphStyle('h2', fontName='Head', fontSize=14, leading=18, textColor=NAVY, spaceBefore=10, spaceAfter=5, keepWithNext=1)
ss['h3'] = ParagraphStyle('h3', fontName='Body-B', fontSize=11.5, leading=15, textColor=TEAL, spaceBefore=6, spaceAfter=3, keepWithNext=1)
ss['cap'] = ParagraphStyle('cap', parent=ss['body'], fontName='Body-I', fontSize=9.6, leading=12.4, textColor=MUTED,
                           alignment=TA_JUSTIFY, spaceAfter=12)
ss['cell'] = ParagraphStyle('cell', parent=ss['body'], fontSize=9.6, leading=11.8, spaceAfter=0, alignment=0)
ss['cellb'] = ParagraphStyle('cellb', parent=ss['cell'], fontName='Body-B')
ss['cellh'] = ParagraphStyle('cellh', parent=ss['cell'], fontName='Body-B', textColor=colors.white)
ss['ref'] = ParagraphStyle('ref', parent=ss['body'], fontSize=10, leading=13.4, leftIndent=18, firstLineIndent=-18, alignment=0)
ss['center'] = ParagraphStyle('center', parent=ss['body'], alignment=TA_CENTER)
ss['toc0'] = ParagraphStyle('toc0', fontName='Body-B', fontSize=11.5, leading=17, leftIndent=0)
ss['toc1'] = ParagraphStyle('toc1', fontName='Body', fontSize=10.5, leading=14.5, leftIndent=18)

W = A4[0] - 5.0 * cm
story = []
P = lambda t, s='body': story.append(Paragraph(t, ss[s]))
CH = [0]; SEC = [0]
FIGN = [0]; TABN = [0]; EQN = [0]
REF_F, REF_T, REF_E = {}, {}, {}


def H1(t):
    CH[0] += 1; SEC[0] = 0
    story.append(PageBreak())
    p = Paragraph(f'{CH[0]}&nbsp;&nbsp;{t}', ss['h1']); p._toc = (0, f'{CH[0]}  {t}'); story.append(p)


def H1u(t):                      # unnumbered chapter (abstract, references, appendices)
    story.append(PageBreak())
    p = Paragraph(t, ss['h1']); p._toc = (0, t); story.append(p)


def H2(t):
    SEC[0] += 1
    story.append(CondPageBreak(5 * cm))
    p = Paragraph(f'{CH[0]}.{SEC[0]}&nbsp;&nbsp;{t}', ss['h2']); p._toc = (1, f'{CH[0]}.{SEC[0]}  {t}'); story.append(p)


def H3(t):
    story.append(Paragraph(t, ss['h3']))


def bullets(items):
    story.append(ListFlowable([ListItem(Paragraph(i, ss['body']), leftIndent=14, value='•') for i in items],
                              bulletType='bullet', start='•', leftIndent=14, bulletFontName='Body', bulletFontSize=10))


def fig(path, caption, width=1.0, label=None, maxh=12.5 * cm):
    FIGN[0] += 1
    if label:
        REF_F[label] = FIGN[0]
    im = PILImage.open(path); w = W * width; h = w * im.height / im.width
    if h > maxh:
        h = maxh; w = h * im.width / im.height
    story.append(KeepTogether([Spacer(1, 4), Image(str(path), width=w, height=h), Spacer(1, 4),
                               Paragraph(f'<b>Figure {FIGN[0]}.</b> {caption}', ss['cap'])]))


def eq(key, label=None):
    EQN[0] += 1
    if label:
        REF_E[label] = EQN[0]
    im = PILImage.open(EQ[key]); h = im.height / 220 * 72 * 0.95; w = im.width / 220 * 72 * 0.95
    if w > W * 0.86:
        h *= W * 0.86 / w; w = W * 0.86
    t = Table([[Image(str(EQ[key]), width=w, height=h), Paragraph(f'({EQN[0]})', ss['bodyl'])]],
              colWidths=[W * 0.9, W * 0.1])
    t.setStyle(TableStyle([('ALIGN', (0, 0), (0, 0), 'CENTER'), ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
                           ('ALIGN', (1, 0), (1, 0), 'RIGHT'), ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
                           ('TOPPADDING', (0, 0), (-1, -1), 2)]))
    story.append(t)


def table(rows, widths, caption, fills=None, bold_first_col=False, label=None, font=None):
    TABN[0] += 1
    if label:
        REF_T[label] = TABN[0]
    data = []
    for i, r in enumerate(rows):
        st = ss['cellh'] if i == 0 else ss['cell']
        data.append([Paragraph(str(c), ss['cellb'] if (bold_first_col and j == 0 and i) else st) for j, c in enumerate(r)])
    t = Table(data, colWidths=[w * W for w in widths], repeatRows=1)
    sty = [('BACKGROUND', (0, 0), (-1, 0), NAVY), ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
           ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#EEF2F6')]),
           ('LINEBELOW', (0, 0), (-1, -1), 0.25, colors.HexColor('#D5DCE3')),
           ('TOPPADDING', (0, 0), (-1, -1), 3), ('BOTTOMPADDING', (0, 0), (-1, -1), 3)]
    for (i, j), c in (fills or {}).items():
        sty.append(('BACKGROUND', (j, i), (j, i), c))
    t.setStyle(TableStyle(sty))
    cap = Paragraph(f'<b>Table {TABN[0]}.</b> {caption}', ss['cap'])
    story.append(KeepTogether([cap, t, Spacer(1, 12)]) if len(rows) <= 14 else t)
    if len(rows) > 14:
        story.insert(len(story) - 1, cap); story.append(Spacer(1, 12))


def box(title, lines, color=PALE):
    inner = [Paragraph(f'<b>{title}</b>', ss['bodyl'])] + [Paragraph(l, ss['bodyl']) for l in lines]
    t = Table([[inner]], colWidths=[W])
    t.setStyle(TableStyle([('BACKGROUND', (0, 0), (-1, -1), color), ('LEFTPADDING', (0, 0), (-1, -1), 10),
                           ('RIGHTPADDING', (0, 0), (-1, -1), 10), ('TOPPADDING', (0, 0), (-1, -1), 7),
                           ('BOTTOMPADDING', (0, 0), (-1, -1), 7)]))
    story.append(KeepTogether([t, Spacer(1, 10)]))


# figure / table numbers are assigned in order; text refers to them through these fixed numbers (checked at the end)
Fn = lambda k: f'Figure {REF_F.get(k, "?")}'
Tn = lambda k: f'Table {REF_T.get(k, "?")}'
En = lambda k: f'Eq. ({REF_E.get(k, "?")})'

# ============================================================================= front matter
story.append(Spacer(1, 2.2 * cm))
story.append(Paragraph('B.Tech Project Report', ParagraphStyle('k', fontName='Body-B', fontSize=12, textColor=TEAL, alignment=TA_CENTER)))
story.append(Spacer(1, 0.6 * cm))
story.append(Paragraph('Foundation Model-Assisted Full Waveform Inversion:<br/>Reproduction, Extensions and Tests on Salt Models',
                       ParagraphStyle('t', fontName='Head', fontSize=24, leading=31, textColor=NAVY, alignment=TA_CENTER)))
story.append(Spacer(1, 1.6 * cm))
for line in [f'Submitted by<br/><b>{INFO["students"]}</b>', f'Under the supervision of<br/><b>{INFO["supervisor"]}</b>',
             f'{INFO["department"]}<br/>{INFO["institute"]}', INFO['month']]:
    story.append(Paragraph(line, ParagraphStyle('c', fontName='Body', fontSize=13, leading=19, alignment=TA_CENTER)))
    story.append(Spacer(1, 0.9 * cm))
story.append(NextPageTemplate('body'))

H1u('Abstract')
P(f'Full waveform inversion (FWI) estimates subsurface velocity models by fitting simulated seismograms to recorded data. '
  f'With the conventional sample-by-sample L2 misfit it suffers from <i>cycle skipping</i>: when the starting model '
  f'predicts arrivals more than half a period away from the observed ones, the optimisation converges to a wrong model. '
  f'Alfarhan et al. (2026) proposed to compare seismograms in the feature space of a frozen, self-supervised seismic '
  f'foundation model (SeisLM), whose features vary smoothly with time shifts. This project (i) reimplements that '
  f'method from scratch in PyTorch with a GPU wave-equation solver, (ii) reproduces its 1-D and 2-D experiments, '
  f'(iii) identifies three points the method leaves open and proposes one extension for each, and (iv) tests all '
  f'methods on two salt models, following the set-up of Zhao et al. (2022).')
P(f'The reproduction confirms the central claim: from a laterally invariant starting model of the 2-D Overthrust model, '
  f'L2 FWI ends at a relative velocity error of {f3(G["ot_l2"])} (worse than the start, 0.172), while the feature '
  f'misfit reaches {f3(G["ot_seislm"])} (paper: about 0.097). The shift tolerance comes from pretraining: an encoder '
  f'with random weights behaves like L2. Our extensions are frequency continuation of the feature misfit (N1), a '
  f'multi-layer feature misfit (N2), a gradual feature-to-L2 transition in the second stage (N4) and an adaptive end '
  f'of the first stage (N5). In a new 1-D inversion test with 200 random starts, frequency continuation recovers every '
  f'start that is up to four periods off, against {pc(od("clean_R4", "seislm"))} for the original method. In 2-D, the '
  f'combination N1+N2+N4 lowers the Marmousi error from {f3(G["marm_seislm"])} to {f3(G["marm_r2_n124"])}, a gain that '
  f'holds from three starting models, while the Overthrust gains are not consistent. On the SEAM and BP 2004 salt models '
  f'(30 inversions), one of the extensions is best in all six model/start combinations, with clear gains in two '
  f'(BP 2004 smoothed start: {f3(SALT[("bp2004", "smooth", "n124")][1])} vs {f3(SALT[("bp2004", "smooth", "seislm")][1])}; '
  f'SEAM 1-D start: {f3(SALT[("seam", "lin", "n5")][1])} vs {f3(SALT[("seam", "lin", "seislm")][1])}). From a constant '
  f'starting model no method recovers the salt.')
P('<b>Keywords:</b> full waveform inversion, cycle skipping, foundation model, SeisLM, misfit function, frequency '
  'continuation, salt model.', 'bodyl')

story.append(PageBreak())
story.append(Paragraph('Contents', ss['h1']))
toc = TableOfContents(); toc.levelStyles = [ss['toc0'], ss['toc1']]; toc.dotsMinLevel = 0
story.append(toc)

# ============================================================================= 1 Introduction
H1('Introduction')
H2('Motivation')
P('Seismic imaging is the main tool for mapping the subsurface for energy exploration, carbon storage, geothermal '
  'projects and earthquake studies. Sources at the surface emit waves; receivers record the waves reflected and '
  'refracted by rock boundaries (Figure 1). The quantity that controls how waves travel is the <b>velocity model</b>, '
  'the wave speed at every point of the subsurface. Recovering it from the recordings is an inverse problem.')
fig(EF / 'survey.png', 'A seismic survey over the Marmousi model: sources (stars) and receivers (triangles) at the '
    'surface; colour is the true P-wave velocity.', label='survey')
P('Full waveform inversion (FWI; Tarantola, 1984; Virieux &amp; Operto, 2009) is the most accurate way to build a '
  'velocity model: it simulates the full wavefield for a trial model, compares the simulated and recorded seismograms '
  'and updates the model with gradients of the misfit. Its weakness is its dependence on the starting model. If the '
  'starting model is too far from the truth, the misfit has many local minima and the optimisation stalls in a wrong '
  'model. Building a good starting model is laborious and is often the bottleneck in practice.')
H2('The paper studied')
P('Alfarhan, Ravasi, Chen, Turkiyyah and Keyes (2026) proposed <i>Foundation Model-Assisted Full Waveform Inversion</i>: '
  'instead of the sample-by-sample L2 misfit, the simulated and recorded seismograms are compared through the features '
  'of a frozen seismic foundation model, SeisLM (Liu et al., 2024). Because those features change smoothly when a '
  'waveform is shifted in time, the misfit keeps pointing towards the correct model from further away, and FWI '
  'becomes less sensitive to the starting model.')
H2('Objectives')
bullets(['Understand the method and the reason it works, and reproduce its main 1-D and 2-D results with an independent '
         'implementation.',
         'Identify points the method leaves open and propose extensions that address them.',
         'Compare all methods fairly (same code, data, starting models and iteration budget) in 1-D, in 2-D, and on '
         'harder salt models, and report where the extensions help and where they do not.'])
H2('Contributions')
bullets(['An independent PyTorch implementation of the method with a GPU wave-equation solver, verified with '
         'finite-difference gradient checks.',
         'A reproduction of the paper\'s 1-D misfit tests and 2-D Marmousi and Overthrust inversions.',
         'Four extensions (N1 frequency continuation, N2 multi-layer features, N4 gradual stage 2, N5 adaptive switch), '
         'a control experiment and a new 1-D inversion test that can separate methods.',
         'A salt-model study on SEAM and BP 2004 (30 inversions) with figures following Zhao et al. (2022), including '
         'shot-gather residuals.'])
H2('Organisation of the report')
P('Chapter 2 introduces FWI, cycle skipping and foundation models. Chapter 3 describes the method of the paper and '
  'Chapter 4 our implementation. Chapter 5 reproduces the paper\'s results. Chapter 6 presents our extensions, and '
  'Chapter 7 the results in 1-D, 2-D and on salt models. Chapter 8 discusses the findings and their limitations, and '
  'Chapter 9 concludes. The appendices list the experiment settings, the computational cost and the code.')

# ============================================================================= 2 Background
H1('Background')
H2('Seismic data')
P('A <b>trace</b> is the recording of one receiver for one source; all traces of one source form a <b>shot gather</b> '
  '(Figure 2). The first energy reaching each receiver, the <b>early arrivals</b>, consists of direct and refracted '
  'waves that carry information on the smooth velocity trend; later arrivals are mostly reflections. The source pulse '
  'is a Ricker wavelet with dominant frequency f<sub>0</sub>; its period 1/f<sub>0</sub> sets the time scale that '
  'matters for cycle skipping (Figure 3).')
fig(EF / 'traces_gather.png', 'A trace (left) and a shot gather (right, schematic). Amber: early arrivals; teal: a '
    'reflection.', label='gather')
fig(EF / 'periods.png', 'Ricker wavelets used in this project: 3 Hz (1-D tests), 5 Hz (Overthrust), 7 Hz (Marmousi). '
    'One period is 333, 200 and 143 ms.', width=0.85, label='periods')
H2('Full waveform inversion')
P('In the constant-density acoustic approximation used throughout this work, the pressure field u<sub>s</sub> of '
  'source s obeys the wave equation')
eq('wave', 'wave')
P('with velocity v(<b>x</b>) and source wavelet w(t). Sampling u<sub>s</sub> at the receivers gives the simulated '
  'data d(m) of model m. FWI minimises a misfit between d(m) and the observed data d<sup>obs</sup>; the standard '
  'choice is the L2 misfit')
eq('l2', 'l2')
P('Its gradient is obtained with the adjoint-state method (Plessix, 2006): an adjoint wavefield λ<sub>s</sub> is '
  'propagated backwards in time with the data derivative ∂J/∂d as source (the <b>adjoint source</b>), and')
eq('grad', 'grad')
P('so one gradient costs about two wave simulations per source. The model is then updated with a quasi-Newton '
  'method; we use L-BFGS-B (Byrd et al., 1995), which also enforces velocity bounds. Figure 4 summarises the loop.')
fig(EF / 'fwi_loop.png', 'The FWI loop: simulate, compare, compute the gradient with an adjoint simulation, update.',
    width=0.9, label='loop')
H2('Cycle skipping')
P('Because the L2 misfit compares samples, a simulated arrival that is late by more than half a period is pulled '
  'towards the wrong cycle of the observed waveform (Figure 5). The misfit as a function of the time shift has false '
  'valleys beyond ±½ period; the set of starting models from which descent reaches the truth, the <b>basin of '
  'attraction</b>, is narrow. Remedies include multiscale (frequency-continuation) FWI, which inverts low frequencies '
  'first (Bunks et al., 1995), and alternative misfits such as optimal-transport distances (Engquist &amp; Froese, '
  '2014; Métivier et al., 2016). Zhao et al. (2022) instead use a hybrid global-local optimiser.')
fig(EF / 'cycle_skip.png', 'Cycle skipping. Left: a shift below half a period is corrected by L2. Middle: beyond half '
    'a period L2 pushes the waveform the wrong way. Right: L2 misfit against shift, with false valleys.', label='cycle')
H2('Seismic foundation models')
P('A foundation model is a large network trained once on unlabelled data and reused for many tasks. SeisLM (Liu et '
  'al., 2024) follows the wav2vec 2.0 design (Baevski et al., 2020): two strided convolution layers, a projection to '
  '240 channels and six transformer blocks, pretrained by self-supervised masked prediction on three-component '
  'earthquake seismograms. Comparing signals through a pretrained network\'s features is known in computer vision as '
  'a perceptual loss (Johnson et al., 2016).')

# ============================================================================= 3 The paper
H1('The Method of Alfarhan et al. (2026)')
H2('Feature-space misfit')
P('Each trace is standardised and copied into the three input channels that SeisLM expects,')
eq('norm', 'norm')
P('passed through the frozen encoder F, and compared at the output of transformer block k = 6:')
eq('feat', 'feat')
P('The encoder is never trained. Its derivative only enters through the chain rule, which turns the feature residual '
  'into an adjoint source for the usual wave-equation adjoint,')
eq('adj', 'adj')
P('so the wave simulation and the model update of FWI are unchanged (Figure 6).')
fig(EF / 'architecture.png', 'Architecture of the feature misfit. Top: one trace through the frozen SeisLM-base '
    'encoder (T = number of samples). Bottom: misfit and gradient.', label='arch')
H2('Why each design choice')
table([['Choice', 'Reason'],
       ['Frozen pretrained encoder', 'No training data or labels needed; features already encode seismic waveforms.'],
       ['Standardisation and 3 channels', 'Match the form of the pretraining data (standardised Z, N, E records).'],
       ['Last block (k = 6)', 'Deeper blocks tolerate the largest time shifts (Section 5.1).'],
       ['Two stages', 'Stage 1 (100 iterations): feature misfit on early arrivals, for the smooth background without '
                      'cycle skipping. Stage 2 (100 iterations): L2 on the full data, for resolution.']],
      [0.3, 0.7], 'Design choices of the method and their purpose.', bold_first_col=True)
P('The paper also tests a hybrid misfit that slides from the feature misfit to L2 during stage 1,')
eq('hyb', 'hyb')
H2('Experiments and claims of the paper')
bullets(['1-D: two-event misfit maps show one broad basin for the pretrained features, narrow valleys for L2 and for '
         'a random-weight encoder; deeper blocks tolerate larger shifts.',
         '2-D Marmousi: L2 worsens the model in stage 1 while the feature misfit improves it (final about 0.08).',
         '2-D Overthrust from a 1-D starting model: L2 cycle-skips (about 0.21), the feature misfit succeeds (about '
         '0.097), the hybrid is worse (about 0.135).',
         'A 3-D Overthrust example (not reproduced here).'])

# ============================================================================= 4 Implementation
H1('Implementation')
H2('Software and hardware')
P('Everything was written from scratch in Python. Wave propagation and its adjoint use Deepwave (Richardson, 2023), a '
  'GPU finite-difference solver for PyTorch (Paszke et al., 2019) with eighth-order spatial accuracy and absorbing '
  'boundaries (PML) on all sides. The SeisLM-base encoder is loaded with its published weights and frozen; automatic '
  'differentiation provides the adjoint source of Eq. (6). The model update uses SciPy\'s L-BFGS-B with velocity '
  'bounds and a fixed water layer. Runs were executed as batch jobs on the institute GPU cluster (NVIDIA RTX 6000 Ada), '
  'several inversions sharing one GPU.')
H2('Numerical set-up')
table([['', 'Marmousi', '2-D Overthrust', 'SEAM / BP 2004 (Ch. 7)'],
       ['Grid', '221 × 601, 15 m', '207 × 501, 25 m', '201 / 214 × 587, 37.5 m'],
       ['Sources / receivers', '30 / 300', '30 / 501', '40 / 294'],
       ['Wavelet, record', '7 Hz Ricker, 4.1 s', '5 Hz Ricker, 4.0 s', '4 Hz Ricker, 8.0 s'],
       ['Time step', '1.0 ms', '1.5 ms', '3.0 ms'],
       ['Starting model', 'smoothed true model', '1-D linear gradient', 'smoothed / 1-D gradient / constant'],
       ['Starting error', '0.141', '0.172', 'see Table 6'],
       ['Velocity bounds', '1.4-5.6 km/s', '1.4-6.5 km/s', '1.4-5.1 km/s']],
      [0.22, 0.24, 0.24, 0.3], 'Experiment settings. Time steps are below the stability limit of the solver.',
      bold_first_col=True, label='setup')
H2('Implementation details')
bullets(['<b>Early-arrival mask (stage 1).</b> The first arrival of every trace is picked where the observed amplitude '
         'first exceeds 1 % of the trace maximum; the mask keeps 3 periods after it with a 1-period cosine taper. The '
         'same mask is applied to simulated and observed data.',
         '<b>Scaling.</b> Data are scaled by 1/max|d<sup>obs</sup>|; standardisation uses ε = 10<sup>-3</sup> so traces '
         'without arrivals do not amplify numerical noise.',
         '<b>Normalisation.</b> Each misfit term is divided by its value at the start of the stage, so all objectives '
         'start at 1 and hybrid weights are meaningful.',
         '<b>Efficiency.</b> Observed features are computed once per stage and cached; the encoder runs in bfloat16.',
         '<b>Error measure.</b> Results are reported as the RMS relative velocity error below the water layer, '
         + 'shown in the next equation (lower is better).'])
eq('rms', 'rms')
H2('Gradient verification')
P('The adjoint gradient was compared with a central finite difference along a smooth random direction δm,')
eq('fd', 'fd')
P('For the L2 misfit ρ = 1.0001 (Marmousi) and 1.0004 (Overthrust). For the feature misfit the single-precision check '
  'is noisy because large steps leave the linear range and small steps reach round-off; repeated in double precision it '
  'gives ρ = 0.999 (Marmousi) and 1.008 (Overthrust) at the smallest step, confirming the gradient through the encoder.')
H2('Fair comparison')
P('All methods in every comparison use the same code, data, starting model, early-arrival mask and budget of 100 + 100 '
  'L-BFGS iterations. The observed data are simulated with the same solver and grid as the inversion; this is the '
  'standard set-up of the paper and isolates the effect of the misfit, but it is an idealisation (Section 8.3).')

# ============================================================================= 5 Reproduction
H1('Reproduction of the Paper\'s Results')
H2('1-D misfit landscapes')
P('As in the paper, a trace with two 3 Hz Ricker pulses at 4 s and 8 s (100 Hz sampling) is compared with copies in '
  'which each pulse is shifted independently by up to ±2.5 periods (Figure 7). Figure 8 shows the misfit for every '
  'pair of shifts.')
fig(DF / 'oned_traces.png', 'The 1-D test trace (black) and shifted copies.', label='oned_traces')
fig(DF / 'fig3_row.png', 'Misfit landscapes (each normalised by its maximum; the truth is the centre). L2 shows a '
    'narrow cross with false dips; pretrained SeisLM one smooth basin; the same network with random weights resembles L2.',
    label='fig3')
P(f'A cut through the maps (Figure 9, left) measures how far the misfit keeps rising with the shift, i.e. how far its '
  f'gradient still points to the truth: about {RNG["l2"]:.2f} period for L2, {RNG["random"]:.2f} for random weights and '
  f'the whole tested range ({RNG["seislm"]:.1f} periods) for the pretrained encoder. The layer-wise test on a rigidly '
  f'shifted Marmousi gather (Figure 10) shows that deeper pretrained blocks tolerate larger shifts, which '
  f'justifies the use of the last block; with random weights every layer behaves like L2. Both findings reproduce the '
  f'paper.')
fig(DF / 'oned_cut.png', 'Cut through the landscapes with one event fixed. The shaded band is ±½ period.', width=0.62,
    label='cut')
fig(DF / 'fig4_two.png', 'Layer-wise distance under a rigid shift of a Marmousi gather (conv/proj = after the '
    'convolutional front-end, block k = after transformer block k).', width=0.62, label='fig4')
H2('Marmousi')
P(f'From the smoothed starting model (error 0.141), stage 1 with L2 moves away from the truth (error '
  f'{f3(S1["marm_l2"])}), while the feature misfit and the hybrid move towards it (Figure 11). After the common L2 stage '
  f'the final errors are {f3(G["marm_l2"])} (L2), {f3(G["marm_seislm"])} (SeisLM) and {f3(G["marm_hybrid"])} (hybrid).')
fig(DF / 'marm_err.png', 'Marmousi: RMS relative error against iteration (dashed line: start of stage 2).', width=0.62,
    label='marm_err')
fig(DF / 'marm_models3.png', 'Marmousi: true, starting and final models.', label='marm_models')
H2('2-D Overthrust')
P(f'The Overthrust starting model only increases linearly with depth, the hardest 2-D case of the paper. L2 fails: its '
  f'error rises in stage 1 and ends at {f3(G["ot_l2"])}, worse than the start (0.172). With the feature misfit the '
  f'error falls to {f3(S1["ot_seislm"])} after stage 1 and {f3(G["ot_seislm"])} at the end; the thrust sheets and the '
  f'fast basement appear (Figures 13-15). The first-iteration gradients (Figure 15) show the difference: the L2 '
  f'gradient is dominated by shallow, oscillating updates, while the feature gradient also contains a coherent deeper '
  f'update.')
fig(DF / 'ot_err.png', 'Overthrust: RMS relative error against iteration.', width=0.62, label='ot_err')
fig(DF / 'ot_models3.png', 'Overthrust: true, starting and final models.', label='ot_models')
fig(FG / 'ot_first_gradients.png', 'Overthrust: first-iteration gradients of the L2 and the feature misfit '
    '(normalised; colour clipped).', width=0.8, label='ot_grad')
H2('Summary of the reproduction')
table([['Result', 'Paper', 'This work', 'Verdict'],
       ['1-D: feature basin wider than L2; random weights do not help', 'yes', 'yes', 'reproduced'],
       ['1-D: deeper blocks tolerate larger shifts', 'yes', 'yes', 'reproduced'],
       ['Marmousi: L2 error rises in stage 1', '0.14 → ≈0.155', f'0.141 → {f3(S1["marm_l2"])}', 'reproduced'],
       ['Marmousi: SeisLM / hybrid final', '≈0.08 / ≈0.08', f'{f3(G["marm_seislm"])} / {f3(G["marm_hybrid"])}', 'same trend, higher'],
       ['Overthrust: L2 final', '≈0.21', f3(G['ot_l2']), 'reproduced'],
       ['Overthrust: SeisLM final', '≈0.097', f3(G['ot_seislm']), 'reproduced (better)'],
       ['Overthrust: hybrid clearly worse than SeisLM', '≈0.135', f3(G['ot_hybrid']), 'not reproduced']],
      [0.45, 0.17, 0.16, 0.22], 'Reproduction of the paper\'s results (paper values read from its figures).',
      fills={(1, 3): GREEN, (2, 3): GREEN, (3, 3): GREEN, (4, 3): SAND, (5, 3): GREEN, (6, 3): GREEN, (7, 3): RED},
      label='repro')
P('The central claim is reproduced. Two differences remain: our Marmousi errors are higher than the paper\'s (about '
  '0.097 against 0.08), and our hybrid is only slightly worse than the pure feature misfit instead of clearly worse. '
  'Both probably come from implementation details that the paper does not fully specify (solver, early-arrival mask, '
  'exact starting model).')

# ============================================================================= 6 Extensions
H1('Proposed Extensions')
H2('Open points of the method')
bullets(['<b>The basin is wider but finite</b>, and the paper\'s 1-D test only maps the misfit without inverting, so it '
         'cannot say how often the method recovers the answer.',
         '<b>Stage 2 switches abruptly to pure L2</b>, the misfit that cycle-skips.',
         '<b>The length of stage 1 is fixed by hand</b> at 100 iterations for every dataset.'])
H2('N1: frequency continuation of the feature misfit')
P('Stage 1 is split into three parts of 34, 33 and 33 iterations in which simulated and observed data are low-pass '
  'filtered with a zero-phase Butterworth-magnitude filter')
eq('lp', 'lp')
P('Low frequencies have longer periods, so the same timing error is a smaller fraction of a period (Figure 16). '
  'Frequency continuation is classic for L2 (Bunks et al., 1995); the new element is to stack it on the shift tolerance '
  'of the feature misfit. A <b>control</b> run applies the same schedule to L2, to show which ingredient causes a gain.')
fig(EF / 'freq_cont.png', 'Idea of N1. Left: a trace and low-passed versions. Right: L2 misfit against shift for full-band '
    'and low-passed data.', label='fc')
H2('N2: multi-layer features')
P('The misfit combines blocks 4, 5 and 6, each normalised at the start of the stage, so that the deepest block provides '
  'shift tolerance and shallower blocks finer timing:')
eq('ml', 'ml')
H2('N4: gradual stage 2')
P('Instead of switching to L2, stage 2 starts with the feature misfit on the full data and ramps to L2 over 50 '
  'iterations (j counts the stage-2 iterations):')
eq('n4', 'n4')
H2('N5: adaptive switch')
P('Stage 1 ends when its normalised misfit has stopped improving, i.e. at the first iteration n with')
eq('n5', 'n5')
P('stage 2 then receives the rest of the 200-iteration budget. The combination <b>N1+N2+N4</b> uses all three of N1, '
  'N2 and N4. Figure 17 shows the schedules.')
fig(EF / 'schedules.png', 'What each method does during the 200 iterations (teal: feature misfit, lighter = low-passed '
    'data; navy: L2; purple: gradual feature-to-L2 mix).', width=0.92, label='sched')

# ============================================================================= 7 Results
H1('Results')
H2('1-D inversion test')
P('The paper\'s 1-D maps cannot separate the feature-based variants, which all show a single basin. We therefore built a '
  'test that inverts: one 30 s trace with three 3 Hz pulses (at 4, 9 and 14 s, amplitudes 1, −0.7 and 0.5); the '
  'unknowns are the three arrival times. Every method starts from the same 200 random guesses, displaced by up to ±2.5 '
  'or ±4 periods, and uses the same two-stage schedule (Adam, 100 + 100 steps). A start is a success if all three times '
  'end within a quarter period (83 ms).')
keys = [('l2', 'L2'), ('seislm', 'SeisLM (paper)'), ('hybrid', 'Hybrid (paper)'), ('n1', 'N1'), ('n2', 'N2'),
        ('n4', 'N4'), ('n5', 'N5'), ('n124', 'N1+N2+N4'), ('n1l2', 'Control: N1 with L2')]
rows = [['Method', 'Success, ±2.5 periods', 'Success, ±4 periods', 'Median error, ±4 (ms)', '90th pct., ±4 (ms)']]
fills = {}
for i, (k, lab) in enumerate(keys, start=1):
    rows.append([lab, pc(od('clean_R2.5', k)), pc(od('clean_R4', k)), f'{od("clean_R4", k, "median_ms"):.0f}',
                 f'{od("clean_R4", k, "p90_ms"):.0f}'])
    for j, c in [(1, 'clean_R2.5'), (2, 'clean_R4')]:
        if od(c, k) >= 0.99:
            fills[(i, j)] = GREEN
table(rows, [0.28, 0.18, 0.18, 0.18, 0.18], '1-D inversion test: share of 200 starts recovered and timing error (worst '
      'of the three times per start) for starts up to ±4 periods off.', fills=fills, bold_first_col=True, label='oned')
fig(EF / 'oned_results.png', 'Success rate per method for starts up to ±2.5 periods (grey) and ±4 periods (teal).',
    label='oned_fig')
P(f'From starts up to 4 periods off the paper\'s method recovers {pc(od("clean_R4", "seislm"))} of the starts, and one '
  f'start in ten ends {od("clean_R4", "seislm", "p90_ms"):.0f} ms or more off. N1 and N1+N2+N4 recover every start '
  f'exactly. The control reaches only {pc(od("clean_R4", "n1l2"))}: neither low frequencies nor the foundation-model '
  f'misfit alone removes cycle skipping, their combination does. N2, N4 and N5 behave like the original method here, '
  f'as expected for changes aimed at the 2-D workflow. With strong noise (15 % of the peak amplitude) all methods fail; '
  f'the combination is the most robust ({pc(od("noisy_R2.5", "n124"))}).')

H2('2-D inversions')
m2 = [('l2', 'L2'), ('seislm', 'SeisLM (paper)'), ('r2_n1', 'N1'), ('r2_n2', 'N2'), ('r2_n4', 'N4'), ('r2_n5', 'N5'),
      ('r2_n124', 'N1+N2+N4'), ('r2_n1l2', 'Control: N1 with L2')]
rows = [['Method', 'Marmousi', 'Δ', 'Overthrust', 'Δ']]
fills = {}
for i, (k, lab) in enumerate(m2, start=1):
    r = [lab]
    for j, c in enumerate(['marm', 'ot']):
        v = G[f'{c}_{k}']; dv = round(v - G[f'{c}_seislm'], 3)
        r += [f3(v), '—' if k == 'seislm' else f'{dv:+.3f}']
        if k != 'seislm':
            fills[(i, 2 + 2 * j)] = GREEN if dv <= -0.003 else (RED if dv >= 0.003 else SAND)
    rows.append(r)
table(rows, [0.32, 0.17, 0.17, 0.17, 0.17], '2-D final errors and difference Δ from the paper\'s method (negative is '
      'better; green ≥ 0.003 better, amber within ±0.002, red ≥ 0.003 worse).', fills=fills, bold_first_col=True,
      label='r2')
fig(FIG_CURVES_R2, 'Error against iteration for the 2-D extensions (dashed line: start of stage 2).', label='curves_r2')
P(f'On Marmousi, N1 and N1+N2+N4 reach {f3(G["marm_r2_n124"])} against {f3(G["marm_seislm"])}; frequency continuation '
  f'also helps plain L2 ({f3(G["marm_r2_n1l2"])}) because Marmousi starts from a good model. On Overthrust N4 gives the '
  f'lowest single-run error ({f3(G["ot_r2_n4"])} against {f3(G["ot_seislm"])}), N1 alone ({f3(G["ot_r2_n1"])}) and N2 '
  f'({f3(G["ot_r2_n2"])}) fail, and the control fails ({f3(G["ot_r2_n1l2"])}), so on the harder model the feature misfit '
  f'is essential. N5 ended stage 1 after {n5_switch("marm")} (Marmousi) and {n5_switch("ot")} (Overthrust) iterations '
  f'instead of 100 at similar accuracy.')
fig(FIG_MARM_R2, 'Marmousi final models of the paper\'s method and the extensions.', label='marm_r2')
fig(DF / 'ot_models_r2.png', 'Overthrust final models of the paper\'s method and the best extensions.', width=0.85,
    label='ot_r2')
H3('Repeats from perturbed starting models')
P('Because each 2-D number comes from one run, the paper\'s method, N5 and N1+N2+N4 were repeated from two perturbed '
  'starting models (a smooth random 3 % perturbation of the starting velocities).')
fig(FIG_REP, 'Final errors from the original and two perturbed starting models.', label='rep')
P(f'On Marmousi N1+N2+N4 is better than the paper\'s method from all three starts '
  f'({f3(G["marm_r2_n124"])}/{f3(G["marm_rep_n124_s1"])}/{f3(G["marm_rep_n124_s2"])} against '
  f'{f3(G["marm_seislm"])}/{f3(G["marm_rep_seislm_s1"])}/{f3(G["marm_rep_seislm_s2"])}), so that gain is consistent. On '
  f'Overthrust it is not: from the perturbed starts N1+N2+N4 is worse ({f3(G["ot_rep_n124_s1"])} and '
  f'{f3(G["ot_rep_n124_s2"])} against {f3(G["ot_rep_seislm_s1"])} and {f3(G["ot_rep_seislm_s2"])}), and N5 is mixed. '
  f'N4 was not repeated. We therefore claim an improvement on Marmousi only.')

H2('Salt models')
P('Salt is fast (about 4.5 km/s) and has sharp, irregular boundaries; waves bend around it, which makes cycle skipping '
  'likely. Zhao et al. (2022) show that standard FWI fails on such models from poor starting models. We followed their '
  'set-up with the SEAM Phase I salt model (Fehler &amp; Keliher, 2011), which they use, and the 2004 BP benchmark '
  '(Billette &amp; Brandsberg-Dahl, 2005; its Western Gulf of Mexico part), which replaces their Gulf of Mexico model '
  'because that model is not publicly available.')
bullets(['22 km sections around the salt (SEAM: x = 4-26 km, z = 0-7.5 km; BP 2004: x = 0-22 km, z = 0-8 km) resampled '
         'to 37.5 m; the water column is fixed cell by cell because the sea floor varies along the line.',
         '4 Hz Ricker source, 40 sources, 294 receivers, 8 s records (Table 2).',
         'Starting models: the true model smoothed with a Gaussian of σ = 0.375 km and a constant velocity below the sea '
         'floor (1.6 km/s SEAM, 1.7 km/s BP), both as in Zhao et al., and a 1-D gradient below the sea floor.',
         'Five methods from each start: 30 inversions of 200 iterations, with model snapshots every 10 iterations and '
         'shot gathers saved for residual plots.'])
fig(DF / 'salt_models.png', 'Salt models: true and starting models (top SEAM, bottom BP 2004); the starting error is '
    'shown in each panel.', label='salt_models')
rows = [['Model', 'Start (error)'] + [l for _, l in SM]]
fills = {}
for i, (c, cn, st, sn) in enumerate([(c, cn, st, sn) for c, cn in [('seam', 'SEAM'), ('bp2004', 'BP 2004')]
                                     for st, sn in [('const', 'Constant'), ('lin', '1-D gradient'), ('smooth', 'Smoothed')]], start=1):
    vals = [SALT[(c, st, m)][1] for m, _ in SM]; s0 = SALT[(c, st, 'l2')][0]; b = int(np.argmin(vals))
    rows.append([cn, f'{sn} ({s0:.3f})'] + [f'<b>{v:.3f}</b>' if j == b else f'{v:.3f}' for j, v in enumerate(vals)])
    fills[(i, 2 + b)] = GREEN
    for j, v in enumerate(vals):
        if v > s0 and j != b:
            fills[(i, 2 + j)] = RED
table(rows, [0.13, 0.21, 0.12, 0.16, 0.12, 0.12, 0.14], 'Salt models: final RMS relative error (green: best in the row; '
      'red: ended worse than the starting model).', fills=fills, bold_first_col=True, label='salt')
fig(ROOT / 'outputs/salt_summary.png', 'Salt models: final error of each method (dashed: starting error).',
    label='salt_bars')
P(f'The paper\'s claim carries over to salt: the feature misfit beats L2 in five of six cases. On SEAM from the 1-D '
  f'start L2 ends worse than it started ({f3(SALT[("seam", "lin", "l2")][1])} from {f3(SALT[("seam", "lin", "l2")][0])}) '
  f'while the feature misfit improves ({f3(SALT[("seam", "lin", "seislm")][1])}). One of the extensions is best in all '
  f'six cases. Two gains are clear: from the smoothed start on BP 2004, N1+N2+N4 reaches '
  f'{f3(SALT[("bp2004", "smooth", "n124")][1])} against {f3(SALT[("bp2004", "smooth", "seislm")][1])}, and from the 1-D '
  f'start on SEAM, N5 reaches {f3(SALT[("seam", "lin", "n5")][1])} against {f3(SALT[("seam", "lin", "seislm")][1])}. '
  f'The other four differences are 0.002 or less, which we regard as ties for single runs.')
fig(ROOT / 'outputs/figures_seam/finals_smooth.png', 'SEAM, smoothed start: final models of all methods.', width=0.9,
    label='seam_smooth')
fig(ROOT / 'outputs/figures_seam/finals_lin.png', 'SEAM, 1-D gradient start: final models of all methods.', width=0.9,
    label='seam_lin')
fig(ROOT / 'outputs/figures_bp2004/finals_smooth.png', 'BP 2004, smoothed start: final models of all methods.', width=0.9,
    label='bp_smooth')
fig(ROOT / 'outputs/figures_bp2004/profiles_smooth.png', 'BP 2004, smoothed start: vertical velocity profiles of the '
    'final models against the true model.', label='bp_prof')
fig(ROOT / 'outputs/figures_seam/snaps_seam_lin_n5.png', 'SEAM, 1-D gradient start, N5: model snapshots during the '
    'inversion.', width=0.9, label='snaps')
P('Following Zhao et al., we also compared observed and simulated shot gathers. The residual (observed minus '
  'simulated) shrinks where the model is right; Figure 30 shows it at the start and at the end for three shots.')
fig(ROOT / 'outputs/figures_bp2004/gathers_bp2004_smooth_n124.png', 'BP 2004, smoothed start, N1+N2+N4: observed, '
    'simulated and residual shot gathers at the start and the end (red: residual norm relative to the data).',
    label='gathers')
fig(ROOT / 'outputs/figures_seam/gathers_seam_const_l2.png', 'SEAM, constant start, L2: the residual shrinks strongly '
    '(data fit improves) while the model stays far from the truth (error 0.487).', label='gathers_l2')
P(f'The limits are equally clear. From the constant start no method recovers the salt body: all errors stay between '
  f'0.47 and 0.49 although the data residual drops substantially (Figure 31), the classic sign of a model that fits the '
  f'data with the wrong structure. On BP 2004 from the 1-D start every method, including ours, ends worse than it '
  f'started; N4 fails least ({f3(SALT[("bp2004", "lin", "n4")][1])}).')

# ============================================================================= 8 Discussion
H1('Discussion')
H2('What the foundation-model misfit contributes')
P('Across all tests the feature misfit widens the basin of attraction relative to L2: in 1-D it keeps a usable gradient '
  'over the whole tested range of shifts, in 2-D it avoids the cycle skipping of L2 on Overthrust, and on salt it beats '
  'L2 in five of six cases. The random-weight ablation shows that this comes from pretraining, not from the network '
  'architecture.')
H2('What the extensions contribute')
P('Frequency continuation is the most effective idea. Its clearest effect is in 1-D, where combined with the feature '
  'misfit it removes cycle skipping for starts up to four periods off, while the control shows that the same schedule '
  'with L2 does not. In 2-D the gains are smaller: consistent on Marmousi from three starting models, not consistent on '
  'Overthrust, and clear in two of six salt cases. The adaptive switch (N5) removes a hand-tuned parameter at similar or '
  'better accuracy and gave the best result from the medium (1-D gradient) start on SEAM. The multi-layer misfit (N2) '
  'did not help on its own but is part of the best combination.')
H2('Limitations')
bullets(['<b>Single runs.</b> Except for the repeats of Section 7.2, every setting was run once. Differences of about '
         '0.002 are within run-to-run variation, and the Overthrust repeats show that single-run gains can disappear.',
         '<b>Synthetic data and inverse crime.</b> Observed data were simulated with the same acoustic solver and grid as '
         'the inversion, without noise; real data contain noise, elastic effects, attenuation and source uncertainty.',
         '<b>Noise.</b> In the 1-D test all methods fail at 15 % noise.',
         '<b>Marmousi gap.</b> Our Marmousi errors (about 0.097) do not reach the paper\'s (about 0.08); a side-by-side '
         'comparison with the authors\' code is needed to locate the difference.',
         '<b>Poor starting models on salt.</b> From a constant velocity no method recovers the salt; local optimisation '
         'with any of these misfits remains dependent on the starting model, which is the regime where the global-local '
         'approach of Zhao et al. (2022) targets.',
         '<b>Scope.</b> The paper\'s 3-D experiment was not reproduced, and no migrated (RTM) images were produced.'])
H2('Relation to Zhao et al. (2022)')
P('Zhao et al. attack the same starting-model problem by changing the optimiser (very fast simulated annealing with '
  'gradient information) rather than the misfit, at the cost of thousands of iterations. Our results show that a better '
  'misfit plus frequency continuation improves local FWI from reasonable starts within 200 iterations, but does not '
  'replace a global strategy from uninformative starts. The two approaches are complementary: a shift-tolerant misfit '
  'could be used inside a global-local optimiser, as Zhao et al. themselves suggest for optimal-transport misfits.')

# ============================================================================= 9 Conclusions
H1('Conclusions and Future Work')
H2('Conclusions')
bullets([f'The foundation-model misfit of Alfarhan et al. (2026) was reimplemented and its central claim reproduced: '
         f'on Overthrust from a 1-D start, L2 ends at {f3(G["ot_l2"])} while the feature misfit reaches '
         f'{f3(G["ot_seislm"])}; its shift tolerance comes from pretraining.',
         'Three open points were identified (finite basin, abrupt switch to L2, hand-tuned stage length) and four '
         'extensions proposed.',
         f'Frequency continuation of the feature misfit recovers every start up to four periods off in a 1-D inversion '
         f'test, against {pc(od("clean_R4", "seislm"))} for the original method.',
         f'In 2-D, N1+N2+N4 lowers the Marmousi error from {f3(G["marm_seislm"])} to {f3(G["marm_r2_n124"])}, a gain that '
         f'holds from three starting models; no consistent gain was found on Overthrust.',
         'On salt models one of the extensions is best in all six cases, with clear gains in two; from a constant start no '
         'method recovers the salt.'])
H2('Future work')
bullets(['Repeat the salt-model comparisons from several perturbed starting models to quantify run-to-run variation.',
         'Test robustness to noise and source-wavelet errors, and generate observed data with an independent solver.',
         'Apply the best variant to the paper\'s 3-D Overthrust example.',
         'Compare side by side with the authors\' code on Marmousi.',
         'Combine the shift-tolerant misfit with a global-local optimiser (Zhao et al., 2022) for very poor starting models.',
         'Apply the method to a real marine 2-D line with well control (e.g. the Mobil AVO Viking Graben line 12).'])

# ============================================================================= references
H1u('References')
for r in [
        'Alfarhan, M., Ravasi, M., Chen, F., Turkiyyah, G. &amp; Keyes, D. (2026). Foundation model-assisted full waveform inversion. arXiv:2608.05763.',
        'Aminzadeh, F., Brac, J. &amp; Kunz, T. (1997). 3-D Salt and Overthrust Models. SEG/EAGE 3-D Modeling Series No. 1. Society of Exploration Geophysicists.',
        'Baevski, A., Zhou, Y., Mohamed, A. &amp; Auli, M. (2020). wav2vec 2.0: A framework for self-supervised learning of speech representations. Advances in Neural Information Processing Systems 33.',
        'Billette, F. J. &amp; Brandsberg-Dahl, S. (2005). The 2004 BP velocity benchmark. 67th EAGE Conference and Exhibition, Extended Abstracts.',
        'Bunks, C., Saleck, F. M., Zaleski, S. &amp; Chavent, G. (1995). Multiscale seismic waveform inversion. Geophysics, 60(5), 1457-1473.',
        'Byrd, R. H., Lu, P., Nocedal, J. &amp; Zhu, C. (1995). A limited memory algorithm for bound constrained optimization. SIAM Journal on Scientific Computing, 16(5), 1190-1208.',
        'Engquist, B. &amp; Froese, B. D. (2014). Application of the Wasserstein metric to seismic signals. Communications in Mathematical Sciences, 12(5), 979-988.',
        'Fehler, M. &amp; Keliher, P. J. (2011). SEAM Phase 1: Challenges of Subsalt Imaging in Tertiary Basins, with Emphasis on Deepwater Gulf of Mexico. Society of Exploration Geophysicists.',
        'Johnson, J., Alahi, A. &amp; Fei-Fei, L. (2016). Perceptual losses for real-time style transfer and super-resolution. European Conference on Computer Vision (ECCV).',
        'Kingma, D. P. &amp; Ba, J. (2015). Adam: A method for stochastic optimization. International Conference on Learning Representations (ICLR).',
        'Liu, T., Münchmeyer, J., Laurenti, L., Marone, C., de Hoop, M. V. &amp; Dokmanić, I. (2024). SeisLM: a foundation model for seismic waveforms. arXiv:2410.15765.',
        'Métivier, L., Brossier, R., Mérigot, Q., Oudet, E. &amp; Virieux, J. (2016). Measuring the misfit between seismograms using an optimal transport distance: application to full waveform inversion. Geophysical Journal International, 205(1), 345-377.',
        'Paszke, A. et al. (2019). PyTorch: An imperative style, high-performance deep learning library. Advances in Neural Information Processing Systems 32.',
        'Plessix, R.-E. (2006). A review of the adjoint-state method for computing the gradient of a functional with geophysical applications. Geophysical Journal International, 167(2), 495-503.',
        'Richardson, A. (2023). Deepwave (software). Zenodo. https://github.com/ar4/deepwave',
        'Tarantola, A. (1984). Inversion of seismic reflection data in the acoustic approximation. Geophysics, 49(8), 1259-1266.',
        'Versteeg, R. (1994). The Marmousi experience: Velocity model determination on a synthetic complex data set. The Leading Edge, 13(9), 927-936.',
        'Virieux, J. &amp; Operto, S. (2009). An overview of full-waveform inversion in exploration geophysics. Geophysics, 74(6), WCC1-WCC26.',
        'Zhao, Z., Sen, M. K., Denel, B., Sun, D. &amp; Williamson, P. (2022). A hybrid optimization framework for seismic full waveform inversion. Journal of Geophysical Research: Solid Earth, 127(8), e2022JB024483.']:
    P(r, 'ref')

# ============================================================================= appendices
H1u('Appendix A. Method settings')
table([['Method', 'Command-line flags of fmfwi/invert.py'],
       ['L2 (baseline)', '--loss l2'], ['SeisLM (paper)', '--loss seislm'], ['Hybrid (paper)', '--loss hybrid'],
       ['N1', '--loss seislm --freq_cont (bands 0.5, 0.7, 1.0 × f<sub>0</sub>)'], ['Control: N1 with L2', '--loss l2 --freq_cont'],
       ['N2', '--loss seislm --layers 4,5,6'], ['N4', '--loss seislm --s2_hybrid_ramp 50'],
       ['N5', '--loss seislm --adaptive (min 30, max 150 iterations, tolerance 0.01)'],
       ['N1+N2+N4', '--loss seislm --freq_cont --layers 4,5,6 --s2_hybrid_ramp 50'],
       ['Repeats', '--init_seed 1 or 2 (3 % smooth random perturbation of the starting model)'],
       ['Salt-study figures', '--snap_every 10 --gather_shots 0.25,0.5,0.75']],
      [0.28, 0.72], 'Command-line settings of every method.', bold_first_col=True)
P('Common settings: stage 1 and stage 2 of 100 L-BFGS-B iterations each (memory 10, at most 2.5 function evaluations '
  'per iteration); objectives normalised at the start of every segment; L-BFGS restarted at every segment.')

H1u('Appendix B. Computational cost')
table([['Experiment', 'Runs', 'Typical time per run'],
       ['Marmousi / Overthrust (stage-1 feature misfit)', 'about 20', '2-3 h with 4 runs per GPU (45-65 s per evaluation)'],
       ['1-D inversion test (all methods, 3 conditions)', '1 job', 'about 1 h'],
       ['Salt models (SEAM, BP 2004)', '30', '0.5 h alone, 1-1.5 h with 4 runs per GPU (about 11 s per evaluation alone)'],
       ['L2 evaluation (salt models)', '-', 'about 0.7 s']],
      [0.4, 0.15, 0.45], 'Approximate computational cost on one NVIDIA RTX 6000 Ada GPU.', bold_first_col=True)

H1u('Appendix C. Code and reproducibility')
P('The complete code, the exact cluster job files and the prepared models are provided in the accompanying folder '
  '<i>FM_FWI_code</i> (with a README mapping every result to its script and job). Main files:', 'bodyl')
table([['File', 'Purpose'],
       ['fmfwi/core.py', 'survey, Deepwave modelling, early-arrival mask, frozen SeisLM feature extractor, settings'],
       ['fmfwi/invert.py', 'two-stage FWI driver with all losses and extensions'],
       ['fmfwi/diagnostics.py', 'paper\'s 1-D misfit maps and layer test'],
       ['fmfwi/oned_r2.py', '1-D inversion test'],
       ['fmfwi/prepare_seam.py, prepare_bp2004.py', 'salt models and starting models'],
       ['fmfwi/plots_fwi.py, salt_summary.py', 'salt-study figures and tables'],
       ['notebooks/01-05', 'executed notebooks that reload all saved results and reproduce the figures']],
      [0.38, 0.62], 'Main components of the code.', bold_first_col=True)
P('Data sources: Marmousi (Versteeg, 1994); SEG/EAGE Overthrust (Aminzadeh et al., 1997); SEAM Phase I 2-D model '
  '(SEG Advanced Modeling Corporation, CC BY 4.0); 2004 BP velocity benchmark, courtesy of BP (Billette &amp; '
  'Brandsberg-Dahl, 2005).', 'bodyl')


# ----------------------------------------------------------------------------- document


class Doc(BaseDocTemplate):
    def afterFlowable(self, f):
        if hasattr(f, '_toc'):
            lvl, txt = f._toc
            key = 'h%d' % (abs(hash(txt)) % 10**9)
            self.canv.bookmarkPage(key)
            self.canv.addOutlineEntry(txt, key, level=lvl, closed=True)
            self.notify('TOCEntry', (lvl, txt, self.page, key))


def on_body(c, d):
    c.saveState(); c.setFont('Body', 9); c.setFillColor(MUTED)
    c.drawString(2.5 * cm, 1.3 * cm, 'Foundation Model-Assisted FWI: Reproduction, Extensions and Salt-Model Tests')
    c.drawRightString(A4[0] - 2.5 * cm, 1.3 * cm, str(d.page))
    c.setStrokeColor(colors.HexColor('#D5DCE3')); c.setLineWidth(0.5); c.line(2.5 * cm, 1.65 * cm, A4[0] - 2.5 * cm, 1.65 * cm)
    c.restoreState()


doc = Doc(str(OUT), pagesize=A4, leftMargin=2.5 * cm, rightMargin=2.5 * cm, topMargin=2.2 * cm, bottomMargin=2.2 * cm,
          title='Foundation Model-Assisted FWI: Reproduction, Extensions and Salt-Model Tests', author='Nitin Nigam, Ishit Kalra')

fr = Frame(2.5 * cm, 2.2 * cm, W, A4[1] - 4.4 * cm, id='f')
doc.addPageTemplates([PageTemplate('title', [fr]), PageTemplate('body', [fr], onPage=on_body)])
doc.multiBuild(story)
print('saved', OUT, '| figures', FIGN[0], 'tables', TABN[0], 'equations', EQN[0])
print('figure numbers:', REF_F)
print('table numbers:', REF_T)
print('equation numbers:', REF_E)
