"""Slide-by-slide explainer for outputs/FM_FWI_BTP_Presentation.pptx, in simple English, with questions and answers.

Output: outputs/FM_FWI_Presentation_Explainer.pdf. Slide pictures: outputs/presentation_slides/slideN.png (exported
from the deck with PowerPoint). Numbers are read from the saved runs, the same way the deck reads them.
Run:  python reporting/build_presentation_explainer.py
"""
import json
from pathlib import Path
from PIL import Image as PILImage
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import cm
from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfbase.pdfmetrics import registerFontFamily
from reportlab.platypus import (SimpleDocTemplate, Paragraph, Spacer, Image, Table, TableStyle, ListFlowable, ListItem,
                                PageBreak, KeepTogether, CondPageBreak)

ROOT = Path(__file__).resolve().parents[1]
RUNS, SL = ROOT / 'outputs/runs', ROOT / 'outputs/presentation_slides'
OUT = ROOT / 'outputs/FM_FWI_Presentation_Explainer.pdf'

F_ = 'C:/Windows/Fonts/'
for n, f in [('Body', 'calibri.ttf'), ('Body-B', 'calibrib.ttf'), ('Body-I', 'calibrii.ttf'), ('Body-BI', 'calibriz.ttf'),
             ('Head', 'cambriab.ttf')]:
    pdfmetrics.registerFont(TTFont(n, F_ + f))
registerFontFamily('Body', normal='Body', bold='Body-B', italic='Body-I', boldItalic='Body-BI')
NAVY, TEAL, AMBER, MUTED, PALE, SAND = (colors.HexColor(h) for h in
                                        ['#0F2A43', '#2A9D8F', '#E8A33D', '#5B6B7A', '#E8EEF4', '#FBEFD9'])


# ----------------------------------------------------------------------------- data (same sources as the deck)
def rows(p):
    return [json.loads(l) for l in (Path(p) / 'history.jsonl').read_text().splitlines() if l.strip()]


def fin(p):
    return [r for r in rows(p) if r['type'] == 'segment_end' and r['seg'] == 's2'][-1]['rms_rel']


def start(p):
    return [r for r in rows(p) if r['type'] == 'iter'][0]['rms_rel']


G = {f'{c}_{k}': fin(RUNS / f'{c}_{k}') for c in ['marm', 'ot']
     for k in ['l2', 'seislm', 'hybrid', 'r2_n1', 'r2_n2', 'r2_n4', 'r2_n5', 'r2_n124', 'r2_n1l2',
               'rep_seislm_s1', 'rep_seislm_s2', 'rep_n124_s1', 'rep_n124_s2']}
G0 = {c: start(RUNS / f'{c}_l2') for c in ['marm', 'ot']}
ONED = json.loads((RUNS / 'diagnostics/oned_r2.json').read_text())['results']
od = lambda k: ONED['clean_R4'][k]['success']
SALT = lambda c, st, m: fin(ROOT / f'outputs/runs_{c}' / f'{c}_{st}_{m}')
SALT0 = lambda c, st: start(ROOT / f'outputs/runs_{c}' / f'{c}_{st}_l2')
f3 = lambda x: f'{x:.3f}'
pc = lambda v: f'{100 * v:.1f}'.rstrip('0').rstrip('.') + ' %'

# ----------------------------------------------------------------------------- styles and helpers
ss = {
    'title': ParagraphStyle('t', fontName='Head', fontSize=26, leading=33, textColor=NAVY, alignment=TA_CENTER),
    'sub': ParagraphStyle('s', fontName='Body', fontSize=13, leading=18, textColor=MUTED, alignment=TA_CENTER),
    'h1': ParagraphStyle('h1', fontName='Head', fontSize=17, leading=22, textColor=NAVY, spaceAfter=6),
    'h2': ParagraphStyle('h2', fontName='Body-B', fontSize=12.5, leading=16, textColor=TEAL, spaceBefore=8, spaceAfter=3),
    'body': ParagraphStyle('b', fontName='Body', fontSize=11, leading=15, alignment=TA_JUSTIFY, spaceAfter=5),
    'bl': ParagraphStyle('bl', fontName='Body', fontSize=11, leading=14.6),
    'small': ParagraphStyle('sm', fontName='Body', fontSize=10.2, leading=13.4),
    'q': ParagraphStyle('q', fontName='Body-B', fontSize=11.2, leading=15, textColor=NAVY, spaceBefore=7, spaceAfter=2),
    'cap': ParagraphStyle('c', fontName='Body-I', fontSize=9.2, leading=12, textColor=MUTED, alignment=TA_CENTER),
    'cell': ParagraphStyle('cell', fontName='Body', fontSize=10, leading=12.6),
    'cellh': ParagraphStyle('cellh', fontName='Body-B', fontSize=10, leading=12.6, textColor=colors.white),
}
W = A4[0] - 4.2 * cm
story = []
P = lambda t, s='body': story.append(Paragraph(t, s if isinstance(s, ParagraphStyle) else ss[s]))


