"""Two one-page individual abstracts (Nitin Nigam, Ishit Kalra). All numbers are read from the saved run results."""
import json
from pathlib import Path
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import cm
from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfbase.pdfmetrics import registerFontFamily
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, ListFlowable, ListItem

ROOT = Path(__file__).resolve().parents[1]
RUNS = ROOT / 'outputs/runs'
OUT = ROOT / 'outputs'

F_ = 'C:/Windows/Fonts/'
for n, f in [('Body', 'calibri.ttf'), ('Body-B', 'calibrib.ttf'), ('Body-I', 'calibrii.ttf'), ('Body-BI', 'calibriz.ttf'),
             ('Head', 'cambriab.ttf')]:
    pdfmetrics.registerFont(TTFont(n, F_ + f))
registerFontFamily('Body', normal='Body', bold='Body-B', italic='Body-I', boldItalic='Body-BI')
NAVY, TEAL, MUTED, PALE = (colors.HexColor(h) for h in ['#0F2A43', '#2A9D8F', '#5B6B7A', '#E8EEF4'])


# ----------------------------------------------------------------------------- data
def rows(path):
    return [json.loads(l) for l in (Path(path) / 'history.jsonl').read_text().splitlines() if l.strip()]


def fin(path):
    return [r for r in rows(path) if r['type'] == 'segment_end' and r['seg'] == 's2'][-1]['rms_rel']


def start(path):
    return [r for r in rows(path) if r['type'] == 'iter'][0]['rms_rel']


G = lambda c, k: fin(RUNS / f'{c}_{k}')
S0 = lambda c: start(RUNS / f'{c}_l2')
SALT = lambda c, st, m: fin(ROOT / f'outputs/runs_{c}' / f'{c}_{st}_{m}')
SALT0 = lambda c, st: start(ROOT / f'outputs/runs_{c}' / f'{c}_{st}_l2')
ONED = json.loads((RUNS / 'diagnostics/oned_r2.json').read_text())['results']
od = lambda k: ONED['clean_R4'][k]['success']
f3 = lambda x: f'{x:.3f}'
pc = lambda v: f'{100 * v:.1f}'.rstrip('0').rstrip('.') + ' %'
lower = lambda a, b: f'{100 * (1 - a / b):.0f} %'

# ----------------------------------------------------------------------------- styles
ss = {
    'kicker': ParagraphStyle('k', fontName='Body-B', fontSize=10, textColor=TEAL, alignment=TA_CENTER, leading=13),
    'title': ParagraphStyle('t', fontName='Head', fontSize=15.5, leading=19.5, textColor=NAVY, alignment=TA_CENTER),
    'meta': ParagraphStyle('m', fontName='Body', fontSize=10, leading=13, textColor=MUTED, alignment=TA_CENTER),
    'h': ParagraphStyle('h', fontName='Body-B', fontSize=11.5, leading=14, textColor=NAVY, spaceBefore=7, spaceAfter=3),
    'body': ParagraphStyle('b', fontName='Body', fontSize=10.3, leading=13.6, alignment=TA_JUSTIFY),
    'bull': ParagraphStyle('bl', fontName='Body', fontSize=10.1, leading=13.1),
    'cell': ParagraphStyle('c', fontName='Body', fontSize=9.4, leading=11.4),
    'cellh': ParagraphStyle('ch', fontName='Body-B', fontSize=9.4, leading=11.4, textColor=colors.white),
    'note': ParagraphStyle('n', fontName='Body-I', fontSize=8.8, leading=11, textColor=MUTED),
}
SUP = 'Prof. Simanchal Padhy'
SCHOOL = 'Mehta Family School of Data Science &amp; Artificial Intelligence, IIT Roorkee'
PROJECT = 'B.Tech Project'


