"""1-D inversion experiment for the round-2 novelties (N1, N2, N4, N5), extending the paper's Sec. 3.1 toy test.

The paper's 1-D test only maps the misfit; here we *invert* with it. One trace (100 Hz, 3001 samples) holds three
3 Hz Ricker events with known amplitudes; the unknowns are the three arrival times. Many random starts (each event
offset uniformly within +-R dominant periods) are inverted with the same two-stage schedule as the 2-D runs:
stage 1 = 100 steps with the workflow's loss, stage 2 = 100 steps of L2 (or the N4 hybrid), Adam restarted per
phase (Adam instead of L-BFGS so that every start is optimized independently in one batch).

Workflows: l2, seislm (paper), hybrid (paper), n1 (SeisLM low-pass continuation 0.5/0.7/1.0 f0), n1l2 (same with
L2: control), n2 (blocks 4,5,6), n4 (stage 2 hybrid ramp 50), n5 (per-start plateau switch, min 30 / max 150),
n124 (n1 + n2 + n4).
Conditions: clean R = 2.5 (paper range), noisy R = 2.5 (band-limited Gaussian noise added to the observed trace),
clean R = 4.
Success = all three times within 1/4 period (83 ms) after 200 steps.
"""
import argparse, json, time
from pathlib import Path
import numpy as np
import torch

from fmfwi.core import ROOT, SeisLMFeatures
from fmfwi.invert import lowpass

DT, T, F0 = 0.01, 3001, 3.0
PER = 1.0 / F0
TIMES = [4.0, 9.0, 14.0]
AMPS = [1.0, -0.7, 0.5]
BANDS = [0.5, 0.7, 1.0]


def synth(tau, amps, t):
    a = (np.pi * F0 * (t[None, None, :] - tau[..., None])) ** 2
    return ((1 - 2 * a) * torch.exp(-a) * amps[None, :, None]).sum(1)          # [B, T]


class Terms:
    def __init__(self, dev, obs):
        self.dev, self.obs = dev, obs
        self.fx = SeisLMFeatures(dev, chunk=4096)
        self.t = torch.arange(T, device=dev, dtype=torch.float32) * DT
        self.amps = torch.tensor(AMPS, device=dev)
        self._of = {}

    def _filt(self, d, fc):
        return d if fc is None else lowpass(d, fc * F0, DT)

    def obs_feat(self, fc, layers):
        key = (fc, tuple(layers))
        if key not in self._of:
            with torch.no_grad():
                o = self._filt(self.obs[None], fc)
                self._of[key] = {k: v.float() for k, v in
                                 self.fx.features(self.fx.inputs(o, torch.tensor([0], device=self.dev)), layers).items()}
        return self._of[key]

    def __call__(self, tau, fc, layers, need_l2):
        d = self._filt(synth(tau, self.amps, self.t), fc)
        out = {}
        if need_l2:
            out['l2'] = 0.5 * (d - self._filt(self.obs[None], fc)).square().sum(-1)
        if layers:
            of = self.obs_feat(fc, layers)
            f = self.fx.features(self.fx.inputs(d, torch.arange(d.shape[0], device=self.dev)), layers)
            for k in layers:
                out[f'f{k}'] = 0.5 * (f[k].float() - of[k]).square().sum((1, 2))
        return out