def bullets(items, style='bl'):
    story.append(ListFlowable([ListItem(Paragraph(i, ss[style]), leftIndent=14, value='•') for i in items],
                              bulletType='bullet', start='•', leftIndent=14, bulletFontName='Body', bulletFontSize=10,
                              spaceAfter=4))
    story.append(Spacer(1, 4))


def box(title, lines, color=PALE):
    inner = [Paragraph(f'<b>{title}</b>', ss['small'])] + [Paragraph(l, ss['small']) for l in lines]
    t = Table([[inner]], colWidths=[W])
    t.setStyle(TableStyle([('BACKGROUND', (0, 0), (-1, -1), color), ('LEFTPADDING', (0, 0), (-1, -1), 9),
                           ('RIGHTPADDING', (0, 0), (-1, -1), 9), ('TOPPADDING', (0, 0), (-1, -1), 6),
                           ('BOTTOMPADDING', (0, 0), (-1, -1), 6)]))
    story.append(KeepTogether([t, Spacer(1, 8)]))


def table(rows_, widths):
    data = [[Paragraph(str(c), ss['cellh'] if i == 0 else ss['cell']) for c in r] for i, r in enumerate(rows_)]
    t = Table(data, colWidths=[w * W for w in widths])
    t.setStyle(TableStyle([('BACKGROUND', (0, 0), (-1, 0), NAVY), ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
                           ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#EEF2F6')]),
                           ('LINEBELOW', (0, 0), (-1, -1), 0.25, colors.HexColor('#D5DCE3')),
                           ('TOPPADDING', (0, 0), (-1, -1), 3), ('BOTTOMPADDING', (0, 0), (-1, -1), 3)]))
    story.append(KeepTogether([t, Spacer(1, 8)]))


def slide(n, heading, width=0.74):
    story.append(PageBreak())
    story.append(Paragraph(f'Slide {n}: {heading}', ss['h1']))
    im = PILImage.open(SL / f'slide{n}.png'); w = W * width; h = w * im.height / im.width
    pic = Table([[Image(str(SL / f'slide{n}.png'), width=w, height=h)]], colWidths=[w + 2])
    pic.setStyle(TableStyle([('BOX', (0, 0), (-1, -1), 0.6, colors.HexColor('#C9D3DD')), ('LEFTPADDING', (0, 0), (-1, -1), 0),
                             ('RIGHTPADDING', (0, 0), (-1, -1), 0), ('TOPPADDING', (0, 0), (-1, -1), 0),
                             ('BOTTOMPADDING', (0, 0), (-1, -1), 0)]))
    story.append(pic); story.append(Spacer(1, 8))


H2 = lambda t: story.append(Paragraph(t, ss['h2']))

# ============================================================================= cover + how to use
story.append(Spacer(1, 3.2 * cm))
P('B.Tech Project — Presentation Explainer', ParagraphStyle('k', fontName='Body-B', fontSize=12, textColor=TEAL,
                                                            alignment=TA_CENTER))
story.append(Spacer(1, 0.5 * cm))
P('Foundation Model-Assisted Full Waveform Inversion:<br/>Reproduction, Extensions and Tests on Salt Models', 'title')
story.append(Spacer(1, 0.6 * cm))
P('A slide-by-slide guide to the 11-slide presentation, in simple English,<br/>with likely questions and their answers',
  'sub')
story.append(Spacer(1, 2.2 * cm))
P('Nitin Nigam (23125024)  ·  Ishit Kalra (23125014)<br/>Supervisor: Prof. Simanchal Padhy<br/>'
  'Mehta Family School of Data Science &amp; Artificial Intelligence, IIT Roorkee<br/>November 2026', 'sub')