def build(fname, name, roll, partner, title, abstract, contribs, results, keywords):
    W = A4[0] - 4.0 * cm
    st = [Paragraph(f'{PROJECT} — Individual Abstract', ss['kicker']), Spacer(1, 4),
          Paragraph(title, ss['title']), Spacer(1, 5),
          Paragraph(f'<b>{name}</b> ({roll})&nbsp;&nbsp;|&nbsp;&nbsp;Supervisor: {SUP}', ss['meta']),
          Paragraph(SCHOOL + ' — November 2026', ss['meta']), Spacer(1, 4)]
    line = Table([['']], colWidths=[W], rowHeights=[2]); line.setStyle(TableStyle([('BACKGROUND', (0, 0), (-1, -1), TEAL)]))
    st += [line, Paragraph('Abstract', ss['h']), Paragraph(abstract, ss['body']),
           Paragraph('My contributions', ss['h']),
           ListFlowable([ListItem(Paragraph(c, ss['bull']), leftIndent=12, value='•') for c in contribs],
                        bulletType='bullet', start='•', leftIndent=12, bulletFontName='Body', bulletFontSize=9.5),
           Paragraph('Key results (final RMS relative velocity error; lower is better)', ss['h'])]
    data = [[Paragraph(c, ss['cellh']) for c in ['Test', 'Paper\'s method', 'Best of our methods']]]
    num = lambda c: c.split(' ', 1)[1] if c[:1] == 'N' and ' ' in c else c   # 'N5 0.199' -> '0.199'
    data += [[Paragraph(c, ss['cell']) for c in (r[0], r[1], num(r[2]))] for r in results[1:]]  # first data row dropped (user request)
    t = Table(data, colWidths=[W * x for x in (0.46, 0.27, 0.27)])
    t.setStyle(TableStyle([('BACKGROUND', (0, 0), (-1, 0), NAVY), ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
                           ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#EEF2F6')]),
                           ('BACKGROUND', (2, 1), (2, -1), colors.HexColor('#D8F0EC')),
                           ('LINEBELOW', (0, 0), (-1, -1), 0.25, colors.HexColor('#D5DCE3')),
                           ('TOPPADDING', (0, 0), (-1, -1), 2.5), ('BOTTOMPADDING', (0, 0), (-1, -1), 2.5)]))
    st += [t, Spacer(1, 6), Paragraph(f'<b>Keywords:</b> {keywords}', ss['bull']), Spacer(1, 5),
           Paragraph(f'Shared with {partner}: the PyTorch FWI code (Deepwave forward modelling, L-BFGS-B, SeisLM feature '
                     'misfit) and the combined method N1+N2+N4, which joins both members\' proposals.', ss['note'])]
    doc = SimpleDocTemplate(str(OUT / fname), pagesize=A4, leftMargin=2 * cm, rightMargin=2 * cm, topMargin=1.5 * cm,
                            bottomMargin=1.4 * cm, title=f'Individual abstract — {name.replace("&amp;", "&")}', author=name)
    doc.build(st)
    print('wrote', OUT / fname)


# ============================================================================= Nitin Nigam: Overthrust, SEAM, N4, N5, repeats
ot0, ot_l2, ot_fm = S0('ot'), G('ot', 'l2'), G('ot', 'seislm')
sl0, sl_l2, sl_fm, sl_n5 = SALT0('seam', 'lin'), SALT('seam', 'lin', 'l2'), SALT('seam', 'lin', 'seislm'), SALT('seam', 'lin', 'n5')
sc_fm, sc_n5 = SALT('seam', 'const', 'seislm'), SALT('seam', 'const', 'n5')
ss_l2, ss_fm, ss_124 = SALT('seam', 'smooth', 'l2'), SALT('seam', 'smooth', 'seislm'), SALT('seam', 'smooth', 'n124')
m_fm = [G('marm', 'seislm'), G('marm', 'rep_seislm_s1'), G('marm', 'rep_seislm_s2')]
m_124 = [G('marm', 'r2_n124'), G('marm', 'rep_n124_s1'), G('marm', 'rep_n124_s2')]
assert all(a < b for a, b in zip(m_124, m_fm))
seam_fm_beats_l2 = all(SALT('seam', s, 'seislm') < SALT('seam', s, 'l2') for s in ['const', 'lin', 'smooth'])
assert seam_fm_beats_l2

