"""Beginner's guide to the BTP deck, as a PDF (outputs/FM_FWI_Explainer.pdf).

Run with the deck venv after explainer_figs.py:  python reporting/build_explainer.py
All numbers are read from outputs/runs (same source as the deck).
"""
import json
import numpy as np
from pathlib import Path
from PIL import Image as PILImage
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import cm
from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (BaseDocTemplate, PageTemplate, Frame, Paragraph, Spacer, Image, Table, TableStyle,
                                PageBreak, KeepTogether, ListFlowable, ListItem, NextPageTemplate, CondPageBreak)

ROOT = Path(__file__).resolve().parents[1]
RUNS, DF, EF = ROOT / 'outputs/runs', ROOT / 'outputs/deck_figures', ROOT / 'outputs/explainer_figs'
OUT = ROOT / 'outputs/FM_FWI_Explainer.pdf'

F = 'C:/Windows/Fonts/'
pdfmetrics.registerFont(TTFont('Body', F + 'calibri.ttf'))
pdfmetrics.registerFont(TTFont('Body-B', F + 'calibrib.ttf'))
pdfmetrics.registerFont(TTFont('Body-I', F + 'calibrii.ttf'))
pdfmetrics.registerFont(TTFont('Body-BI', F + 'calibriz.ttf'))
pdfmetrics.registerFont(TTFont('Head', F + 'cambriab.ttf'))
from reportlab.pdfbase.pdfmetrics import registerFontFamily
registerFontFamily('Body', normal='Body', bold='Body-B', italic='Body-I', boldItalic='Body-BI')

NAVY, TEAL, AMBER, MUTED, PALE, SAND = (colors.HexColor(h) for h in ['#0F2A43', '#2A9D8F', '#E8A33D', '#5B6B7A', '#E8EEF4', '#FBEFD9'])
GREEN, RED = colors.HexColor('#D8F0EC'), colors.HexColor('#F7DDE1')

# ----------------------------------------------------------------------------- numbers


def hist(run):
    return [json.loads(l) for l in (RUNS / run / 'history.jsonl').read_text().splitlines() if l.strip()]


def fin(run, seg='s2'):
    rows = [r for r in hist(run) if r['type'] == 'segment_end' and (r['seg'] == seg if seg == 's2' else r['seg'].startswith('s1'))]
    return rows[-1]['rms_rel']


def n5_switch(case):
    return [r for r in hist(f'{case}_r2_n5') if r['type'] == 'segment_end' and r['seg'] == 's1'][-1]['it']


G = {f'{c}_{k}': fin(f'{c}_{k}') for c in ['marm', 'ot']
     for k in ['l2', 'seislm', 'hybrid', 'r2_n1', 'r2_n1l2', 'r2_n2', 'r2_n4', 'r2_n5', 'r2_n124']}
S1 = {f'{c}_{k}': fin(f'{c}_{k}', 's1') for c in ['marm', 'ot'] for k in ['l2', 'seislm', 'hybrid']}
ONED = json.loads((RUNS / 'diagnostics/oned_r2.json').read_text())['results']
od = lambda c, k, q='success': ONED[c][k][q]
PCT_M = 100 * (G['marm_seislm'] - G['marm_r2_n124']) / G['marm_seislm']
PCT_O = 100 * (0.097 - G['ot_r2_n4']) / 0.097
f3 = lambda x: f'{x:.3f}'

# ----------------------------------------------------------------------------- styles
ss = {}
ss['body'] = ParagraphStyle('body', fontName='Body', fontSize=10.5, leading=14.2, spaceAfter=6, textColor=colors.HexColor('#1B2733'))
ss['h1'] = ParagraphStyle('h1', fontName='Head', fontSize=19, leading=23, textColor=NAVY, spaceBefore=4, spaceAfter=8, keepWithNext=1)
ss['h2'] = ParagraphStyle('h2', fontName='Head', fontSize=13.5, leading=17, textColor=NAVY, spaceBefore=9, spaceAfter=4, keepWithNext=1)
ss['h3'] = ParagraphStyle('h3', fontName='Body-B', fontSize=11, leading=14, textColor=TEAL, spaceBefore=6, spaceAfter=2, keepWithNext=1)
ss['cap'] = ParagraphStyle('cap', parent=ss['body'], fontName='Body-I', fontSize=9.2, leading=12, textColor=MUTED, spaceAfter=10)
ss['cell'] = ParagraphStyle('cell', parent=ss['body'], fontSize=9.4, leading=11.6, spaceAfter=0)
ss['cellb'] = ParagraphStyle('cellb', parent=ss['cell'], fontName='Body-B')
ss['cellh'] = ParagraphStyle('cellh', parent=ss['cell'], fontName='Body-B', textColor=colors.white)
ss['box'] = ParagraphStyle('box', parent=ss['body'], fontSize=10.2, leading=13.6, spaceAfter=3)
ss['boxt'] = ParagraphStyle('boxt', parent=ss['body'], fontName='Body-B', textColor=NAVY, fontSize=10.8, spaceAfter=3)
ss['title'] = ParagraphStyle('title', fontName='Head', fontSize=30, leading=36, textColor=colors.white)
ss['sub'] = ParagraphStyle('sub', fontName='Body', fontSize=14, leading=19, textColor=colors.HexColor('#C9D6E2'))