story.append(PageBreak())
story.append(Paragraph('How to use this guide', ss['h1']))
P('For each slide you will find a picture of the slide, an explanation of <b>what it says</b>, the <b>meaning of every '
  'figure and number</b>, and the <b>key words</b> you may need to define. The last part lists <b>questions</b> the '
  'audience may ask, with short answers. All numbers come from our saved results, the same numbers that are on the '
  'slides.')
H2('The talk in one paragraph')
P('Full waveform inversion (FWI) finds the speed of seismic waves under the ground by making simulated recordings match '
  'real ones. Its usual way of comparing recordings (L2) fails when the starting guess is poor: this is called <b>cycle '
  'skipping</b>. A 2026 paper by Alfarhan et al. compares recordings through a pretrained AI model for seismic data '
  '(SeisLM) instead. We rebuilt that method ourselves, confirmed that it works, proposed small changes to make it more '
  'reliable, and tested everything on two hard salt models. Our main ideas are to <b>start with low frequencies</b> '
  '(N1) and to <b>switch between the two stages more carefully</b> (N4, N5).')
H2('The structure of the talk')
table([['Part', 'Slides', 'What it covers'],
       ['Problem', '2', 'What FWI is and why it fails from a poor starting model'],
       ['Methods', '3-6', 'The paper\'s idea, why it works, our reproduction, and our own changes'],
       ['Major findings', '7-10', '1-D test, 2-D tests, and the salt models'],
       ['Close', '11', 'Thank you and questions']], [0.2, 0.12, 0.68])
H2('Measures used on the slides')
bullets([
    '<b>Final error</b> (all 2-D numbers): the <b>RMS relative velocity error</b>. It is the typical size of the mistake in '
    'the recovered velocities, as a fraction of the true velocity, below the sea water. 0.10 means the velocities are off '
    'by about 10 % on average. <b>Lower is better.</b>',
    '<b>Success rate</b> (the 1-D test only): the share of random starting guesses that end at the right answer. '
    '<b>Higher is better.</b>',
    '<b>Period</b>: the time of one full wiggle of the seismic wave. "4 periods off" means the starting guess puts the '
    'wave four wiggles away from where it really is.'])

# ============================================================================= slide 1
slide(1, 'Title')
H2('What the slide says')
P('The title names the topic: <b>foundation model-assisted full waveform inversion</b>. The subtitle gives the three parts '
  'of our work: we <b>reproduced</b> the paper, we made <b>extensions</b> (our own improvements), and we <b>tested on salt '
  'models</b>, which are harder than the paper\'s test models.')
H2('Explained simply')
bullets([
    '<b>Full waveform inversion (FWI)</b>: a method that builds a picture of the rock layers under the ground from '
    'recorded seismic waves.',
    '<b>Foundation model</b>: a large AI model trained once on a huge amount of data, which can then be reused for many '
    'tasks without new training. Here it is <b>SeisLM</b>, a model trained on seismic records.',
    '<b>"Assisted"</b>: the AI model does not replace FWI. It only changes how FWI compares two recordings.'])
box('What to say', ['Introduce yourselves, then the three parts: the problem, the methods, and the main findings.'])

# ============================================================================= slide 2
slide(2, 'Problem: FWI fails when the starting model is poor')
H2('What the slide says')
P('FWI recovers the <b>velocity</b> (wave speed) of the rocks by fitting simulated seismograms to recorded ones. The '
  'standard comparison works sample by sample (the <b>L2 misfit</b>). If the simulated wave arrives more than half a '
  'period too early or too late, it is matched to the wrong peak. This is <b>cycle skipping</b>, and FWI then ends in a '
  'wrong model. A good starting model avoids it, but good starting models are expensive. Our goal: a comparison that '
  'stays reliable from poorer starting models, and clear evidence of when it works.')
H2('The two figures')
bullets([
    '<b>Left, the FWI loop.</b> (1) Start with a guess of the velocity model. (2) Simulate the waves with a computer '
    '(solve the wave equation). (3) Compare the simulated recordings with the real ones using a <b>misfit</b> (a number '
    'that says how different they are). (4) Compute the gradient (which direction to change each velocity to reduce the '
    'misfit) and update the model. Repeat many times.',
    '<b>Right, cycle skipping.</b> Two wiggly signals of the same shape, one shifted in time. When the shift is small, '
    'the misfit points the right way. When the shift is more than half a period, the nearest peak of the simulated '
    'signal lines up with the wrong peak of the recorded one, and the misfit pulls the model the wrong way.'])
