"""Final presentation (11 slides): problem statement, methods (brief), major findings.

Output: outputs/FM_FWI_BTP_Presentation.pptx. Numbers are read from the saved runs; figures from outputs/*.
Run with the deck venv:  python reporting/build_presentation.py
(needs the figures made by explainer_figs.py, build_deck_12.py and build_report.py)
"""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from deck_helpers import *          # noqa: F401,F403  (prs, new, title, text, bullets, card, badge, box, table, picture, ...)
import deck_helpers as H

ROOT = Path(__file__).resolve().parents[1]
RUNS, DF, EF, RF, FG = (ROOT / 'outputs/runs', ROOT / 'outputs/deck_figures', ROOT / 'outputs/explainer_figs',
                        ROOT / 'outputs/report_figs', ROOT / 'outputs/figures')
OUT = ROOT / 'outputs/FM_FWI_BTP_Presentation.pptx'
H.PAGE[0] = 0


def hist(p):
    rows = [json.loads(l) for l in (Path(p) / 'history.jsonl').read_text().splitlines() if l.strip()]
    return [r for r in rows if r['type'] == 'iter'], [r for r in rows if r['type'] == 'segment_end']


def fin(p, stage='s2'):
    seg = hist(p)[1]
    s = [r for r in seg if (r['seg'] == stage if stage == 's2' else r['seg'].startswith('s1'))]
    return s[-1]['rms_rel']


G = {f'{c}_{k}': fin(RUNS / f'{c}_{k}') for c in ['marm', 'ot']
     for k in ['l2', 'seislm', 'hybrid', 'r2_n4', 'r2_n5', 'r2_n124', 'r2_n1l2',
               'rep_seislm_s1', 'rep_seislm_s2', 'rep_n124_s1', 'rep_n124_s2']}
ONED = json.loads((RUNS / 'diagnostics/oned_r2.json').read_text())['results']
od = lambda c, k: ONED[c][k]['success']
SM = [('l2', 'L2'), ('seislm', 'SeisLM (paper)'), ('n4', 'N4'), ('n5', 'N5'), ('n124', 'N1+N2+N4')]
SALT = {}
for c in ['seam', 'bp2004']:
    for st in ['const', 'lin', 'smooth']:
        for m, _ in SM:
            p = ROOT / f'outputs/runs_{c}' / f'{c}_{st}_{m}'
            SALT[(c, st, m)] = (hist(p)[0][0]['rms_rel'], fin(p))
sf = lambda c, st, m: SALT[(c, st, m)][1]
f3 = lambda x: f'{x:.3f}'
NOTES = []

# 1 Title -------------------------------------------------------------------------------------------
s = new(dark=True, layout=L_BLANK, number=False)
text(s, 0.8, 0.9, 8, 0.4, 'B.TECH PROJECT PRESENTATION', size=14, bold=True, color=AMBER, name='Kicker')
text(s, 0.8, 1.55, 11.8, 1.9, 'Foundation Model-Assisted Full Waveform Inversion', size=42, color=WHITE, font=HEAD, bold=True,
     name='Title')
text(s, 0.8, 3.15, 11.6, 0.9, 'Reproduction, extensions and tests on salt models', size=22, color='C9D6E2', name='Subtitle')
ln = s.shapes.add_connector(1, Inches(0.85), Inches(4.2), Inches(4.0), Inches(4.2)); ln.line.color.rgb = rgb(AMBER); ln.line.width = Pt(2)
text(s, 0.8, 4.45, 11, 1.9, ['Nitin Nigam (23125024)  ·  Ishit Kalra (23125014)',
                             'Supervisor: Prof. Simanchal Padhy',
                             'Mehta Family School of Data Science & Artificial Intelligence, IIT Roorkee  ·  November 2026'],
     size=16, color='C9D6E2', spacing=8)