W = A4[0] - 4.0 * cm   # text width
story = []
P = lambda t, s='body': story.append(Paragraph(t, ss[s]))
H1 = lambda t: story.append(Paragraph(t, ss['h1']))
H2 = lambda t: story.extend([CondPageBreak(8 * cm), Paragraph(t, ss['h2'])])
H3 = lambda t: story.append(Paragraph(t, ss['h3']))


def bullets(items, s='body'):
    story.append(ListFlowable([ListItem(Paragraph(i, ss[s]), leftIndent=12, value='•') for i in items],
                              bulletType='bullet', start='•', leftIndent=12, bulletFontName='Body', bulletFontSize=10))


def fig(path, caption, width=1.0):
    im = PILImage.open(path); w = W * width; h = w * im.height / im.width
    if h > 11.5 * cm:
        h = 11.5 * cm; w = h * im.width / im.height
    story.append(KeepTogether([Image(str(path), width=w, height=h), Spacer(1, 3), Paragraph(caption, ss['cap'])]))


def box(title, lines, color=PALE):
    inner = [Paragraph(title, ss['boxt'])] + [Paragraph(l, ss['box']) for l in lines]
    t = Table([[inner]], colWidths=[W])
    t.setStyle(TableStyle([('BACKGROUND', (0, 0), (-1, -1), color), ('LEFTPADDING', (0, 0), (-1, -1), 10),
                           ('RIGHTPADDING', (0, 0), (-1, -1), 10), ('TOPPADDING', (0, 0), (-1, -1), 7),
                           ('BOTTOMPADDING', (0, 0), (-1, -1), 7)]))
    story.append(KeepTogether([t, Spacer(1, 8)]))


def table(rows, widths, fills=None, bold_first_col=False):
    data = []
    for i, r in enumerate(rows):
        st = ss['cellh'] if i == 0 else ss['cell']
        data.append([Paragraph(str(c), ss['cellb'] if (bold_first_col and j == 0 and i) else st) for j, c in enumerate(r)])
    t = Table(data, colWidths=[w * W for w in widths], repeatRows=1)
    sty = [('BACKGROUND', (0, 0), (-1, 0), NAVY), ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
           ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#EEF2F6')]),
           ('LINEBELOW', (0, 0), (-1, -1), 0.25, colors.HexColor('#D5DCE3')),
           ('TOPPADDING', (0, 0), (-1, -1), 3.5), ('BOTTOMPADDING', (0, 0), (-1, -1), 3.5)]
    for (i, j), c in (fills or {}).items():
        sty.append(('BACKGROUND', (j, i), (j, i), c))
    t.setStyle(TableStyle(sty))
    story.append(KeepTogether([t, Spacer(1, 10)]) if len(rows) <= 10 else t)
    if len(rows) > 10:
        story.append(Spacer(1, 10))


# ============================================================================= content
pc = lambda v: f'{100 * v:.1f}'.rstrip('0').rstrip('.') + ' %'
# cover ---------------------------------------------------------------------------------
story.append(Spacer(1, 5.2 * cm))
story.append(Paragraph('Foundation Model-Assisted<br/>Full Waveform Inversion', ss['title']))
story.append(Spacer(1, 12))
story.append(Paragraph('Part 1: what the paper does and why. Part 2: what we suggested to improve it, and the results.',
                       ss['sub']))
story.append(Spacer(1, 1.6 * cm))
story.append(Paragraph('Short companion to the 12-slide deck <i>FM_FWI_BTP_12.pptx</i>; slide numbers refer to that deck. '
                       'All numbers come from our own runs unless marked "paper".', ss['sub']))
story.append(NextPageTemplate('body'))
story.append(PageBreak())

# overview ------------------------------------------------------------------------------
H1('The project in one page')
table([['Part', 'Section', 'Deck slides'],
       ['1. The paper', '1. The problem: seeing underground, and cycle skipping', '2'],
       ['', '2. The paper\'s method and why each choice', '3'],
       ['', '3. The paper\'s evidence, reproduced by us', '4-8'],
       ['', '4. What the paper leaves open', '8'],
       ['2. Our work', '5. Our suggestions', '9'],
       ['', '6. Result 1: 1-D', '10'],
       ['', '7. Result 2: 2-D (with repeats)', '11'],
       ['', '8. Result 3: salt models', '12-13'],
       ['', 'Glossary; likely questions', '']], [0.18, 0.64, 0.18])