H2('Key words')
bullets([
    '<b>Seismogram / trace</b>: the recording of ground motion over time at one receiver.',
    '<b>Velocity model</b>: a map of wave speed in the ground (km/s). This is what FWI is trying to find.',
    '<b>Misfit</b> (or loss): a single number that says how different the simulated and recorded data are.',
    '<b>L2 misfit</b>: the sum of squared differences between the two signals, point by point in time.',
    '<b>Starting model</b>: the first guess. In practice it comes from simpler methods and is usually smooth.'])
box('Why this matters', ['In real surveys a good starting model is often the most expensive part of FWI. A method that '
                         'needs a less accurate start saves time and avoids wrong results.'], SAND)

# ============================================================================= slide 3
slide(3, 'Method: compare seismograms in a foundation model\'s feature space')
H2('What the slide says')
P('Alfarhan et al. (2026) keep FWI exactly the same except for one step: the misfit. Both the simulated and the recorded '
  'traces are passed through the <b>encoder</b> of <b>SeisLM</b>, and the misfit is the difference between the resulting '
  '<b>features</b>, not between the raw samples.')
H2('The figure, step by step')
bullets([
    'Each trace is <b>standardised</b> (scaled to a standard size) and copied into the form SeisLM expects. SeisLM was '
    'trained on three-component earthquake records, so we give it the same kind of input.',
    'The <b>frozen</b> encoder turns each trace into features: many numbers that describe the shape of the signal.',
    'The misfit is the distance between the features of the simulated trace and those of the recorded trace.',
    'Gradients flow back <b>through</b> the encoder to the wave simulation, so the model can be updated as usual.'])
H2('The points on the slide')
bullets([
    '<b>Self-supervised</b>: SeisLM learned from seismic records without labels, by learning to predict hidden parts of '
    'the signals.',
    '<b>Frozen</b>: SeisLM is never trained again in our work. We only use it as a fixed "measuring tool".',
    '<b>Smooth features</b>: when a wave is shifted a little in time, its features change only a little. So the misfit '
    'keeps pointing toward the true answer even when the shift is large.',
    '<b>Two stages</b>: 100 iterations with the feature misfit on the <b>early arrivals</b> (the first energy at each '
    'receiver, which tells about the smooth background), then 100 iterations of L2 on the full data to add detail.',
    '<b>Our code</b>: written from scratch in PyTorch, with the Deepwave GPU wave simulator and the L-BFGS-B optimiser. '
    'We checked our gradients against small numerical changes (finite differences).'])
box('Key words', ['<b>Encoder</b>: the part of an AI model that turns input into features.',
                  '<b>Features</b>: numbers that summarise the important patterns in a signal.',
                  '<b>L-BFGS-B</b>: a standard optimisation method that uses gradients and remembers recent steps.',
                  '<b>Iteration</b>: one update of the model.'])

# ============================================================================= slide 4
slide(4, 'Why it works: one broad basin instead of narrow valleys')
H2('What the slide says')
P('This is a small test from the paper that we reproduced. A trace with <b>two pulses</b> is compared with copies in which '
  'each pulse is shifted in time. The colour shows the misfit for every pair of shifts. The true answer (no shift) is in '
  'the centre.')
H2('Reading the figures')
bullets([
    '<b>L2 (left map)</b>: the low values form a thin cross with false dips around it. The misfit stops rising after '
    'about <b>0.4 period</b> of shift. An optimiser starting further away can roll into a false dip.',
    '<b>Pretrained SeisLM (middle map)</b>: one smooth bowl. The misfit keeps rising over the whole range we tested, '
    '<b>±2.5 periods</b>. From anywhere in this range, going "downhill" leads to the truth.',
    '<b>Random weights (right map)</b>: the same network with random, untrained weights looks like L2. So the good shape '
    'comes from the <b>training</b> of the model, not just from using a neural network.',
    '<b>The cut (right plot)</b>: a slice through the centre of each map, which makes the width of each "valley" easy to '
    'compare.'])
box('In one line', ['The pretrained model turns a bumpy landscape with many traps into one wide bowl, so FWI is much less '
                    'likely to get stuck.'], SAND)
box('Key words', ['<b>Misfit landscape</b>: a map of the misfit value for many possible models.',
                  '<b>Basin / local minimum</b>: a low point. A false (local) minimum traps the optimiser away from the truth.'])