NOTES.append('Good morning. We present our B.Tech project on foundation model-assisted full waveform inversion: we '
             'reproduced a 2026 paper, proposed extensions, and tested everything on harder salt models. The talk has three '
             'parts: the problem, the methods, and the main findings.')

# 2 Problem statement -----------------------------------------------------------------------------
s = new()
title(s, 'Problem: FWI fails when the starting model is poor',
      'Full waveform inversion (FWI) recovers subsurface velocity by fitting simulated to recorded seismograms', kicker='Problem statement')
picture(s, EF / 'fwi_loop.png', 0.6, 1.65, w=6.2, name='FWI loop')
picture(s, EF / 'cycle_skip.png', 0.6, 3.75, w=7.4, name='Cycle skipping')
card(s, 8.3, 1.7, 4.45, 5.15, fill='FBEFD9')
text(s, 8.5, 1.82, 4.1, 0.45, 'Problem statement', size=18, bold=True, color=NAVY, font=HEAD)
bullets(s, 8.5, 2.35, 4.1, 4.4, [
    'Standard FWI compares traces sample by sample (L2 misfit)',
    [('Cycle skipping: ', {'bold': True}), ('if predicted arrivals are more than ½ period off, the wrong peak is matched '
                                             'and FWI converges to a wrong model', {})],
    'Good starting models are expensive to build',
    [('Goal: ', {'bold': True}), ('a misfit that stays reliable from poorer starts, and evidence of when it works', {})]],
        size=14, gap=9)
NOTES.append('FWI estimates the velocity model by repeatedly simulating waves, comparing them with the recordings and '
             'updating the model with gradients. The standard comparison is sample by sample. Its weakness is cycle '
             'skipping: when a simulated arrival is more than half a period off, the misfit pulls it to the wrong peak, as '
             'the curves on the right show, and the inversion ends in a wrong model. So everything depends on a good '
             'starting model, which is expensive. Our problem: make FWI reliable from poorer starts.')

# 3 Method of the paper ---------------------------------------------------------------------------
s = new()
title(s, 'Method: compare seismograms in a foundation model\'s feature space',
      'Alfarhan et al. (2026): frozen SeisLM encoder as the misfit; rest of FWI unchanged', kicker='Methods')
picture(s, EF / 'architecture.png', 0.55, 1.62, w=7.6, name='Architecture')
card(s, 8.45, 1.7, 4.3, 5.15)
bullets(s, 8.62, 1.85, 4.0, 4.9, [
    [('SeisLM: ', {'bold': True}), ('seismic foundation model, self-supervised on earthquake records', {})],
    [('Frozen: ', {'bold': True}), ('no training; gradients pass through it to the wave-equation adjoint', {})],
    [('Features ', {'bold': True}), ('change smoothly with time shifts, so the misfit keeps pointing to the truth', {})],
    [('Two stages: ', {'bold': True}), ('100 iterations feature misfit on early arrivals, then 100 iterations L2', {})],
    [('Our code: ', {'bold': True}), ('PyTorch + Deepwave (GPU) + L-BFGS-B, written from scratch, gradients verified', {})]],
        size=13.5, gap=8)
NOTES.append('The paper replaces the sample-by-sample misfit with a distance between features of SeisLM, a seismic '
             'foundation model pretrained without labels. Each trace is standardised, copied into three channels and '
             'passed through the frozen encoder. We only differentiate through it, so the rest of FWI stays the same. We '
             'implemented everything ourselves on GPU and checked the gradients against finite differences.')

# 4 Why it works ----------------------------------------------------------------------------------
s = new()
title(s, 'Why it works: one broad basin instead of narrow valleys',
      'Misfit of a two-pulse trace when each pulse is shifted (our reproduction of the paper\'s 1-D test)', kicker='Methods')