def phases_for(name, s1=100, s2=100):
    n1 = s1 - 2 * (s1 // 3); n2 = n3 = s1 // 3
    L6, L456 = {6: 1.0}, {4: 1 / 3, 5: 1 / 3, 6: 1 / 3}
    st2 = dict(kind='l2', iters=s2, stage=2)
    band = lambda kind, L: [dict(kind=kind, layers=L, fc=f, iters=n, stage=1) for f, n in zip(BANDS, (n1, n2, n3))]
    return {
        'l2': [dict(kind='l2', iters=s1, stage=1), st2],
        'seislm': [dict(kind='feat', layers=L6, iters=s1, stage=1), st2],
        'hybrid': [dict(kind='hybrid', layers=L6, iters=s1, stage=1, ramp_global=s1), st2],
        'n1': band('feat', L6) + [st2],
        'n1l2': band('l2', {}) + [st2],
        'n2': [dict(kind='feat', layers=L456, iters=s1, stage=1), st2],
        'n4': [dict(kind='feat', layers=L6, iters=s1, stage=1), dict(kind='hybrid', layers=L6, iters=s2, stage=2, ramp_local=50)],
        'n124': band('feat', L456) + [dict(kind='hybrid', layers=L456, iters=s2, stage=2, ramp_local=50)],
    }[name]


def lr_at(stage, i, n, lr1, lr2):
    return lr1 if stage == 1 else lr2 * (1 - 0.9 * i / max(1, n - 1))


def run_phases(terms, tau0, phases, lr1, lr2):
    tau = tau0.clone().requires_grad_(True)
    it_global = 0
    for ph in phases:
        L = ph.get('layers', {})
        need_l2 = ph['kind'] in ('l2', 'hybrid')
        with torch.no_grad():
            n0 = {k: v.clamp_min(1e-12) for k, v in terms(tau, ph.get('fc'), list(L), need_l2).items()}
        opt = torch.optim.Adam([tau], lr=lr1)
        for i in range(ph['iters']):
            for gpr in opt.param_groups:
                gpr['lr'] = lr_at(ph['stage'], i, ph['iters'], lr1, lr2)
            alpha = 1.0 if ph['kind'] == 'l2' else 0.0
            if ph['kind'] == 'hybrid':
                alpha = min(1.0, (it_global / ph['ramp_global']) if 'ramp_global' in ph else i / ph['ramp_local'])
            lay = list(L) if alpha < 1 else []
            r = terms(tau, ph.get('fc'), lay, alpha > 0)
            J = 0.0
            if alpha > 0:
                J = J + alpha * r['l2'] / n0['l2']
            for k in lay:
                J = J + (1 - alpha) * L[k] * r[f'f{k}'] / n0[f'f{k}']
            opt.zero_grad(); J.sum().backward(); opt.step()
            it_global += 1
    return tau.detach()


def run_adaptive(terms, tau0, lr1, lr2, total=200, smin=30, smax=150, win=10, tol=0.01):
    """N5: SeisLM per start until its own J plateaus (or smax), then L2 for the rest of `total` steps."""
    B = tau0.shape[0]
    tau = tau0.clone().requires_grad_(True)
    with torch.no_grad():
        nf = terms(tau, None, [6], False)['f6'].clamp_min(1e-12)
    hist = [torch.ones(B, device=tau.device)]
    sw = torch.full((B,), -1, dtype=torch.long, device=tau.device)          # switch step (-1 = still stage 1)
    nl = torch.ones(B, device=tau.device)
    opt = torch.optim.Adam([tau], lr=lr1)
    for i in range(total):
        in2 = sw >= 0
        r = terms(tau, None, [6], True)
        J1 = r['f6'] / nf
        J2 = r['l2'] / nl
        J = torch.where(in2, J2, J1)
        lr = torch.where(in2, torch.tensor(lr2, device=tau.device) *
                         (1 - 0.9 * (i - sw).clamp_min(0) / (total - sw).clamp_min(1)), torch.tensor(lr1, device=tau.device))
        opt.zero_grad(); J.sum().backward()
        # per-start learning rate: Adam's step is proportional to lr, so scale each start's step by lr / lr1
        before = tau.detach().clone()
        opt.step()
        with torch.no_grad():
            tau.copy_(before + (tau - before) * (lr / lr1)[:, None])
        hist.append(J1.detach())
        with torch.no_grad():
            n = i + 1
            if n >= max(smin, win):
                H = torch.stack(hist)                                      # [n+1, B]
                drop_w, drop_t = H[-1 - win] - H[-1], H[0] - H[-1]
                stop = (~in2) & (((drop_t > 0) & (drop_w < tol * drop_t)) | (n >= smax))
            else:
                stop = torch.zeros(B, dtype=torch.bool, device=tau.device)
            if stop.any():
                sw[stop] = n
                nl[stop] = terms(tau.detach()[stop], None, [], True)['l2'].clamp_min(1e-12)
                st = opt.state[tau]
                st['exp_avg'][stop] = 0; st['exp_avg_sq'][stop] = 0         # restart Adam for switched starts
    return tau.detach(), sw


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--starts', type=int, default=200)
    ap.add_argument('--chunk', type=int, default=100)
    ap.add_argument('--lr1', type=float, default=0.02)
    ap.add_argument('--lr2', type=float, default=0.005)
    ap.add_argument('--quick', action='store_true')
    ap.add_argument('--out', default=str(ROOT / 'runs/diagnostics/oned_r2.json'))
    a = ap.parse_args()
    dev = torch.device('cuda')
    s1, s2 = (10, 10) if a.quick else (100, 100)
    starts = 8 if a.quick else a.starts
    t = torch.arange(T, device=dev, dtype=torch.float32) * DT
    true = torch.tensor(TIMES, device=dev)
    clean = synth(true[None], torch.tensor(AMPS, device=dev), t)[0]
    g = torch.Generator(device='cpu').manual_seed(0)
    noise = lowpass(torch.randn(T, generator=g).to(dev), 8.0, DT)
    noisy = clean + noise / noise.std() * 0.15 * clean.abs().max()
    conds = [('clean_R2.5', clean, 2.5), ('noisy_R2.5', noisy, 2.5), ('clean_R4', clean, 4.0)]
    names = ['l2', 'seislm', 'hybrid', 'n1', 'n1l2', 'n2', 'n4', 'n5', 'n124']
    res = {}
    for cname, obs, R in conds:
        terms = Terms(dev, obs)
        g0 = torch.Generator(device='cpu').manual_seed(1)
        tau0 = (true.cpu()[None] + (torch.rand(starts, 3, generator=g0) * 2 - 1) * R * PER).to(dev)
        for nm in names:
            t0 = time.time()
            outs, sws = [], []
            for c0 in range(0, starts, a.chunk):
                tc = tau0[c0:c0 + a.chunk]
                if nm == 'n5':
                    tf, sw = run_adaptive(terms, tc, a.lr1, a.lr2, total=s1 + s2, smin=min(30, s1), smax=int(1.5 * s1))
                    sws.append(sw.cpu())
                else:
                    tf = run_phases(terms, tc, phases_for(nm, s1, s2), a.lr1, a.lr2)
                outs.append(tf.cpu())
            err = (torch.cat(outs) - true.cpu()[None]).abs().max(1).values * 1000      # ms, worst event per start
            r = dict(success=float((err < PER / 4 * 1000).float().mean()), median_ms=float(err.median()),
                     p90_ms=float(err.quantile(0.9)), sec=time.time() - t0)
            if sws:
                r['switch_median'] = float(torch.cat(sws).float().median())
            res.setdefault(cname, {})[nm] = r
            print(f'{cname:11s} {nm:7s} success {r["success"]:.3f}  median {r["median_ms"]:7.1f} ms  '
                  f'p90 {r["p90_ms"]:7.1f} ms  ({r["sec"]:.0f}s)' + (f'  switch@{r["switch_median"]:.0f}' if sws else ''),
                  flush=True)
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps(dict(args=vars(a), times=TIMES, amps=AMPS, results=res), indent=2))
    print('saved', a.out)


if __name__ == '__main__':
    main()
