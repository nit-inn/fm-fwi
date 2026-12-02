"""Diagnostics: Fig. 3 (two-event time-shift misfit maps) and Fig. 4 (layer-wise rigid-shift profiles).

Fig. 3: trace at 100 Hz (SeisLM's native rate), 3001 samples, two 3 Hz Ricker wavelets at 4 s and 8 s,
  independent shifts within +-2.5 dominant periods (41 x 41 grid). Misfits: data L2, pretrained
  SeisLM last-layer feature distance, randomly initialized SeisLM (same architecture).
Fig. 4: one masked Marmousi shot gather (middle shot), rigidly shifted by s in [-2.5, 2.5] periods
  (Fourier shift); distance to the unshifted gather at conv/proj (layer 0) and blocks 1-6, for
  pretrained / random encoders, with replicate (paper) and neighbor (novelty a) channel mappings.
"""
import argparse, json, time
from pathlib import Path
import numpy as np
import torch
import deepwave

from fmfwi.core import ROOT, Survey, SeisLMFeatures, load_case


def fourier_shift(x, shift_samples):
    """x [..., T] shifted later by shift_samples (float), zero-padded to avoid wrap-around."""
    T = x.shape[-1]
    n = 2 * T
    X = torch.fft.rfft(x, n=n)
    f = torch.fft.rfftfreq(n, device=x.device)
    return torch.fft.irfft(X * torch.exp(-2j * np.pi * f * shift_samples), n=n)[..., :T]


@torch.no_grad()
def fig3(dev, out, n=41):
    dt, T, f0 = 0.01, 3001, 3.0
    w = lambda tp: deepwave.wavelets.ricker(f0, T, dt, tp).to(dev)
    ref = w(4.0) + w(8.0)
    shifts = np.linspace(-2.5, 2.5, n) / f0
    traces = torch.stack([w(4.0 + s1) + w(8.0 + s2) for s1 in shifts for s2 in shifts])  # [n*n, T]
    res = dict(shifts_ms=shifts * 1000, l2=(0.5 * (traces - ref).square().sum(-1)).reshape(n, n).cpu().numpy())
    for name, rnd in [('seislm', False), ('random', True)]:
        fx = SeisLMFeatures(dev, random_init=rnd, chunk=64)
        fr = fx.features(fx.inputs(ref[None], torch.tensor([0], device=dev)), [6])[6].float()
        vals = []
        for i0 in range(0, traces.shape[0], 64):
            idx = torch.arange(i0, min(traces.shape[0], i0 + 64), device=dev)
            f = fx.features(fx.inputs(traces, idx), [6])[6].float()
            vals.append(0.5 * (f - fr).square().sum((1, 2)))
        res[name] = torch.cat(vals).reshape(n, n).cpu().numpy()
    np.savez(out / 'fig3.npz', **res, ref=ref.cpu().numpy())
    print('fig3 saved', flush=True)


@torch.no_grad()
def fig4(dev, out, n=51):
    cfg = load_case('marmousi', dev)
    sv = Survey(cfg, dev)
    s = cfg['n_src'] // 2
    d_all = sv.model_all(cfg['v_true'])
    d = d_all[s] / d_all[s].abs().max() * sv.early_arrival_mask(d_all)[s]
    shifts = np.linspace(-2.5, 2.5, n)
    per = 1.0 / cfg['f0'] / cfg['dt']                     # samples per dominant period
    layers = [0, 1, 2, 3, 4, 5, 6]
    res = dict(shifts_periods=shifts)
    res['l2'] = np.array([float(0.5 * (fourier_shift(d, sh * per) - d).square().sum()) for sh in shifts])
    for rnd in [False, True]:
        for ch in ['replicate', 'neighbor']:
            fx = SeisLMFeatures(dev, channels=ch, random_init=rnd, chunk=50)
            ref = fx.cache(d[None], layers, store=dev)
            prof = np.zeros((len(layers), n))
            for i, sh in enumerate(shifts):
                f = fx.cache(fourier_shift(d, sh * per)[None], layers, store=dev)
                for j, k in enumerate(layers):
                    prof[j, i] = float((f[k].float() - ref[k].float()).norm())
            res[f'{"random" if rnd else "pretrained"}_{ch}'] = prof
            print('fig4', rnd, ch, flush=True)
    np.savez(out / 'fig4.npz', **res, layers=np.array(layers))
    print('fig4 saved', flush=True)


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', default=str(ROOT / 'runs/diagnostics'))
    ap.add_argument('--only', default='both')
    a = ap.parse_args()
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    dev = torch.device('cuda')
    t0 = time.time()
    if a.only in ('both', 'fig3'):
        fig3(dev, out)
    if a.only in ('both', 'fig4'):
        fig4(dev, out)
    print(f'diagnostics done in {time.time() - t0:.0f}s')