picture(s, DF / 'fig3_row.png', 0.55, 1.62, w=7.9, name='Landscapes')
picture(s, DF / 'oned_cut.png', 8.6, 1.62, w=4.2, name='Cut')
card(s, 0.6, 5.05, 12.15, 1.85, fill=PALE)
bullets(s, 0.8, 5.15, 11.8, 1.7, [
    [('L2: ', {'bold': True}), ('thin cross with false dips; the misfit stops rising after about 0.4 period', {})],
    [('Pretrained SeisLM: ', {'bold': True}), ('one smooth bowl; keeps rising over the whole ±2.5 periods tested', {})],
    [('Random weights: ', {'bold': True}), ('behaves like L2, so the benefit comes from pretraining', {})]], size=14, gap=4)
NOTES.append('This is why it works. Each map shows the misfit for every pair of shifts of two pulses; the truth is the '
             'centre. L2 has a thin cross and false dips, so descent gets stuck. Pretrained features give one smooth bowl. '
             'The same network with random weights looks like L2, so the effect comes from pretraining. The cut on the '
             'right quantifies it.')

# 5 Reproduction ----------------------------------------------------------------------------------
s = new()
title(s, 'Reproduction: L2 cycle-skips, the feature misfit does not',
      '2-D Overthrust from a 1-D starting model (error 0.172): the hardest 2-D case of the paper', kicker='Methods')
picture(s, DF / 'ot_err.png', 0.55, 1.62, w=5.3, name='Overthrust curves')
picture(s, DF / 'ot_models3.png', 6.1, 1.62, h=3.95, name='Overthrust models')
rows = [('Final error', 'L2', 'SeisLM', 'Hybrid'),
        ('Overthrust, ours', f3(G['ot_l2']), f3(G['ot_seislm']), f3(G['ot_hybrid'])),
        ('Overthrust, paper', '≈0.21', '≈0.097', '≈0.135'),
        ('Marmousi, ours', f3(G['marm_l2']), f3(G['marm_seislm']), f3(G['marm_hybrid']))]
table(s, 0.6, 5.3, [2.0, 1.05, 1.05, 1.05], rows, rh=0.38, size=12, bold_cells={(1, 2)})
card(s, 6.1, 5.75, 6.65, 1.15, fill=PALE)
text(s, 6.28, 5.82, 6.3, 1.05, [[('Main claim reproduced: ', {'bold': True}),
                                 (f'L2 ends worse than it started ({f3(G["ot_l2"])}); the feature misfit recovers the thrust '
                                  f'sheets ({f3(G["ot_seislm"])}, paper ≈0.097).', {})]], size=13)
NOTES.append(f'On Overthrust, starting from a model that only increases with depth, L2 gets worse during stage 1 and '
             f'ends at {f3(G["ot_l2"])}, worse than the start: cycle skipping. The feature misfit falls steadily to '
             f'{f3(G["ot_seislm"])}, and the thrust sheets appear in the model. Our numbers match or beat the paper on '
             f'Overthrust; on Marmousi the trend matches but our errors are higher than the paper\'s.')

# 6 Our methods -----------------------------------------------------------------------------------
s = new()
title(s, 'Our methods: one fix for each open point of the paper',
      'Each changes only the misfit or the schedule; same code, data and 200-iteration budget for all', kicker='Methods')
SUG = [('N1', 'Frequency continuation', 'Stage 1 on low-passed data (0.5 → 0.7 → 1.0 × f₀): longer periods, fewer cycle skips'),
       ('N4', 'Gradual stage 2', 'Feature misfit → L2 over 50 iterations instead of an abrupt switch'),
       ('N5', 'Adaptive switch', 'Leave stage 1 when its misfit stops improving: no hand-tuned length'),
       ('1+2+4', 'Combination', 'N1 + N4 with features of blocks 4-6 (N2)')]
for i, (tag, h_, d_) in enumerate(SUG):
    y = 1.72 + i * 1.29
    card(s, 0.6, y, 6.4, 1.17)
    badge(s, 0.75, y + 0.27, tag, d=0.64, size=13 if len(tag) <= 2 else 10, fill=AMBER)
    text(s, 1.55, y + 0.08, 5.35, 0.34, h_, size=15, bold=True, color=NAVY)
    text(s, 1.55, y + 0.44, 5.35, 0.7, d_, size=12, color=INK)