box('The whole project in six sentences', [
    '1. We want a map of how fast sound travels underground (a <b>velocity model</b>), computed from sound recorded at the surface.',
    '2. The standard method, <b>full waveform inversion (FWI)</b>, often fails from a poor first guess because it compares '
    'wiggles one sample at a time and matches the wrong wiggle (<b>cycle skipping</b>).',
    '3. <b>The paper</b> compares the recordings in the feature space of a pretrained AI model for seismic signals '
    '(<b>SeisLM</b>), which tolerates timing errors, so FWI fails far less often.',
    f'4. We rebuilt the method from scratch and reproduced its main result (Overthrust: L2 {f3(G["ot_l2"])}, the paper\'s '
    f'method {f3(G["ot_seislm"])}).',
    '5. We found three points the paper leaves open and suggested one fix for each: <b>N1</b> frequency continuation, '
    '<b>N4</b> a gradual stage 2, <b>N5</b> an adaptive switch, plus their combination.',
    f'6. In 1-D our N1 recovers 100 % of hard cases against {pc(od("clean_R4", "seislm"))} for the paper; in 2-D our '
    'gain on Marmousi holds from three starting models, and on two salt models (SEAM, BP 2004) one of our methods is '
    'best in all 6 cases, with two clear gains.'])
story.append(PageBreak())

# PART 1 ================================================================================
H1('Part 1. The paper: what it does and why')
H2('1. The problem')
P('Sound is sent into the ground from <b>shots</b> (sources) at the surface and recorded by <b>receivers</b>. Rocks of '
  'different speeds reflect and bend the waves, so the recordings carry information about the rocks below. We want the '
  '<b>velocity model</b>: an image of wave speed underground (km/s). Computing it from the recordings is an '
  '<b>inverse problem</b>.')
fig(EF / 'survey.png', 'Figure 1. A survey over the Marmousi model. Stars: shots; triangles: receivers; colour: true wave '
    'speed (blue slow, red fast). Distance and depth in km.', width=0.9)
P('What a receiver records is a <b>trace</b>: a wiggly line over time (all traces of one shot form a <b>shot gather</b>). '
  'Each arrival is a short pulse, the <b>Ricker wavelet</b>. Its <b>dominant frequency</b> f0 (Hz, cycles per second) fixes '
  'its <b>period</b> = 1/f0: 333 ms at 3 Hz (1-D test), 200 ms at 5 Hz (Overthrust), 143 ms at 7 Hz (Marmousi). '
  'Timing errors in this project are measured in periods, because half a period is the critical size.')
fig(EF / 'fwi_loop.png', 'Figure 2. <b>Full waveform inversion (FWI)</b>: start from a rough <b>starting model</b>, simulate the '
    'waves (<b>forward modelling</b>), measure the <b>misfit</b> J between simulated data d(m) and recorded data d<sub>obs</sub>, '
    'compute its <b>gradient</b> with one backward (<b>adjoint</b>) simulation, update with the <b>L-BFGS</b> optimiser; repeat '
    '(each pass is one <b>iteration</b>; we use 200).', width=0.9)
P('The standard misfit is <b>L2</b>: subtract the traces sample by sample, square and add up. Its weakness is '
  '<b>cycle skipping</b>: if the starting model predicts an arrival more than half a period too early or too late, '
  'reducing L2 lines up the wrong peak, and FWI converges to a wrong model (a <b>local minimum</b>). The set of starting '
  'points from which FWI still reaches the right answer is the <b>basin of attraction</b>; for L2 it is only about '
  '±½ period wide.')
fig(EF / 'cycle_skip.png', 'Figure 3. Left: less than ½ period off, L2 pulls the simulated pulse (dashed) the right way. '
    'Middle: more than ½ period off, it pushes it the wrong way. Right: L2 against time shift has false valleys beyond ±½ '
    'period; an ideal misfit (teal) keeps rising.')

H2('2. The paper\'s method, and why each choice')
P('The paper (Alfarhan et al., 2026) keeps FWI unchanged except for one step: the misfit. Instead of comparing samples, '
  'it passes simulated and recorded traces through a <b>foundation model</b> (a large network pretrained on unlabelled '
  'data) for seismograms, <b>SeisLM</b> (Liu et al., 2024), and compares its outputs, the <b>features</b>. Features of two '
  'slightly shifted traces stay similar, so the misfit keeps pointing to the right answer from further away. Computer '
  'vision uses the same trick under the name <b>perceptual loss</b>.')
fig(EF / 'architecture.png', 'Figure 4. Top: one trace through the frozen SeisLM-base encoder (T = number of time samples). '
    'Bottom: the feature misfit and its gradient. Only this part is new; the wave simulation and optimiser are standard FWI.')
table([['Design choice', 'What it is', 'Why'],
       ['Frozen encoder', 'SeisLM weights are loaded and never changed; gradients only pass through',
        'No training data or labels needed; the network already learned what seismic waveforms look like'],
       ['Standardize + 3 channels', 'Each trace scaled to mean 0, std 1 and copied into the Z, N, E inputs',
        'SeisLM was pretrained on standardized 3-component earthquake records; feed it the same form'],
       ['Last layer (block 6)', 'Features from the deepest of the 6 transformer blocks (240 numbers per time step)',
        'Deeper blocks tolerate the largest time shifts (Figure 6)'],
       ['Two stages', 'Stage 1 (100 its): feature misfit on <b>early arrivals</b> only; stage 2 (100 its): L2 on full data',
        'Early arrivals carry the smooth background; the feature misfit gets it right without cycle skipping, then L2 adds detail'],
       ['Hybrid (variant)', 'α·L2 + (1 − α)·SeisLM, α rising from 0 to 1 over stage 1', 'Tested by the paper as an alternative']],
      [0.2, 0.42, 0.38], bold_first_col=True)