# ============================================================================= slide 5
slide(5, 'Reproduction: L2 cycle-skips, the feature misfit does not')
H2('What the slide says')
P(f'We ran the paper\'s hardest 2-D case: the <b>Overthrust</b> model, starting from a <b>1-D model</b> (velocity changes '
  f'only with depth), whose error is {f3(G0["ot"])}. The curves show the error after each iteration. L2 gets worse and '
  f'ends at {f3(G["ot_l2"])}, worse than its start: this is cycle skipping. The paper\'s method (SeisLM) falls steadily to '
  f'{f3(G["ot_seislm"])}.')
H2('The table on the slide')
table([['Final error', 'L2', 'SeisLM', 'Hybrid'],
       ['Overthrust, ours', f3(G['ot_l2']), f3(G['ot_seislm']), f3(G['ot_hybrid'])],
       ['Overthrust, paper', '≈0.21', '≈0.097', '≈0.135'],
       ['Marmousi, ours', f3(G['marm_l2']), f3(G['marm_seislm']), f3(G['marm_hybrid'])]], [0.34, 0.22, 0.22, 0.22])
bullets([
    '<b>Hybrid</b>: a third option in the paper, a mix of L2 and the SeisLM misfit whose L2 share grows during stage 1.',
    'On Overthrust our numbers follow the paper and are even a little better. The main claim is reproduced.',
    'On <b>Marmousi</b> (a second standard test model) the order is the same (SeisLM better than L2), but our errors are '
    'higher than the paper\'s. Small differences in the set-up that the paper does not fully describe can explain this. '
    'All our methods use exactly the same set-up, so our comparisons are fair.',
    '<b>The model pictures</b> show the true model, the start and the results. With SeisLM the tilted "thrust sheets" '
    '(rock layers pushed over each other) appear; with L2 they do not.'])
box('Key words', ['<b>Overthrust, Marmousi</b>: well-known synthetic (computer-made) test models used to compare FWI '
                  'methods.', '<b>Reproduction</b>: re-doing a published experiment with our own code to check the claim.'])

# ============================================================================= slide 6
slide(6, 'Our methods: one fix for each open point of the paper')
H2('What the slide says')
P('We saw three open points in the paper: stage 1 uses the full frequency range at once, the switch to L2 is sudden, and '
  'the length of stage 1 is fixed by hand. We proposed one change for each. Each change touches only the misfit or the '
  'schedule; the code, data and the budget of 200 iterations stay the same for every method.')
table([['Name', 'What it does', 'Why it should help'],
       ['N1: frequency continuation', 'Stage 1 is run first on low-passed data (0.5, then 0.7, then 1.0 times the '
        'source frequency)', 'Low frequencies have longer periods, so the half-period limit of cycle skipping is wider'],
       ['N4: gradual stage 2', 'The weight moves from the feature misfit to L2 over 50 iterations',
        'A sudden switch can throw away what stage 1 achieved'],
       ['N5: adaptive switch', 'Stage 1 ends by itself when its misfit stops improving',
        'No hand-tuned length; no wasted iterations'],
       ['N1+N2+N4: combination', 'N1 and N4 together, using features of encoder blocks 4-6 (N2)',
        'Joins the useful parts; N2 alone did not help, so it is used only here']], [0.22, 0.41, 0.37])
H2('The figure')
P('The schedule plot shows, for each method, how much weight the feature misfit and L2 get at each iteration, and which '
  'frequencies are used. It makes the difference between a sudden switch, a ramp and an adaptive switch easy to see.')
H2('The checks')
bullets([
    '<b>Control run</b>: N1\'s low-frequency schedule but with plain L2. If the control works as well as N1, the AI model '
    'is not needed. (It does not, see slide 7.)',
    '<b>Tests</b>: a new 1-D inversion test with 200 random starts, the two 2-D models, and two salt models.',
    '<b>Repeats</b>: the same runs from slightly changed (perturbed) starting models, to check that a gain is not luck.'])
box('Key words', ['<b>Low-pass filter</b>: keeps only the low frequencies of a signal.',
                  '<b>Encoder blocks</b>: SeisLM is built from layers (blocks); deeper blocks give more abstract features.',
                  '<b>Source frequency (f0)</b>: the main frequency of the seismic source wave.'])

# ============================================================================= slide 7
slide(7, 'Finding 1 (1-D): frequency continuation recovers every start')
H2('What the slide says')
P('We built a new simple test that really runs an inversion. The unknowns are <b>3 arrival times</b>. We start from 200 '
  'random guesses, up to <b>4 periods</b> away from the truth, and run each method. A start counts as a success if all '
  'three times end within a quarter period of the truth.')