picture(s, EF / 'schedules.png', 7.25, 1.75, w=5.5, name='Schedules')
card(s, 7.25, 4.4, 5.5, 2.45, fill=PALE)
bullets(s, 7.42, 4.52, 5.2, 2.3, [
    [('Control run: ', {'bold': True}), ('N1\'s schedule with plain L2, to show the gain needs the foundation model', {})],
    [('Tests: ', {'bold': True}), ('new 1-D inversion test (200 random starts), Marmousi and Overthrust, two salt models', {})],
    [('Repeats ', {'bold': True}), ('from perturbed starting models to check that gains are real', {})]], size=12.5, gap=5)
NOTES.append('We found three open points in the paper and proposed one fix for each. N1 runs the first stage on '
             'low-passed data first. N4 replaces the abrupt switch to L2 with a gradual ramp. N5 ends the first stage '
             'automatically. The combination uses N1, N4 and three encoder blocks. A control run checks whether the '
             'foundation model is needed, and repeats check whether gains are real.')

# 7 Finding 1 -------------------------------------------------------------------------------------
s = new()
title(s, 'Finding 1 (1-D): frequency continuation recovers every start',
      '3 arrival times inverted from 200 random starts; success = all times within ¼ period', kicker='Major findings')
picture(s, EF / 'oned_results.png', 0.55, 1.62, w=8.0, name='1-D results')
stat(s, 8.95, 1.75, 3.8, '100 %', 'N1 and N1+N2+N4: starts up to 4 periods off, all recovered', color=TEAL, big_size=44)
stat(s, 8.95, 3.25, 3.8, f'{100 * od("clean_R4", "seislm"):.0f} %', 'paper\'s method from the same starts', color=NAVY, big_size=44)
stat(s, 8.95, 4.75, 3.8, f'{100 * od("clean_R4", "n1l2"):.1f} %', 'control: same schedule with L2', color=CORAL, big_size=44)
card(s, 0.6, 5.35, 7.95, 1.55, fill=PALE)
text(s, 0.8, 5.43, 7.6, 1.4, [[('Neither ingredient alone is enough: ', {'bold': True}),
                               ('low frequencies with L2 fail, the foundation model alone fails one start in three; '
                                'together they remove cycle skipping in this test.', {})]], size=14)
NOTES.append(f'Our first finding comes from a new 1-D test that actually inverts. From starts up to four periods off, '
             f'the paper\'s method recovers {100 * od("clean_R4", "seislm"):.0f} percent of starts, frequency continuation and '
             f'the combination recover all of them, and the control with plain L2 only '
             f'{100 * od("clean_R4", "n1l2"):.1f} percent. So the combination of low frequencies and the foundation-model '
             f'misfit is what works.')

# 8 Finding 2 -------------------------------------------------------------------------------------
s = new()
title(s, 'Finding 2 (2-D): a consistent gain on Marmousi',
      'Final error, 200 iterations; repeated from two perturbed starting models', kicker='Major findings')
picture(s, RF / 'curves_r2.png', 0.55, 1.62, w=6.4, name='2-D curves')
picture(s, RF / 'repeats.png', 7.05, 1.62, w=5.7, name='Repeats')
pm = 100 * (G['marm_seislm'] - G['marm_r2_n124']) / G['marm_seislm']
card(s, 0.6, 4.25, 12.15, 2.65, fill=PALE)
bullets(s, 0.8, 4.38, 11.8, 2.45, [
    [('Marmousi: ', {'bold': True}),
     (f'N1+N2+N4 {f3(G["marm_r2_n124"])} vs paper\'s method {f3(G["marm_seislm"])} ({pm:.0f} % lower); better from all three '
      f'starting models ({f3(G["marm_rep_n124_s1"])} vs {f3(G["marm_rep_seislm_s1"])}, {f3(G["marm_rep_n124_s2"])} vs '
      f'{f3(G["marm_rep_seislm_s2"])})', {})],
    [('Overthrust: ', {'bold': True}),
     (f'single runs close (N4 {f3(G["ot_r2_n4"])} vs {f3(G["ot_seislm"])}), but the gain does not hold from perturbed starts '
      f'({f3(G["ot_rep_n124_s1"])} vs {f3(G["ot_rep_seislm_s1"])})', {})],
    [('Control fails on Overthrust ', {'bold': True}), (f'({f3(G["ot_r2_n1l2"])}): on hard models the foundation-model misfit '
                                                        'is essential', {})]], size=14, gap=8)
