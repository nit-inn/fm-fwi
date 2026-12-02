"""Float32 finite-difference check of the feature-loss gradient (3 shots), several step sizes."""
from types import SimpleNamespace
import numpy as np
import torch
from scipy.ndimage import gaussian_filter
from fmfwi.invert import Problem

torch.backends.cuda.matmul.allow_tf32 = False
torch.backends.cudnn.allow_tf32 = False
for model, ch, layers in [('marmousi', 'replicate', [6]), ('marmousi', 'neighbor', [6]),
                          ('marmousi', 'replicate', [6, 4, 2]), ('overthrust', 'replicate', [6])]:
    a = SimpleNamespace(model=model, shot_batch=3, channels=ch, chunk=32, cache_store='cpu')
    P = Problem(a, torch.device('cuda'))
    P.sv.ns = 3                                    # first 3 shots only
    P.ensure_features(layers)
    P.fx.bf16 = False
    P.cache = {}
    P.cache.update(P.fx.cache(P.d_obs_masked[:3], layers, store='cpu'))   # fp32 obs features
    v = P.cfg['v_init'].clone()
    p = gaussian_filter(np.random.default_rng(0).standard_normal(v.shape), 8); p[:P.nw] = 0
    p = torch.tensor(p / np.abs(p).max(), dtype=torch.float32, device=v.device) * 50.0
    seg, c = dict(masked=True), {'feat': {k: 1.0 for k in layers}}
    J, _, g = P.evaluate(v, seg, c, grad=True)
    an = float((g * p).sum())
    out = []
    for h in [0.5, 0.1, 0.02]:
        Jp = P.evaluate(v + h * p, seg, c, grad=False)[0]; Jm = P.evaluate(v - h * p, seg, c, grad=False)[0]
        out.append(f'h={h}: ratio {an / ((Jp - Jm) / (2 * h)):.4f}')
    print(model, ch, layers, f'J={J:.4e}', ' | '.join(out), flush=True)