table([['Method', 'Success rate (starts up to 4 periods off)'],
       ['N1 (low frequencies first + SeisLM)', pc(od('n1'))],
       ['N1+N2+N4 (combination)', pc(od('n124'))],
       ['Paper\'s method (SeisLM)', pc(od('seislm'))],
       ['Control (low frequencies first + L2)', pc(od('n1l2'))],
       ['Plain L2', pc(od('l2'))]], [0.6, 0.4])
H2('What it means')
bullets([
    'The paper\'s method already helps a lot compared with L2, but one start in three still fails.',
    'Adding low frequencies first (N1) fixes every start.',
    'Low frequencies with L2 (the control) almost never work. So it is the <b>combination</b> of low frequencies and the '
    'foundation model that removes cycle skipping here. Neither part is enough alone.'])
box('Honest limit', ['This is a simple test with clean data. With noise added, all methods do much worse; it shows the idea, '
                     'not a guarantee for real data.'], SAND)

# ============================================================================= slide 8
pm = 100 * (G['marm_seislm'] - G['marm_r2_n124']) / G['marm_seislm']
slide(8, 'Finding 2 (2-D): a consistent gain on Marmousi')
H2('What the slide says')
P(f'On Marmousi the combination N1+N2+N4 ends at {f3(G["marm_r2_n124"])} against {f3(G["marm_seislm"])} for the paper\'s '
  f'method, about {pm:.0f} % lower. We repeated both from two perturbed starting models, and the combination was better '
  'every time.')
table([['Marmousi final error', 'Original start', 'Perturbed start 1', 'Perturbed start 2'],
       ['Paper\'s method', f3(G['marm_seislm']), f3(G['marm_rep_seislm_s1']), f3(G['marm_rep_seislm_s2'])],
       ['N1+N2+N4', f3(G['marm_r2_n124']), f3(G['marm_rep_n124_s1']), f3(G['marm_rep_n124_s2'])]],
      [0.31, 0.23, 0.23, 0.23])
H2('The figures')
bullets([
    '<b>Left, error curves</b>: error against iteration for each method on both 2-D models. The dashed line marks the '
    'switch from stage 1 to stage 2.',
    '<b>Right, repeats</b>: bars of the final error from the three starting models for the paper\'s method, N5 and the '
    'combination.'])
H2('Overthrust and the control')
bullets([
    f'On Overthrust the single runs are very close (N4 {f3(G["ot_r2_n4"])} against {f3(G["ot_seislm"])}). In the repeats '
    f'the gain does not hold (for example {f3(G["ot_rep_n124_s1"])} against {f3(G["ot_rep_seislm_s1"])}), so we do '
    '<b>not</b> claim an Overthrust gain.',
    f'The control (low frequencies with L2) fails on Overthrust ({f3(G["ot_r2_n1l2"])}), so on hard models the foundation-'
    'model misfit is essential.'])
box('Key word', ['<b>Perturbed starting model</b>: the same starting model with a small, smooth random change (about 3 %). '
                 'If a method wins from several such starts, the win is not luck.'])

# ============================================================================= slide 9
slide(9, 'Finding 3 (salt models): our methods best in all 6 cases')
H2('Why salt?')
P('Salt is fast rock (about 4.5 km/s) with sharp edges. Waves bend around it, so simulated and recorded waves can be far '
  'apart and cycle skipping is likely. Zhao et al. (2022) showed that standard FWI fails on such models. We repeated '
  'their kind of test with all our methods.')
H2('The set-up')
bullets([
    '<b>Models</b>: <b>SEAM</b> Phase I (the salt model Zhao et al. used) and <b>BP 2004</b> (its Gulf of Mexico part). '
    'Zhao et al.\'s Gulf of Mexico model is not public, so BP 2004 replaces it.',
    '<b>Like Zhao et al.</b>: 22 km wide sections, 37.5 m grid, 4 Hz source, 40 shots, 8 s recordings.',
    '<b>Three starting models</b>: <b>constant</b> velocity below the sea floor (very poor), a <b>1-D</b> model that '
    'increases with depth, and a <b>smoothed</b> version of the true model (good).',
    '<b>Runs</b>: 5 methods × 3 starts × 2 models = 30 inversions.'])
