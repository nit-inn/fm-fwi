"""Core pieces: survey/modeling (Deepwave), early-arrival mask, frozen SeisLM feature extractor."""
import json
from pathlib import Path
import numpy as np
import torch
import deepwave

ROOT = Path(__file__).resolve().parents[1]

# Experiment settings (paper Sec. 3.2 / 3.3.1; values the paper does not state are marked "ours").
CONFIGS = {
    'marmousi': dict(file='marmousi.npz', dx=15.0, f0=7.0, dt=0.001, nt=4108,   # paper: 4107 (Table 1); +1 so grad_interval divides nt
                     n_src=30, n_rec=300, src_z=1, rec_z=1,                       # depth row 1 (ours)
                     vmin=1400.0, vmax=5600.0, grad_interval=4),
    # dt 1.5 ms (ours): below the CFL limit (0.6*25/(sqrt2*6500) = 1.63 ms) so Deepwave does not substep.
    # With dt = 2 ms it substepped and FFT-resampled the traces, which wrapped late energy to t = 0.
    'overthrust': dict(file='overthrust2d.npz', dx=25.0, f0=5.0, dt=0.0015, nt=2668,  # 4.0 s record
                       n_src=30, n_rec=501, src_z=1, rec_z=1, src_spacing_m=430.0,
                       vmin=1400.0, vmax=6500.0, grad_interval=4),
}
# SEAM Phase I 2-D salt section (fmfwi/prepare_seam.py), set-up after Zhao et al. 2022 Sec. 3.1: 4 Hz Ricker,
# 22 km x 7.5 km at 37.5 m, PML on all sides. Ours: 40 shots, 294 receivers (every 2nd cell), 8 s record,
# dt 3 ms (CFL limit 0.6*37.5/(sqrt2*5100) = 3.1 ms), velocity bounds 1.4-5.1 km/s (paper search range 1.5-5.1).
# BP 2004 benchmark, Western-Gulf-of-Mexico part (fmfwi/prepare_bp2004.py), stand-in for the Zhao et al. Sec. 3.2
# Gulf of Mexico model (not public); same acquisition and grid as SEAM.
for _case in ['seam', 'bp2004']:
    for _k in ['smooth', 'const', 'lin']:
        CONFIGS[f'{_case}_{_k}'] = dict(file=f'{_case}_{_k}.npz', dx=37.5, f0=4.0, dt=0.003, nt=2668,
                                        n_src=40, n_rec=294, src_z=1, rec_z=1, vmin=1400.0, vmax=5100.0,
                                        grad_interval=4)


def load_case(name, device):
    cfg = dict(CONFIGS[name])
    z = np.load(ROOT / 'data/models' / cfg['file'])
    cfg['v_true'] = torch.tensor(z['v_true'], dtype=torch.float32, device=device)
    cfg['v_init'] = torch.tensor(z['v_init'], dtype=torch.float32, device=device)
    cfg['n_water'] = int(z['n_water'])
    if 'free' in z.files:                                            # laterally varying sea floor: cell-wise mask
        cfg['free'] = torch.tensor(z['free'], dtype=torch.bool, device=device)
    nz, nx = cfg['v_true'].shape
    if 'src_spacing_m' in cfg:
        src_x = np.round(np.arange(cfg['n_src']) * cfg['src_spacing_m'] / cfg['dx']).astype(int)
    else:
        src_x = np.round(np.linspace(0, nx - 1, cfg['n_src'])).astype(int)
    rec_x = np.round(np.linspace(0, nx - 1, cfg['n_rec'])).astype(int)
    assert len(np.unique(rec_x)) == cfg['n_rec'] and src_x.max() < nx
    cfg['src_x'], cfg['rec_x'] = src_x, rec_x
    return cfg