NOTES.append(f'In 2-D, the combination lowers the Marmousi error from {f3(G["marm_seislm"])} to {f3(G["marm_r2_n124"])}, '
             f'and the repeats from perturbed starting models confirm it each time. On Overthrust the single-run '
             f'differences are small and do not hold up in the repeats, so we claim the gain on Marmousi only.')

# 9 Finding 3: salt results -----------------------------------------------------------------------
s = new()
title(s, 'Finding 3 (salt models): our methods best in all 6 cases',
      'SEAM and BP 2004, set up after Zhao et al. (2022); 5 methods × 3 starting models × 2 models = 30 inversions',
      kicker='Major findings')
picture(s, ROOT / 'outputs/salt_summary.png', 0.55, 1.62, w=7.7, name='Salt bars')
rows = [('Case', 'Paper', 'Best of ours')]
for c, cl in [('seam', 'SEAM'), ('bp2004', 'BP')]:
    for st, sl in [('const', 'const.'), ('lin', '1-D'), ('smooth', 'smooth')]:
        best = min(SM[2:], key=lambda m: sf(c, st, m[0]))
        rows.append((f'{cl} {sl}', f3(sf(c, st, 'seislm')), f'{f3(sf(c, st, best[0]))} ({best[1]})'))
fills = {(5, 2): 'D8F0EC', (2, 2): 'D8F0EC'}
fills = {(i, 2): 'D8F0EC' for i in range(1, 7) if float(rows[i][1]) - float(rows[i][2].split()[0]) >= 0.004}
table(s, 8.5, 1.72, [1.4, 1.0, 1.85], rows, rh=0.42, size=12, fills=fills)
card(s, 8.5, 4.85, 4.25, 2.05, fill=PALE)
bullets(s, 8.65, 4.95, 4.0, 1.9, [
    [('Clear gains: ', {'bold': True}), ('BP smoothed (−11 %), SEAM 1-D start', {})],
    [('Paper confirmed: ', {'bold': True}), ('SeisLM beats L2 in 5 of 6 cases', {})],
    [('Limit: ', {'bold': True}), ('from a constant start no method recovers the salt', {})]], size=12.5, gap=4)
NOTES.append(f'As a harder test we used two salt models, following Zhao et al. The paper\'s claim carries over: the '
             f'feature misfit beats L2 in five of six cases. One of our methods is best in all six. Two gains are clear: '
             f'BP 2004 from the smoothed start, {f3(sf("bp2004", "smooth", "n124"))} against '
             f'{f3(sf("bp2004", "smooth", "seislm"))}, and SEAM from the 1-D start, {f3(sf("seam", "lin", "n5"))} against '
             f'{f3(sf("seam", "lin", "seislm"))}. The rest are ties. From a constant start nothing recovers the salt.')

# 10 Salt images ----------------------------------------------------------------------------------
s = new()
title(s, 'Finding 3: what the models and data residuals show',
      'BP 2004 from the smoothed start: our N1+N2+N4 vs the paper\'s method', kicker='Major findings')
