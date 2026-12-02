"""1-D check of the round-2 losses on the paper's two-event test (same construction as diagnostics.fig3).

Landscapes (41 x 41 shift pairs, +-2.5 periods of the 3 Hz Ricker):
  l2, l2_lp{f}          data L2, and data L2 after the N1 low-pass (fc = f x f0)
  f6                    SeisLM last layer (paper)
  f6_lp{f}              N1: SeisLM last layer on low-passed traces
  f456                  N2: mean of blocks 4, 5, 6, each normalized by its own maximum over the grid
Saved to <out>/round2_1d.npz.
"""
import argparse, time
from pathlib import Path
import numpy as np
import torch
import deepwave

from fmfwi.core import ROOT, SeisLMFeatures
from fmfwi.invert import lowpass


@torch.no_grad()
def main(dev, out, n=41):
    dt, T, f0 = 0.01, 3001, 3.0
    w = lambda tp: deepwave.wavelets.ricker(f0, T, dt, tp).to(dev)
    ref = w(4.0) + w(8.0)
    shifts = np.linspace(-2.5, 2.5, n) / f0
    traces = torch.stack([w(4.0 + s1) + w(8.0 + s2) for s1 in shifts for s2 in shifts])
    res = dict(shifts_ms=shifts * 1000)
    fx = SeisLMFeatures(dev, chunk=64)
    one = torch.tensor([0], device=dev)

    def feat_dist(tr, rf, layers):
        fr = fx.features(fx.inputs(rf[None], one), layers)
        out_ = {k: [] for k in layers}
        for i0 in range(0, tr.shape[0], 64):
            idx = torch.arange(i0, min(tr.shape[0], i0 + 64), device=dev)
            f = fx.features(fx.inputs(tr, idx), layers)
            for k in layers:
                out_[k].append(0.5 * (f[k].float() - fr[k].float()).square().sum((1, 2)))
        return {k: torch.cat(v).reshape(n, n).cpu().numpy() for k, v in out_.items()}

    res['l2'] = (0.5 * (traces - ref).square().sum(-1)).reshape(n, n).cpu().numpy()
    base = feat_dist(traces, ref, [4, 5, 6])
    res['f6'] = base[6]
    res['f456'] = np.mean([base[k] / base[k].max() for k in (4, 5, 6)], axis=0)
    for fac in (0.5, 0.7):
        fc = fac * f0
        tr_lp, ref_lp = lowpass(traces, fc, dt), lowpass(ref, fc, dt)
        res[f'l2_lp{fac}'] = (0.5 * (tr_lp - ref_lp).square().sum(-1)).reshape(n, n).cpu().numpy()
        res[f'f6_lp{fac}'] = feat_dist(tr_lp, ref_lp, [6])[6]
        print('band', fac, flush=True)
    np.savez(out / 'round2_1d.npz', **res)
    print('saved', out / 'round2_1d.npz', flush=True)


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', default=str(ROOT / 'runs/diagnostics'))
    a = ap.parse_args()
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    main(torch.device('cuda'), out)
    print(f'done in {time.time() - t0:.0f}s')