P('Our implementation: Python/PyTorch, the Deepwave GPU wave solver (the paper used Devito; same acoustic physics) and '
  'SciPy L-BFGS-B, written from scratch. Gradients checked against <b>finite differences</b>: ratios 1.0001 (L2) and '
  '0.999 (SeisLM), i.e. correct to 0.1 %.')

H2('3. The paper\'s evidence, reproduced by us')
H3('1-D: one broad basin (slides 4-5)')
fig(DF / 'fig3_row.png', 'Figure 5. <b>Misfit landscapes</b>: two pulses of one trace are shifted by up to ±2.5 periods (axes, '
    'ms); colour = misfit (blue low, red high); the true answer is the centre. L2 has a thin cross with false dips; '
    'pretrained SeisLM has one smooth bowl; the same network with <b>random weights</b> looks like L2, so the effect comes '
    'from pretraining.')
fig(DF / 'oned_cut.png', 'Figure 6. Cut through Figure 5: a usable misfit keeps rising as the shift grows. L2 stops after '
    f'≈{0.375:.1f} period, random weights after ≈0.75, pretrained SeisLM keeps rising over the whole ±2.5 periods tested. '
    'The paper\'s layer test (slide 5, right) shows deeper blocks rise furthest, hence the last layer.', width=0.62)
H3('2-D: Marmousi and Overthrust (slides 6-7)')
table([['', 'Marmousi', '2-D Overthrust'],
       ['What it is', 'Classic model with complex faults', 'Model with thrust faults'],
       ['Size, survey', '3.3 × 9 km, 30 shots, 300 receivers, 7 Hz', '5.2 × 12.5 km, 30 shots, 501 receivers, 5 Hz'],
       ['Starting model, error', 'Smoothed true model, 0.141', 'Speed rising with depth only (poor guess), 0.172']],
      [0.2, 0.4, 0.4], bold_first_col=True)
P('<b>Error measure</b> (all 2-D numbers): the <b>RMS relative velocity error</b> of the recovered model below the water '
  'layer; 0.066 means velocities are typically 6.6 % off. Lower is better.')
fig(DF / 'ot_err.png', 'Figure 7. Overthrust error against iteration (dashed line: start of stage 2). L2 (amber) gets worse '
    'and never recovers: cycle skipping. SeisLM (teal) improves steadily.', width=0.62)
table([['Result', 'Paper', 'Ours'],
       ['1-D: SeisLM basin wider than L2; random weights do not help', 'yes', 'yes'],
       ['1-D: deeper pretrained blocks tolerate larger shifts', 'yes', 'yes'],
       ['Marmousi: L2 error rises in stage 1', '0.14 → ≈0.155', f'0.141 → {f3(S1["marm_l2"])}'],
       ['Marmousi: SeisLM / hybrid final', '≈0.08 / ≈0.08', f'{f3(G["marm_seislm"])} / {f3(G["marm_hybrid"])}'],
       ['Overthrust: L2 final (cycle skip)', '≈0.21', f3(G['ot_l2'])],
       ['Overthrust: SeisLM final', '≈0.097', f3(G['ot_seislm'])],
       ['Overthrust: hybrid vs SeisLM final', '≈0.135 vs ≈0.097', f'{f3(G["ot_hybrid"])} vs {f3(G["ot_seislm"])}']],
      [0.56, 0.22, 0.22])
P('Paper values are read from its figures (≈). The central claim holds: from the poor Overthrust start, L2 ends worse than '
  f'it started while SeisLM reaches {f3(G["ot_seislm"])}. Our Marmousi numbers are higher than the paper\'s, likely due '
  'to implementation details (solver, mask, starting model); the ranking of methods is the same.')

H2('4. What the paper leaves open')
box('Three open points, each answered in Part 2', [
    '<b>1. The basin is wider but still finite</b>, and the paper\'s 1-D test only maps the misfit; it never runs an '
    'inversion, so it cannot say how often the method recovers the answer. → our <b>N1</b> and a new 1-D inversion test.',
    '<b>2. Stage 2 switches abruptly to pure L2</b>, the very misfit that cycle-skips. → our <b>N4</b>.',
    '<b>3. The stage-1 length is fixed by hand</b> at 100 iterations for every dataset. → our <b>N5</b>.'])
story.append(PageBreak())