picture(s, DF / 'salt_bp_smooth.png', 0.55, 1.62, h=3.6, name='BP models')
picture(s, ROOT / 'outputs/figures_bp2004/gathers_bp2004_smooth_n124.png', 6.95, 1.62, h=3.6, name='Residual gathers')
card(s, 0.6, 5.35, 12.15, 1.55, fill=PALE)
bullets(s, 0.8, 5.45, 11.8, 1.4, [
    [('Models: ', {'bold': True}), (f'N1+N2+N4 recovers the salt body more completely ({f3(sf("bp2004", "smooth", "n124"))} vs '
                                    f'{f3(sf("bp2004", "smooth", "seislm"))})', {})],
    [('Residuals ', {'bold': True}), ('(observed − simulated, right): the salt reflections missing at the start are largely '
                                      'fitted at the end', {})]], size=14, gap=5)
NOTES.append('Here are the images. On the left, the BP 2004 salt model: our combination recovers the salt body more '
             'completely than the paper\'s method. On the right, observed, simulated and residual shot gathers at the '
             'start and the end, as in Zhao et al.: the residual shrinks as the model improves.')

# 10b SEAM images (user request) -----------------------------------------------------------------
s = new()
title(s, 'Finding 3: the same view on SEAM',
      'SEAM from the 1-D gradient start: our N5 vs the paper’s method', kicker='Major findings')
picture(s, DF / 'salt_seam_lin.png', 0.55, 1.62, h=3.6, name='SEAM models')
picture(s, ROOT / 'outputs/figures_seam/gathers_seam_lin_n5.png', 6.95, 1.62, h=3.6, name='SEAM residual gathers')
card(s, 0.6, 5.35, 12.15, 1.55, fill=PALE)
bullets(s, 0.8, 5.45, 11.8, 1.4, [
    [('Models: ', {'bold': True}), (f'both recover the top of the salt; N5 ends closer to the truth ({f3(sf("seam", "lin", "n5"))} vs '
                                    f'{f3(sf("seam", "lin", "seislm"))}). From this start no method finds the lower salt body', {})],
    [('Residuals: ', {'bold': True}), ('the data misfit drops from 0.30–0.44 at the start to 0.08–0.14 at the end '
                                       '(three shots, right)', {})]], size=14, gap=5)
NOTES.append('SEAM from the 1-D start, with N5 against the paper’s method.')

# 11 Thank you -------------------------------------------------------------------------------------
s = new(dark=True, layout=L_BLANK, number=False)
text(s, 0.8, 2.0, 11.8, 1.4, 'Thank you', size=60, color=WHITE, font=HEAD, bold=True, name='Thank you')
ln = s.shapes.add_connector(1, Inches(0.85), Inches(3.65), Inches(4.0), Inches(3.65)); ln.line.color.rgb = rgb(AMBER); ln.line.width = Pt(2)
text(s, 0.8, 3.9, 11, 1.9, ['Nitin Nigam (23125024)  ·  Ishit Kalra (23125014)',
                             'Supervisor: Prof. Simanchal Padhy',
                             'Mehta Family School of Data Science & Artificial Intelligence, IIT Roorkee'],
     size=16, color='C9D6E2', spacing=8)
NOTES.append('Thank you for your attention. We are happy to take questions.')