class Survey:
    """Fixed-spread surface acquisition; constant-density acoustic modelling with Deepwave."""

    def __init__(self, cfg, device, shot_batch=5):
        self.cfg, self.device, self.shot_batch = cfg, device, shot_batch
        ns, nr = cfg['n_src'], cfg['n_rec']
        self.ns, self.nr = ns, nr
        sl = torch.zeros(ns, 1, 2, dtype=torch.long)
        sl[:, 0, 0] = cfg['src_z']; sl[:, 0, 1] = torch.tensor(cfg['src_x'])
        rl = torch.zeros(ns, nr, 2, dtype=torch.long)
        rl[:, :, 0] = cfg['rec_z']; rl[:, :, 1] = torch.tensor(cfg['rec_x'])[None]
        self.src_loc, self.rec_loc = sl.to(device), rl.to(device)
        self.t_peak = 1.5 / cfg['f0']
        w = deepwave.wavelets.ricker(cfg['f0'], cfg['nt'], cfg['dt'], self.t_peak)
        self.wavelet = w.reshape(1, 1, -1).repeat(ns, 1, 1).to(device)

    def batches(self):
        return [list(range(i, min(self.ns, i + self.shot_batch))) for i in range(0, self.ns, self.shot_batch)]

    def model(self, v, shots):
        c = self.cfg
        out = deepwave.scalar(v, c['dx'], c['dt'], source_amplitudes=self.wavelet[shots],
                              source_locations=self.src_loc[shots], receiver_locations=self.rec_loc[shots],
                              accuracy=8, pml_freq=c['f0'], max_vel=c['vmax'],
                              model_gradient_sampling_interval=c['grad_interval'])
        return out.receiver_amplitudes                                   # [shots, nr, nt]

    @torch.no_grad()
    def model_all(self, v):
        return torch.cat([self.model(v, b) for b in self.batches()])

    def early_arrival_mask(self, d_obs, keep_periods=3.0, taper_periods=1.0, rel_thresh=0.01):
        """1 before (first-arrival time + keep), cosine taper, 0 after: suppresses later (reflected) arrivals.

        First-arrival time per source-receiver pair = first sample where |d_obs| exceeds rel_thresh x the
        trace maximum (noise-free synthetic data). An earlier version used the water direct-wave time
        |offset|/1500; at offsets > ~5 km that cut lies beyond the record, so far-offset reflections were
        kept (2026-11-08) -- replaced. keep/taper/threshold values are ours (the paper does not state them).
        """
        c = self.cfg
        a = d_obs.abs()
        above = a > rel_thresh * a.amax(-1, keepdim=True)
        t_fb = above.float().argmax(-1).float().cpu() * c['dt']                 # [ns, nr]
        t_cut = t_fb + keep_periods / c['f0']
        t = torch.arange(c['nt']).float() * c['dt']
        tau = (t[None, None, :] - t_cut[:, :, None]) / (taper_periods / c['f0'])
        m = torch.where(tau <= 0, torch.ones_like(tau),
                        torch.where(tau >= 1, torch.zeros_like(tau), 0.5 * (1 + torch.cos(np.pi * tau))))
        return m.to(self.device)


def velocity_errors(v, vt, n_water):
    """n_water: number of fixed top rows, or a boolean mask of the cells that count (below the sea floor)."""
    sel = n_water if torch.is_tensor(n_water) else slice(n_water, None)
    d, t = (v - vt)[sel], vt[sel]
    return dict(rms_rel=float(torch.sqrt(torch.mean((d / t) ** 2))), rel_l2=float(d.norm() / t.norm()))


