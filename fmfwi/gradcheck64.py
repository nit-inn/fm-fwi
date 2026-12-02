"""Float64 end-to-end FD check of the SeisLM feature-loss gradient (2 shots), for Overthrust and Marmousi."""
import sys
import numpy as np
import torch
from scipy.ndimage import gaussian_filter
from fmfwi.core import Survey, SeisLMFeatures, load_case

torch.backends.cuda.matmul.allow_tf32 = False
dev = torch.device('cuda')
for model in sys.argv[1:] or ['overthrust', 'marmousi']:
    cfg = load_case(model, dev)
    sv = Survey(cfg, dev, shot_batch=2)
    sv.wavelet = sv.wavelet.double()
    shots = [0, cfg['n_src'] // 2]
    mask = sv.early_arrival_mask().double()[shots]
    vt, v0 = cfg['v_true'].double(), cfg['v_init'].double()
    with torch.no_grad():
        dobs = sv.model(vt, shots)
    amp = 1.0 / float(dobs.abs().max())
    dobs = dobs * amp * mask
    fx = SeisLMFeatures(dev, chunk=64); fx.bf16 = False; fx.w.double()
    with torch.no_grad():
        ref = [torch.cat([fx.features(fx.inputs(dobs[j], torch.arange(i, min(dobs.shape[1], i + 16), device=dev)), [6])[6]
                          for i in range(0, dobs.shape[1], 16)]) for j in range(2)]

    def J(v, grad=False):
        with torch.set_grad_enabled(grad):
            d = sv.model(v, shots) * amp * mask
        dd = d.detach().requires_grad_(grad)
        tot = 0.0
        for j in range(2):
            for i in range(0, d.shape[1], 16):
                idx = torch.arange(i, min(d.shape[1], i + 16), device=dev)
                with torch.set_grad_enabled(grad):
                    f = fx.features(fx.inputs(dd[j], idx), [6])[6]
                    l = 0.5 * (f - ref[j][i:i + len(idx)]).square().sum()
                    if grad:
                        l.backward()
                tot += float(l.detach())
        if grad:
            d.backward(dd.grad)
        return torch.tensor(tot)

    p = gaussian_filter(np.random.default_rng(0).standard_normal(v0.shape), 8); p[:cfg['n_water']] = 0
    p = torch.tensor(p / np.abs(p).max(), dtype=torch.float64, device=dev) * 50.0
    v = v0.clone().requires_grad_(True)
    Jv = J(v, grad=True)
    an = float((v.grad * p).sum())
    res = []
    for h in [0.1, 0.01, 0.001]:
        fd = (float(J(v0 + h * p)) - float(J(v0 - h * p))) / (2 * h)
        res.append(f'h={h}: fd {fd:.6e} ratio {an / fd:.5f}')
    print(model, f'J={float(Jv):.6e} adjoint {an:.6e}', ' | '.join(res), flush=True)