rws = [['Case', 'Start error', 'L2', 'Paper', 'Best of ours']]
for c, cn in [('seam', 'SEAM'), ('bp2004', 'BP 2004')]:
    for st, sn in [('const', 'constant'), ('lin', '1-D'), ('smooth', 'smoothed')]:
        best = min([('n4', 'N4'), ('n5', 'N5'), ('n124', 'N1+N2+N4')], key=lambda m: SALT(c, st, m[0]))
        rws.append([f'{cn}, {sn}', f3(SALT0(c, st)), f3(SALT(c, st, 'l2')), f3(SALT(c, st, 'seislm')),
                    f'{f3(SALT(c, st, best[0]))} ({best[1]})'])
table(rws, [0.24, 0.16, 0.14, 0.14, 0.32])
H2('What it means')
bullets([
    '<b>The paper\'s idea holds on salt</b>: SeisLM beats L2 in 5 of 6 cases.',
    '<b>One of our methods is best in every case.</b> Two gains are clear: BP 2004 from the smoothed start (about 11 % '
    'lower) and SEAM from the 1-D start, where L2 even ends worse than it started. The other four are very small '
    'differences, close to ties.',
    '<b>Limit</b>: from the constant start no method recovers the salt; the error hardly changes. On BP 2004 from the 1-D '
    'start every method ends a little worse than its start.'])
box('Reading the bar chart', ['Each group of bars is one model and starting model; each bar is one method; the dashed line '
                              'is the starting error. A bar below the line means the method improved the model.'])

# ============================================================================= slide 10
slide(10, 'Finding 3: what the models and data residuals show')
H2('Left: the velocity models')
P(f'BP 2004 from the smoothed start. The four panels show the true model (top left), the starting model (top right), '
  f'the paper\'s result (bottom left) and our N1+N2+N4 result (bottom right). Distance and depth are in km. Our result recovers the salt body (the fast, red region) more completely: error {f3(SALT("bp2004", "smooth", "n124"))} '
  f'against {f3(SALT("bp2004", "smooth", "seislm"))}.')
H2('Right: shot gathers and residuals')
bullets([
    'A <b>shot gather</b> is the set of traces recorded by all receivers for one source (shot). Time goes down, receiver '
    'position goes across.',
    'Columns: the recorded data; the simulated data at the start; the <b>residual</b> at the start; the simulated data at '
    'the end; the residual at the end.',
    '<b>Residual</b> = recorded minus simulated. Where the model is right, the residual is close to zero (grey).',
    'At the start, the salt reflections are missing from the simulated data, so they show up in the residual. At the end '
    'they are largely fitted and the residual is much weaker. The red number gives the residual size relative to the '
    'data.'])
box('Why show residuals?', ['A lower model error needs the true model, which we only have for synthetic tests. Residuals '
                            'can also be checked on real data, so they show that the method works in a way a field '
                            'geophysicist would accept.'], SAND)

# ============================================================================= slide 11
slide(11, 'Thank you')
P('The closing slide repeats the names, the supervisor and the school. Use it to sum up in one or two sentences before '
  'questions:')
box('Closing summary', [
    'The paper\'s idea works: the foundation-model misfit avoids the cycle skipping that breaks L2.',
    'Our low-frequency start (N1) and smoother switch (N4, N5) make it more reliable: 100 % success in 1-D, a consistent '
    'gain on Marmousi, and the best result on both salt models.',
    'Very poor starts (constant velocity around salt) are still unsolved.'], SAND)