build('Abstract_Nitin_Nigam.pdf', 'Nitin Nigam', '23125024', 'Ishit Kalra',
      'Foundation Model-Assisted Full Waveform Inversion:<br/>Reproduction, Extensions and Tests on Salt Models',
      'Full waveform inversion (FWI) estimates subsurface velocity by matching recorded and simulated seismograms. With the '
      'usual L2 misfit it <i>cycle-skips</i> when the starting model is poor. Alfarhan et al. (2026) proposed comparing '
      'seismograms in the feature space of a frozen seismic foundation model (SeisLM) in a first stage, followed by an L2 '
      'stage. Within our joint PyTorch reimplementation, my part covered the <b>Overthrust</b> model, the <b>SEAM Phase I '
      'salt</b> model, and two proposals on <b>how the method moves between its two stages</b>. On Overthrust, from a 1-D '
      f'starting model with error {f3(ot0)}, L2 ends at {f3(ot_l2)}, worse than its start, while the paper\'s method reaches '
      f'{f3(ot_fm)}; this reproduces the paper\'s main claim. I proposed <b>N4</b>, which ramps the L2 weight in over 50 '
      'iterations instead of switching at once, and <b>N5</b>, which switches when the feature misfit stops improving instead '
      'of after a fixed 100 iterations. To check whether single-run gains are luck, I designed <b>repeats</b> from smoothly '
      'perturbed (3 %) starting models. They show that the small Overthrust differences between methods are not robust, '
      'while the Marmousi gain of our combined method N1+N2+N4 holds from all three starts. On SEAM, set up after Zhao et al. '
      '(2022) (22 km section, 37.5 m grid, 4 Hz, 40 shots), the foundation-model misfit beats L2 from all three starting '
      'models, and N5 gives the lowest error from the constant and the 1-D starts. From the 1-D start N5 reaches '
      f'{f3(sl_n5)} against {f3(sl_fm)} for the paper\'s method, while L2 ends worse than it started ({f3(sl_l2)} from '
      f'{f3(sl0)}). From a constant start no method recovers the salt body, which matches Zhao et al.\'s finding for '
      'standard FWI and marks the limit of the approach.',
      ['Reproduced the paper on <b>Overthrust</b>: L2 and SeisLM runs, error curves, model images and comparison with the '
       'paper\'s numbers.',
       'Designed and ran <b>N4</b> (stage-2 ramp) and <b>N5</b> (adaptive plateau switch) in 1-D and 2-D.',
       'Built the <b>repeats</b> test (perturbed starts via <font face="Body-I">--init_seed</font>) for the paper\'s method, N5 '
       'and N1+N2+N4 on Marmousi and Overthrust.',
       'Prepared the <b>SEAM</b> model (SEG-Y reading, 22 km salt section, water mask, three starting models), ran its 15 '
       'inversions on the cluster, and made its model, error and residual-gather figures.'],
      [['Overthrust reproduction', f3(ot_fm), '—', f'L2 {f3(ot_l2)}, worse than its start {f3(ot0)}'],
       ['SEAM, 1-D start', f3(sl_fm), f'N5 {f3(sl_n5)}', f'{lower(sl_n5, sl_fm)} lower; L2 ends worse than start'],
       ['SEAM, constant start', f3(sc_fm), f'N5 {f3(sc_n5)}', 'salt not recovered by any method'],
       ['SEAM, smoothed start', f3(ss_fm), f'N1+N2+N4 {f3(ss_124)}', f'tie; both well below L2 ({f3(ss_l2)})'],
       ['Marmousi repeats (3 starts)', ' / '.join(f3(x) for x in m_fm), ' / '.join(f3(x) for x in m_124),
        'combined method lower from every start']],
      'full waveform inversion; cycle skipping; seismic foundation model; SeisLM; stage scheduling; salt model; SEAM')

# ============================================================================= Ishit Kalra: Marmousi, BP 2004, N1, N2, 1-D test
m0, m_l2, m_fmo, m_n124 = S0('marm'), G('marm', 'l2'), G('marm', 'seislm'), G('marm', 'r2_n124')
bs0, bs_l2, bs_fm, bs_124 = (SALT0('bp2004', 'smooth'), SALT('bp2004', 'smooth', 'l2'), SALT('bp2004', 'smooth', 'seislm'),
                             SALT('bp2004', 'smooth', 'n124'))
bc_fm, bc_124 = SALT('bp2004', 'const', 'seislm'), SALT('bp2004', 'const', 'n124')
bl0 = SALT0('bp2004', 'lin')
assert all(SALT('bp2004', 'lin', m) > bl0 for m in ['l2', 'seislm', 'n4', 'n5', 'n124'])