# simple-language speaker notes (user request); numbers are the same saved results used on the slides
NOTES = [
    'Good morning. Our project is on full waveform inversion, or FWI, with the help of a foundation model. First we '
    'reproduced a 2026 paper, then we proposed some improvements, and finally we tested everything on harder salt models. '
    'I will cover three things: the problem, the methods, and what we found.',
    'FWI tries to find the speed of seismic waves inside the earth. It simulates waves, compares them with the real '
    'recordings, and corrects the model step by step. The usual comparison, called L2, checks the two signals point by '
    'point. If the simulated wave is more than half a wavelength off, L2 matches it to the wrong peak. This is called '
    'cycle skipping, and the result is a wrong model. So FWI needs a very good starting model, which is hard to get. Our '
    'goal is to make FWI work even from a poor starting model.',
    'The paper’s idea is to stop comparing the signals point by point. Instead, both signals go through SeisLM, an AI '
    'model trained on a large amount of seismic data, and we compare the features it extracts. SeisLM itself is never '
    'trained further; we only pass the gradients through it. Everything else in FWI stays the same. We wrote the whole '
    'thing ourselves in PyTorch and ran it on GPU.',
    'These maps show how good or bad the match is as we shift two pulses. The correct answer is at the centre. L2 has '
    'many small false dips, so the method can get stuck in the wrong one. The SeisLM features give one big, smooth bowl, '
    'so the method slides straight to the correct answer. With random weights the network behaves like L2, so the '
    'benefit comes from the training.',
    f'We tested on the Overthrust model with a simple starting model. L2 actually got worse: its error went up to '
    f'{f3(G["ot_l2"])}, which is cycle skipping. The paper’s method kept improving and reached {f3(G["ot_seislm"])}. That '
    'matches the paper’s claim. On Marmousi the trend is the same, but our errors are a bit higher than the paper’s.',
    'We found some weak points in the paper and proposed a fix for each. N1: start with low frequencies, then add the '
    'higher ones step by step. N4: switch from the first stage to the second slowly instead of suddenly. N5: let the '
    'method decide on its own when to switch stages. N1+N2+N4 is a combination of the best ideas. We also ran checks: '
    'a control run to see whether the AI model is really needed, and repeats to see whether our gains are real or just '
    'luck.',
    f'We built a simple 1-D test with 200 random starting points, some as far as 4 wavelengths off. The paper’s method '
    f'succeeded {100 * od("clean_R4", "seislm"):.0f} percent of the time. Our N1 succeeded 100 percent of the time. The '
    f'control, which uses low frequencies with plain L2, succeeded only {100 * od("clean_R4", "n1l2"):.1f} percent of the '
    'time. So we need both the low frequencies and the AI model together.',
    f'On Marmousi, our combined method lowered the error from {f3(G["marm_seislm"])} to {f3(G["marm_r2_n124"])}. We '
    'repeated the run from two slightly changed starting models, and it won every time, so the gain is consistent. On '
    'Overthrust the differences were very small and did not hold up in the repeats, so we only claim the Marmousi gain.',
    'As a harder test we used two salt models, SEAM and BP 2004. Salt is very fast rock with sharp edges, which makes FWI '
    'very difficult. The paper’s method beat L2 in 5 of the 6 cases, so the paper’s idea still holds. One of our methods '
    f'was the best in all 6 cases. Two of those wins are clear: BP 2004, {f3(sf("bp2004", "smooth", "n124"))} against '
    f'{f3(sf("bp2004", "smooth", "seislm"))}, and SEAM, {f3(sf("seam", "lin", "n5"))} against '
    f'{f3(sf("seam", "lin", "seislm"))}. The others are almost ties. When the starting model is a constant speed, no method '
    'can find the salt.',
    'On the left is the BP 2004 model. Our method recovers the salt body more completely than the paper’s method. On the '
    'right are the recorded data, the simulated data and the difference between them, which we call the residual. As the '
    'model improves, the residual becomes small. That shows our model explains the data better.',
    'This is the same kind of picture for SEAM, starting from a model that only gets faster with depth. Neither method '
    'finds the whole salt body from this start, but both find its top edge. Our N5 ends a little closer to the true '
    f'model, {f3(sf("seam", "lin", "n5"))} against {f3(sf("seam", "lin", "seislm"))}. On the right, the residual '
    'drops from about 0.3 to 0.4 at the start to about 0.1 at the end, so the final model explains most of the data.',
    'To sum up, the paper’s idea works. Our low-frequency approach makes it more reliable, and it does well even on '
    'difficult salt models. Thank you, we are happy to take questions.']
assert len(NOTES) == len(prs.slides)
for sl, n in zip(prs.slides, NOTES):
    sl.notes_slide.notes_text_frame.text = n
prs.save(OUT)
print('saved', OUT, 'slides', len(prs.slides))