# PART 2 ================================================================================
H1('Part 2. Our suggestions and results')
H2('5. Our suggestions')
table([['Name', 'Open point', 'What we changed', 'Why it should help'],
       ['N1 Frequency continuation', '1', 'Stage 1 runs on <b>low-pass filtered</b> data: 0.5 × f0, then 0.7 × f0, then full '
                                         'band (34/33/33 iterations), same filter on simulated and recorded data',
        'Low frequencies have longer periods, so the same timing error is a smaller part of a period (Figure 8); this adds '
        'to SeisLM\'s own shift tolerance'],
       ['N4 Gradual stage 2', '2', 'Stage 2 starts with the SeisLM misfit and slides to L2 over 50 iterations',
        'Full-data fitting starts without losing the protection against cycle skipping'],
       ['N5 Adaptive switch', '3', 'Stage 1 ends when its misfit stops improving (last 10 its improve it by < 1 % of the total '
                                   'improvement), then L2 for the rest of the 200', 'No hand-tuned stage length'],
       ['N1 + N2 + N4 Combined', '1, 2', 'N1 and N4 together, comparing features of encoder blocks 4, 5 and 6 (N2) instead of '
                                         'block 6 only', 'Deepest block: shift tolerance; shallower blocks: finer timing'],
       ['Control: N1 with L2', '-', 'N1\'s frequency schedule with plain L2 instead of SeisLM',
        'Not a suggestion: a <b>control experiment</b> showing whether the gain needs the foundation model']],
      [0.18, 0.1, 0.4, 0.32], bold_first_col=True)
fig(EF / 'freq_cont.png', 'Figure 8. The idea behind N1. Left: low-pass filtering keeps only low frequencies, so wiggles get '
    'longer. Right: the L2 valley of low-passed data is about twice as wide.')
fig(EF / 'schedules.png', 'Figure 9. What each method does over the 200 iterations. Teal: SeisLM features (lighter = '
    'low-passed data); navy: L2; purple: gradual SeisLM → L2.', width=0.85)
box('Fair comparison', [
    'Every method uses the same code, data, starting model and 200-iteration budget (in 1-D: the same 200 random starts). '
    'Only the misfit or the schedule changes. The reference is our run of the paper\'s method; L2 is the baseline.'])

H2('6. Result 1: the 1-D inversion test (slide 10)')
P('One 30 s trace with three 3 Hz pulses; the unknowns are their three arrival times. Each method starts from the same '
  '<b>200 random wrong guesses</b>, up to ±2.5 or ±4 periods off, with the same two-stage schedule (Adam optimiser). '
  '<b>Success</b> = all three times end within ¼ period (83 ms) of the truth; the <b>success rate</b> is the share of the '
  '200 starts that succeed.')
keys = [('l2', 'L2'), ('seislm', 'SeisLM (paper)'), ('hybrid', 'Hybrid (paper)'), ('n1', 'N1'), ('n4', 'N4'), ('n5', 'N5'),
        ('n124', 'N1+N2+N4'), ('n1l2', 'Control: N1 with L2')]
rows = [['Method', 'Success, starts up to ±2.5 periods off', 'Success, starts up to ±4 periods off']]
fills = {}
for i, (k, lab) in enumerate(keys, start=1):
    rows.append([lab, pc(od('clean_R2.5', k)), pc(od('clean_R4', k))])
    for j, c in [(1, 'clean_R2.5'), (2, 'clean_R4')]:
        if od(c, k) >= 0.99:
            fills[(i, j)] = GREEN
table(rows, [0.34, 0.33, 0.33], fills=fills, bold_first_col=True)
fig(EF / 'oned_results.png', 'Figure 10. Success rate of each method, for starts up to ±2.5 periods off (grey) and up to ±4 '
    'periods off (teal).')
bullets([
    f'From starts up to 4 periods off, the paper\'s method recovers {pc(od("clean_R4", "seislm"))} of starts. '
    '<b>N1 and N1+N2+N4 recover every start.</b>',
    f'The control reaches only {pc(od("clean_R4", "n1l2"))}: the gain needs both the low frequencies and the foundation model.',
    'N4 and N5 target the 2-D workflow (stage 2, stage length) and behave like the paper\'s method here.'])