build('Abstract_Ishit_Kalra.pdf', 'Ishit Kalra', '23125014', 'Nitin Nigam',
      'Foundation Model-Assisted Full Waveform Inversion:<br/>Reproduction, Extensions and Tests on Salt Models',
      'Full waveform inversion (FWI) estimates subsurface velocity by matching recorded and simulated seismograms. With the '
      'usual L2 misfit it <i>cycle-skips</i> when the starting model is poor. Alfarhan et al. (2026) proposed comparing '
      'seismograms in the feature space of a frozen seismic foundation model (SeisLM). Within our joint PyTorch '
      'reimplementation, my part covered the <b>Marmousi</b> model, the <b>BP 2004</b> salt benchmark, the <b>1-D '
      'cycle-skipping test</b>, and two proposals on <b>what the feature misfit compares</b>. On Marmousi, from a starting '
      f'error of {f3(m0)}, L2 reaches {f3(m_l2)} and the paper\'s method {f3(m_fmo)}. A 1-D misfit landscape explains why: '
      'the feature misfit has a single basin about 2.5 periods wide, against 0.375 periods for L2. I proposed <b>N1</b>, '
      'frequency continuation (0.5, 0.7 and 1.0 times the source frequency), and <b>N2</b>, features from deeper encoder '
      'blocks (4–6). In the 1-D test, with 200 starting times up to four periods off, N1 recovers '
      f'<b>{pc(od("n1"))}</b> of the starts, against {pc(od("seislm"))} for the paper\'s method. A control that uses the '
      f'same frequency schedule with L2 recovers only {pc(od("n1l2"))}, so the gain needs both the low frequencies and the '
      f'foundation model. On Marmousi the combined method N1+N2+N4 reaches {f3(m_n124)} against {f3(m_fmo)}, and it stays '
      'lower in repeats from two perturbed starting models. On the Western Gulf of Mexico part of BP 2004 (the public '
      'replacement for Zhao et al.\'s (2022) model), N1+N2+N4 gives the lowest error from the smoothed and constant starts: '
      f'from the smoothed start {f3(bs_124)} against {f3(bs_fm)} for the paper\'s method ({lower(bs_124, bs_fm)} lower) and '
      f'{f3(bs_l2)} for L2, with a more complete salt body. From the 1-D start every method ends above its starting error '
      f'({f3(bl0)}), which shows the limit of all current variants on this model.',
      ['Reproduced the paper on <b>Marmousi</b> and computed the 1-D <b>misfit landscapes</b> that explain its wider basin.',
       'Built the <b>1-D cycle-skipping test</b> (200 starts, success = all times within a quarter period) and ran it for '
       'every method and the L2 control.',
       'Designed and ran <b>N1</b> (frequency continuation) and <b>N2</b> (encoder blocks 4–6).',
       'Prepared the <b>BP 2004</b> model (SEG-Y reading, 22 km Gulf of Mexico section, water mask, three starting models), '
       'ran its 15 inversions on the cluster, and made its model, error and residual-gather figures.'],
      [['1-D test, starts up to 4 periods off', pc(od('seislm')), f'N1 {pc(od("n1"))}',
        f'success rate (higher is better); L2 control {pc(od("n1l2"))}'],
       ['Marmousi reproduction', f3(m_fmo), f'N1+N2+N4 {f3(m_n124)}', f'L2 {f3(m_l2)}; start {f3(m0)}'],
       ['BP 2004, smoothed start', f3(bs_fm), f'N1+N2+N4 {f3(bs_124)}', f'{lower(bs_124, bs_fm)} lower; L2 {f3(bs_l2)}'],
       ['BP 2004, constant start', f3(bc_fm), f'N1+N2+N4 {f3(bc_124)}', 'salt not recovered by any method'],
       ['BP 2004, 1-D start', f3(SALT('bp2004', 'lin', 'seislm')), f'N4 {f3(SALT("bp2004", "lin", "n4"))}',
        f'all methods end above the start ({f3(bl0)})']],
      'full waveform inversion; cycle skipping; seismic foundation model; SeisLM; frequency continuation; salt model; BP 2004')