# ----------------------------------------------------------------------------- SeisLM features
class SeisLMFeatures:
    """Frozen SeisLM-base encoder used as a differentiable feature extractor.

    channels='replicate' (paper): the standardized trace copied into Z, N, E.
    channels='neighbor' (novelty a): Z = trace r, N = trace r-1, E = trace r+1 (edges repeat),
    each standardized independently.
    Layer keys: 0 = conv + feature projection, k = 1..6 output of transformer block k
    (block 6 includes the encoder's final LayerNorm = last_hidden_state, the paper's feature).
    """

    # eps: data are scaled so max|d_obs| = 1; eps = 1e-3 keeps traces with no arrival inside the record
    # (std down to 1e-36 at far offsets in the Overthrust start model) from amplifying numerical noise,
    # which made J non-smooth (float64 scan, 2026-11-08). Normal traces have std ~3.5e-3 and are unaffected.
    def __init__(self, device, channels='replicate', random_init=False, chunk=32, eps=1e-3,
                 bundle=ROOT / 'data/seislm_base', seed=0):
        from ml_collections import ConfigDict
        from seisLM.model.foundation.multidim_wav2vec2 import MultiDimWav2Vec2ForPreTraining
        if random_init:
            meta = json.loads((Path(bundle) / 'config.json').read_text())
            torch.manual_seed(seed)
            model = MultiDimWav2Vec2ForPreTraining(ConfigDict(meta['model_config']))
        else:
            from seisLM.pretrained import load_pretrained
            model = load_pretrained(Path(bundle))
        self.w = model.wav2vec2.to(device).eval()
        for p in self.w.parameters():
            p.requires_grad_(False)
        self.device, self.channels, self.chunk, self.eps = device, channels, chunk, eps
        self.bf16 = True

    def standardize(self, d):
        mu = d.mean(-1, keepdim=True)
        sd = d.std(-1, unbiased=False, keepdim=True)
        return (d - mu) / torch.clamp(sd, min=self.eps)

    def inputs(self, gather, idx):
        """gather [nr, T] (one shot), idx LongTensor of receivers -> network input [len(idx), 3, T]."""
        if self.channels == 'replicate':
            x = self.standardize(gather[idx])
            return x[:, None, :].expand(-1, 3, -1).contiguous()
        if self.channels == 'zeros':                        # ablation: trace in Z only, N = E = 0
            x = self.standardize(gather[idx])
            z = torch.zeros_like(x)
            return torch.stack([x, z, z], dim=1)
        nr = gather.shape[0]
        lo, hi = torch.clamp(idx - 1, min=0), torch.clamp(idx + 1, max=nr - 1)
        return torch.stack([self.standardize(gather[idx]), self.standardize(gather[lo]),
                            self.standardize(gather[hi])], dim=1)

    def features(self, x, layers):
        """x [B, 3, T] -> {layer: [B, L, 240]} (bf16 autocast)."""
        with torch.autocast('cuda', dtype=torch.bfloat16, enabled=x.is_cuda and self.bf16):
            f = self.w.feature_extractor(x).transpose(1, 2)
            h, _ = self.w.feature_projection(f)
            out = {}
            if 0 in layers:
                out[0] = h
            if any(k > 0 for k in layers):
                need_hidden = any(0 < k < 6 for k in layers)
                enc = self.w.encoder(h, output_hidden_states=need_hidden)
                for k in layers:
                    if k == 6:
                        out[6] = enc.last_hidden_state
                    elif k > 0:
                        out[k] = enc.hidden_states[k]
        return out

    @torch.no_grad()
    def cache(self, data, layers, store='cpu'):
        """Features of (masked) observed data, all shots: {layer: [ns, nr, L, 240] bf16} on `store`."""
        ns, nr, _ = data.shape
        res = {k: [] for k in layers}
        for s in range(ns):
            parts = {k: [] for k in layers}
            for i0 in range(0, nr, self.chunk):
                idx = torch.arange(i0, min(nr, i0 + self.chunk), device=data.device)
                f = self.features(self.inputs(data[s], idx), layers)
                for k in layers:
                    parts[k].append(f[k].to(torch.bfloat16).to(store))
            for k in layers:
                res[k].append(torch.cat(parts[k]))
        return {k: torch.stack(v) for k, v in res.items()}

    def shot_loss(self, gather, shot, obs_cache, coefs, backward):
        """Sum over receivers of 0.5||F_k(d) - F_k(d_obs)||_F^2 per layer k.

        Returns raw per-layer values; if backward, accumulates d(sum_k coefs[k]*raw_k)/d(gather) into
        gather.grad chunk by chunk (gather must be a leaf with requires_grad).
        """
        layers = sorted(coefs)
        nr = gather.shape[0]
        raw = {k: 0.0 for k in layers}
        for i0 in range(0, nr, self.chunk):
            idx = torch.arange(i0, min(nr, i0 + self.chunk), device=gather.device)
            with torch.set_grad_enabled(backward):
                f = self.features(self.inputs(gather, idx), layers)
                tot = 0.0
                for k in layers:
                    o = obs_cache[k][shot, i0:i0 + len(idx)].to(gather.device, non_blocking=True).float()
                    fk_ = f[k].float()
                    if getattr(self, 'time_avg', False):   # ablation: average features over time (paper's 3-D variant)
                        fk_, o = fk_.mean(1), o.mean(1)
                    lk = 0.5 * (fk_ - o).square().sum()
                    raw[k] += float(lk.detach())
                    tot = tot + coefs[k] * lk
                if backward:
                    tot.backward()
        return raw