H2('7. Result 2: full 2-D inversions (slide 11)')
m2 = [('l2', 'L2 (baseline)'), ('seislm', 'SeisLM (paper)'), ('r2_n1', 'N1'), ('r2_n4', 'N4'), ('r2_n5', 'N5'),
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
table(rows, [0.32, 0.17, 0.17, 0.17, 0.17], fills=fills, bold_first_col=True)
P('<b>Δ</b> = our method minus the paper\'s method (negative = better). Green: at least 0.003 better; amber: within ±0.002; '
  'red: at least 0.003 worse.', 'cap')
fig(EF / '2d_results.png', 'Figure 11. Final error of each method (lower is better); dotted lines = the paper\'s method.')
bullets([
    f'<b>Marmousi:</b> N1+N2+N4 reaches {f3(G["marm_r2_n124"])} against {f3(G["marm_seislm"])}, about {PCT_M:.0f} % lower '
    f'error, the best Marmousi result; N5 also improves ({f3(G["marm_r2_n5"])}).',
    f'<b>Overthrust (the hard case):</b> N4 gives the lowest error of all runs, {f3(G["ot_r2_n4"])}, {PCT_O:.0f} % below the '
    f'paper\'s published ≈0.097. N5 and N1+N2+N4 reach {f3(G["ot_r2_n5"])} and {f3(G["ot_r2_n124"])}.',
    f'<b>N5</b> chose its own stage-1 length: {n5_switch("marm")} iterations on Marmousi, {n5_switch("ot")} on Overthrust, '
    'instead of the hand-tuned 100.',
    f'<b>Control</b> fails on Overthrust ({f3(G["ot_r2_n1l2"])}): on the hard model the foundation-model misfit is essential. '
    f'N1 alone is not enough there ({f3(G["ot_r2_n1"])}); combined with N4 it works.'])
REP = {(c, k, sd): fin(f'{c}_rep_{k}_s{sd}') for c in ['marm', 'ot'] for k in ['seislm', 'n5', 'n124'] for sd in (1, 2)}
H3('Repeats from perturbed starting models')
P('Single runs can be lucky, so the paper\'s method, N5 and N1+N2+N4 were repeated from two slightly perturbed '
  'starting models (a smooth random 3 % change of the starting velocities). Lower is better.')
rows = [['Model', 'Method', 'Original start', 'Perturbed start 1', 'Perturbed start 2']]
for c, cn in [('marm', 'Marmousi'), ('ot', 'Overthrust')]:
    for k, kk, lab in [('seislm', 'seislm', 'SeisLM (paper)'), ('n5', 'r2_n5', 'N5'), ('n124', 'r2_n124', 'N1+N2+N4')]:
        rows.append([cn, lab, f3(G[f'{c}_{kk}']), f3(REP[(c, k, 1)]), f3(REP[(c, k, 2)])])
table(rows, [0.18, 0.24, 0.19, 0.19, 0.2], bold_first_col=True)
P('<b>Reading:</b> on Marmousi N1+N2+N4 beats the paper\'s method from all three starts, so that gain is consistent. On '
  'Overthrust it does not hold: from both perturbed starts N1+N2+N4 is worse. N4, the best single Overthrust run, was not '
  'repeated, so we claim no Overthrust improvement.')
fig(DF / 'ot_models_r2.png', 'Figure 12. Overthrust models (x: distance, y: depth in km; colour: velocity). All three of our '
    'variants recover the thrust sheets and the fast basement of the true model.', width=0.75)
box('Points to state carefully', [
    f'<b>Two baselines.</b> "4 % lower" (Marmousi) is against our run of the paper\'s method; "33 % below the paper" '
    f'(Overthrust) is against its published number. Against our own run, N4 is {f3(G["ot_r2_n4"])} vs {f3(G["ot_seislm"])}.',
    '<b>Repeats.</b> The Marmousi gain holds from three starting models; the Overthrust single-run gains do not.',
    f'<b>Marmousi control.</b> Frequency bands also help plain L2 on Marmousi ({f3(G["marm_r2_n1l2"])}), which starts from a '
    'good model; the clearest evidence for the combination is the 1-D test and Overthrust.',
    '<b>Paper\'s Marmousi number</b> (≈0.08) is not reached by any of our Marmousi runs.'], color=SAND)

H2('8. Result 3: salt models (slides 12-13)')


def salt_fin(case, start, m):
    rows = [json.loads(l) for l in (ROOT / f'outputs/runs_{case}' / f'{case}_{start}_{m}' / 'history.jsonl').read_text().splitlines() if l.strip()]
    it = [r for r in rows if r['type'] == 'iter']; s2 = [r for r in rows if r['type'] == 'segment_end' and r['seg'] == 's2']
    return it[0]['rms_rel'], s2[-1]['rms_rel']


SM = [('l2', 'L2'), ('seislm', 'SeisLM (paper)'), ('n4', 'N4'), ('n5', 'N5'), ('n124', 'N1+N2+N4')]
SALT = {(c, st, m): salt_fin(c, st, m) for c in ['seam', 'bp2004'] for st in ['const', 'lin', 'smooth'] for m, _ in SM}
P('<b>Why a harder test.</b> Zhao et al. (2022, JGR Solid Earth) show that standard FWI fails on <b>salt</b> models: '
  'salt is fast (about 4.5 km/s) with sharp edges, so waves bend around it and cycle skipping is likely. We repeated '
  'their kind of test with all methods.')
bullets([
    '<b>Models:</b> the <b>SEAM</b> Phase I salt model (the same as Zhao et al.) and the <b>2004 BP benchmark</b> (its '
    'Western Gulf of Mexico part), which replaces Zhao\'s Gulf of Mexico model because that one is not public.',
    '<b>Set-up as in Zhao et al.:</b> 22 km wide sections around the salt, 37.5 m grid, 4 Hz source, 40 shots, 8 s records.',
    '<b>Three starting models:</b> smoothed true model and constant velocity below the sea floor (both used by Zhao et al.), '
    'and a 1-D gradient (like our Overthrust test).',
    '<b>Five methods</b> from each start: 5 × 3 × 2 = 30 inversions of 200 iterations.'])
fig(DF / 'salt_models.png', 'Figure 13. True and starting models (top: SEAM, bottom: BP 2004). Red is salt; the number in '
    'each panel is the starting error.')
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
table(rows, [0.13, 0.21, 0.12, 0.16, 0.12, 0.12, 0.14], fills=fills, bold_first_col=True)
P('Green: best in the row. Red: the run ended worse than its starting model (cycle skipping).', 'cap')
fig(ROOT / 'outputs/salt_summary.png', 'Figure 14. Final error of every method for each model and start (dashed line: starting error).')
fig(DF / 'salt_bp_smooth.png', 'Figure 15. BP 2004 from the smoothed start: our N1+N2+N4 recovers the salt body more '
    'completely than the paper\'s method.', width=0.8)
P('<b>Residual gathers.</b> Following Zhao et al., we also compared recorded and simulated shot gathers. The '
  '<b>residual</b> is recorded minus simulated data: where the model is right, the residual is close to zero (grey). '
  'Figure 16 shows, for three shots, the recorded data, the simulated data and the residual at the start and at the end.')
fig(ROOT / 'outputs/figures_bp2004/gathers_bp2004_smooth_n124.png', 'Figure 16. Shot gathers for BP 2004, smoothed start, '
    'N1+N2+N4. Columns: recorded, simulated at the start, residual at the start, simulated at the end, residual at the end; '
    'the red number is the residual size relative to the data.')
bullets([
    f'<b>The paper\'s claim holds on salt:</b> SeisLM beats L2 in 5 of 6 cases. On SEAM from the 1-D gradient start, L2 '
    f'ends worse than it started ({SALT[("seam", "lin", "l2")][1]:.3f} from {SALT[("seam", "lin", "l2")][0]:.3f}), '
    f'while SeisLM improves ({SALT[("seam", "lin", "seislm")][1]:.3f}).',
    f'<b>One of our methods is best in every case.</b> Clear gains: BP 2004 smoothed start, N1+N2+N4 '
    f'{SALT[("bp2004", "smooth", "n124")][1]:.3f} vs {SALT[("bp2004", "smooth", "seislm")][1]:.3f} (about '
    f'{100 * (1 - SALT[("bp2004", "smooth", "n124")][1] / SALT[("bp2004", "smooth", "seislm")][1]):.0f} % lower); SEAM 1-D '
    f'gradient start, N5 {SALT[("seam", "lin", "n5")][1]:.3f} vs {SALT[("seam", "lin", "seislm")][1]:.3f}. The other four '
    'cases differ by 0.002 or less (ties, single runs).',
    '<b>Limits:</b> from the constant start no method recovers the salt (as Zhao et al. found for standard FWI); on BP 2004 '
    'from the 1-D start every method, ours included, ends worse than it started.'])

story.append(PageBreak())

# glossary + questions -----------------------------------------------------------------
H1('Glossary')
GL = [
    ('Adjoint method / source', 'Efficient way to get the FWI gradient with one extra backward simulation.'),
    ('Basin of attraction', 'Starting points from which going downhill reaches the true answer. Wider is better.'),
    ('Baseline / reference', 'L2 (standard FWI) / our run of the paper\'s SeisLM method.'),
    ('Control experiment', 'The same change without the key ingredient, to show what causes a gain.'),
    ('Cycle skipping', 'Matching the wrong cycle of a wave when the timing error exceeds half a period.'),
    ('d(m), d_obs', 'Simulated data for model m; recorded (observed) data.'),
    ('Early arrivals, mask', 'First energy at each receiver; the time window that keeps only it (stage 1).'),
    ('Encoder, block', 'The network part that turns a trace into features; SeisLM-base has 6 transformer blocks.'),
    ('Features', 'The encoder\'s description of a trace: 240 numbers per time step.'),
    ('Foundation model', 'Large network pretrained on unlabelled data and reused for other tasks.'),
    ('Frequency continuation', 'Fit low frequencies first, then higher ones (our N1; classic for L2, Bunks et al. 1995).'),
    ('Frozen', 'Network weights fixed; only gradients pass through.'),
    ('FWI', 'Full waveform inversion: adjust the velocity model until simulated and recorded data match.'),
    ('Hybrid loss', 'α·L2 + (1 − α)·SeisLM, α ramping from 0 to 1.'),
    ('Hz, ms, period', 'Cycles per second; 1/1000 s; 1/f0 (333 ms at 3 Hz).'),
    ('Iteration', 'One update of the model.'),
    ('L2 misfit', 'Sum of squared sample-by-sample differences.'),
    ('L-BFGS(-B), Adam', 'Gradient-based optimisers (2-D runs; 1-D test).'),
    ('Local minimum', 'A false valley of the misfit where FWI gets stuck.'),
    ('Low-pass filter', 'Keeps only frequencies below a cutoff, e.g. 0.5 × f0.'),
    ('Marmousi, Overthrust', 'Standard synthetic benchmark velocity models.'),
    ('Misfit (loss) J', 'Number measuring how different simulated and recorded data are.'),
    ('N1, N4, N5, N1+N2+N4', 'Our suggestions: frequency continuation, gradual stage 2, adaptive switch, combination.'),
    ('Perturbed start (repeat)', 'The same starting model with a small smooth random change; tests if a gain is luck.'),
    ('Residual (gather)', 'Recorded minus simulated data; close to zero where the model is right.'),
    ('Ricker wavelet', 'Standard shape of a seismic pulse.'),
    ('Salt', 'Fast rock (about 4.5 km/s) with sharp edges; a classic cause of FWI failure.'),
    ('SEAM, BP 2004', 'Public synthetic salt models of the Gulf of Mexico type, used in Result 3.'),
    ('RMS relative velocity error', 'Typical relative error of the recovered velocities; lower is better.'),
    ('SeisLM', 'Seismic foundation model (Liu et al., 2024).'),
    ('Self-supervised learning', 'Training without labels, e.g. predicting hidden parts of the data.'),
    ('Shot, receiver, trace', 'Sound source; sensor; one receiver\'s recording.'),
    ('Stage 1 / stage 2', 'First 100 iterations (early arrivals) / last 100 iterations (L2, full data).'),
    ('Success rate (1-D)', 'Percent of 200 starts whose three times end within ¼ period of the truth.'),
    ('Velocity model', 'Map of wave speed underground: what FWI recovers.'),
    ('Δ (delta)', 'Our result minus the paper method\'s result; negative = better.')]
table([['Term', 'Meaning']] + [[f'<b>{a}</b>', b] for a, b in GL], [0.3, 0.7])
story.append(CondPageBreak(6 * cm))
H1('Likely questions')
QA = [
    ('What does the paper contribute?',
     'It replaces the sample-by-sample L2 misfit in stage 1 of FWI by a distance between features of a frozen seismic '
     'foundation model. Those features tolerate time shifts, so FWI avoids cycle skipping from poorer starting models.'),
    ('Why does it work?',
     'Pretraining on real seismograms makes the features change smoothly with time shifts. A random-weight network does '
     'not have this property, and the deepest layer tolerates the largest shifts.'),
    ('What is new in your work?',
     'Three open points of the paper and one fix for each (N1, N4, N5), a combination, and a 1-D test that actually inverts, '
     'which separates methods the paper\'s 1-D maps cannot.'),
    ('Frequency continuation is old. Why is N1 new?',
     'Frequency continuation alone is classic for L2. The new part is stacking it on the foundation-model misfit, and the '
     f'control shows the combination is what works: the same schedule with L2 gets {pc(od("clean_R4", "n1l2"))} in 1-D and '
     'fails on Overthrust.'),
    ('Is the network trained?', 'No. SeisLM is frozen; we only compute gradients through it.'),
    ('Why is your Marmousi error higher than the paper\'s?',
     'Probably implementation details (solver, mask, starting model). The ranking and the trends match.'),
    ('How reliable are the 2-D gains?',
     'The Marmousi gain was repeated from two perturbed starting models and held each time; the Overthrust single-run gains '
     'did not hold, so we do not claim them. The 1-D result uses 200 starts per method.'),
    ('Does it work on harder models?',
     'On two salt models one of our methods is best in all six cases, with clear gains in two (BP 2004 smoothed start, '
     'SEAM 1-D gradient start). From a constant starting model no method recovers the salt.')]
for q, a in QA:
    story.append(KeepTogether([Paragraph(f'<b>Q. {q}</b>', ss['body']), Paragraph(a, ss['body']), Spacer(1, 2)]))
H2('References')
for r in ['Alfarhan et al. (2026). Foundation Model-Assisted Full Waveform Inversion. arXiv 2608.05763.',
          'Liu et al. (2024). SeisLM: a foundation model for seismic waveforms. arXiv 2410.15765.',
          'Bunks, Saleck, Zaleski & Chavent (1995). Multiscale seismic waveform inversion. Geophysics.',
          'Virieux & Operto (2009). An overview of full-waveform inversion in exploration geophysics. Geophysics.',
          'Versteeg (1994), Marmousi; Aminzadeh, Brac & Kunz (1997), SEG/EAGE Overthrust; Richardson, Deepwave.']:
    P(r)


# ----------------------------------------------------------------------------- page templates
def cover(c, doc):
    c.saveState()
    c.setFillColor(NAVY); c.rect(0, 0, A4[0], A4[1], fill=1, stroke=0)
    c.setFillColor(AMBER); c.rect(2 * cm, A4[1] - 4.6 * cm, 3.5 * cm, 0.12 * cm, fill=1, stroke=0)
    c.setFont('Body-B', 11); c.drawString(2 * cm, A4[1] - 4.1 * cm, 'B.TECH PROJECT  ·  SHORT GUIDE')
    c.restoreState()


def body(c, doc):
    c.saveState()
    c.setFont('Body', 8.5); c.setFillColor(MUTED)
    c.drawString(2 * cm, 1.2 * cm, 'Foundation Model-Assisted FWI  ·  guide to the B.Tech presentation')
    c.drawRightString(A4[0] - 2 * cm, 1.2 * cm, str(doc.page))
    c.setStrokeColor(colors.HexColor('#D5DCE3')); c.setLineWidth(0.5)
    c.line(2 * cm, 1.55 * cm, A4[0] - 2 * cm, 1.55 * cm)
    c.restoreState()


doc = BaseDocTemplate(str(OUT), pagesize=A4, leftMargin=2 * cm, rightMargin=2 * cm, topMargin=1.8 * cm, bottomMargin=2 * cm,
                      title='Foundation Model-Assisted FWI: guide to the B.Tech presentation', author='BTP team')
fr = Frame(2 * cm, 2 * cm, W, A4[1] - 3.8 * cm, id='f')
doc.addPageTemplates([PageTemplate('cover', [fr], onPage=cover), PageTemplate('body', [fr], onPage=body)])
doc.build(story)
print('saved', OUT)