# ============================================================================= Q&A
story.append(PageBreak())
story.append(Paragraph('Questions and answers', ss['h1']))
P('Likely questions from the audience, with short answers in simple words.')
QA = [
    ('What is FWI in one sentence?',
     'A method that finds the wave speed inside the earth by changing a computer model until its simulated seismic '
     'recordings match the real ones.'),
    ('What exactly is cycle skipping?',
     'Seismic signals are wiggles. If the simulated wiggle is more than half a period away from the recorded one, the '
     'comparison lines up the wrong peaks and pushes the model in the wrong direction. FWI then settles on a wrong model.'),
    ('What is SeisLM, and why not train our own network?',
     'SeisLM is a foundation model trained on a large set of seismic records without labels. Training our own would need '
     'a huge dataset and time. The paper\'s point is that a model trained once can be reused as is.'),
    ('Why is SeisLM kept frozen?',
     'We only need it as a fixed measuring tool that makes the comparison smooth. Training it inside FWI would change the '
     'tool while we use it and could make it learn to hide differences.'),
    ('How do gradients pass through SeisLM?',
     'The encoder is a normal neural network, so PyTorch can compute how the features change with the input trace. That '
     'gradient is passed to the wave simulator, which gives the gradient for each velocity in the model.'),
    ('Why are there two stages? Why use L2 at the end?',
     'The feature misfit is good at getting the large-scale model right without cycle skipping, but it is less precise. '
     'Once the model is close, L2 is safe and adds fine detail.'),
    ('How do you know the benefit comes from pretraining?',
     'The same network with random weights gives a bumpy landscape like L2 (slide 4). Only the trained network gives the '
     'broad bowl.'),
    ('What does the error number mean?',
     'It is the RMS relative velocity error below the sea water: the typical size of the velocity mistake as a fraction '
     'of the true velocity. 0.10 means about 10 % off on average. Lower is better.'),
    ('Why are your Marmousi errors higher than the paper\'s?',
     'Some details of the paper\'s set-up are not fully described, so our set-up is not identical. The order of the '
     'methods is the same as in the paper, and all our methods share one set-up, so our comparisons are fair.'),
    ('Why do low frequencies help?',
     'A low frequency has a long period. Cycle skipping happens beyond half a period, so a longer period allows a larger '
     'mistake in the starting model. Once the low frequencies have fixed the large-scale model, the higher ones add '
     'detail.'),
    ('Why do you need the control run?',
     'Low frequencies are a known trick on their own. The control uses them with plain L2. It fails (1.5 % in 1-D), which '
     'shows that our gain needs the foundation model too.'),
    ('Is a 4 % gain on Marmousi important?',
     'It is small, but it is consistent: the combination wins from all three starting models. A small gain that always '
     'appears is more convincing than a large gain seen once.'),
    ('Why do you not claim a gain on Overthrust?',
     'The single runs were very close, and in the repeats the gain did not hold. We report only what held up.'),
    ('What is N2, and why is it not shown on its own?',
     'N2 compares features from deeper encoder blocks (4-6). On its own it did not improve the results, so we use it only '
     'inside the combination N1+N2+N4.'),
    ('Why BP 2004 instead of the Gulf of Mexico model used by Zhao et al.?',
     'That model is not publicly available. BP 2004 is a public benchmark with a similar Gulf of Mexico type salt body.'),
    ('Why does nothing work from the constant starting model?',
     'It is too far from the truth: there is no information about where the salt is. FWI only makes local improvements, '
     'so it cannot jump to a model with salt. Zhao et al. used global search methods for such cases; that is a direction '
     'for future work.'),
    ('Did you use real field data?',
     'No. All models are synthetic benchmarks, because only then do we know the true model and can measure the error. '
     'Testing on a real marine line with well data is the natural next step.'),
    ('Where did you run the experiments?',
     'On the GPU cluster of IIT Roorkee, with our own PyTorch code. All methods used the same code, data and 200-iteration '
     'budget.'),
    ('How was the work divided between the two of you?',
     'Nitin Nigam: the Overthrust and SEAM models, N4 and N5, and the repeats test. Ishit Kalra: the Marmousi and BP 2004 '
     'models, N1 and N2, and the 1-D test. The code and the combined method N1+N2+N4 were joint work.'),
    ('What would you do next?',
     'Repeat the salt runs from several starts, add noise and wavelet errors, test a 3-D model, combine the method with a '
     'global search for very poor starts, and try a real marine line with wells.'),
]
for q, a in QA:
    story.append(KeepTogether([Paragraph(f'Q. {q}', ss['q']), Paragraph(a, ss['body'])]))


def on_page(c, d):
    if d.page > 1:
        c.saveState(); c.setFont('Body', 8.5); c.setFillColor(MUTED)
        c.drawString(2.1 * cm, 1.2 * cm, 'Presentation explainer · Foundation Model-Assisted FWI')
        c.drawRightString(A4[0] - 2.1 * cm, 1.2 * cm, str(d.page)); c.restoreState()


doc = SimpleDocTemplate(str(OUT), pagesize=A4, leftMargin=2.1 * cm, rightMargin=2.1 * cm, topMargin=1.8 * cm,
                        bottomMargin=1.9 * cm, title='Presentation Explainer — Foundation Model-Assisted FWI',
                        author='Nitin Nigam, Ishit Kalra')
doc.build(story, onFirstPage=on_page, onLaterPages=on_page)
print('wrote', OUT)
