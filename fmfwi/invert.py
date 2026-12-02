"""Two-stage FWI with L2 / SeisLM feature / hybrid objectives and the two novelty variants.

Stage 1 (early-arrival mask): objective chosen by --loss
  l2       0.5 sum ||d - d_obs||^2                                       (normalized by its m0 value)
  seislm   0.5 sum ||F(N d) - F(N d_obs)||_F^2, last layer                 (paper Eq. 3)
  hybrid   alpha_i J_L2/J_L2(m0) + (1-alpha_i) J_SeisLM/J_SeisLM(m0), alpha_i = min(1, i/100) (Eq. 4-6)
  --channels neighbor  -> novelty (a): channels (r, r-1, r+1) instead of replication
  --depth_cont         -> novelty (b): feature-depth continuation, phases {6} -> {6,4} -> {6,4,2}
                          (equal weights inside a phase, each layer term normalized at phase start,
                          L-BFGS restarted at each phase, like frequency continuation)
Stage 2: conventional L2 on the full (unmasked) data, started from the stage-1 model.
Optimizer: SciPy L-BFGS-B, velocities in km/s with bounds, water layer fixed.
Resumable: state.json + v_latest.npy are written after every accepted iterate.

Round-2 novelties (2026-11-09), all off by default so earlier runs are unchanged:
  --freq_cont        N1: stage 1 in 3 low-pass bands (zero-phase Butterworth, cutoffs fc_factors x f0, applied to
                         modelled and observed data alike), L-BFGS restarted per band, like depth continuation
  --layers 4,5,6     N2: multi-layer feature loss, equal weights, each layer term normalized at segment start
  --s2_hybrid_ramp N N4: stage 2 = hybrid on the full data, alpha = min(1, i_stage2 / N) (0 = plain L2, paper)
  --adaptive         N5: stage 1 stops when the last 10 iterations reduced J by < plateau_tol of its total
                         reduction so far (min s1_min, max s1_max iterations); stage 2 gets the rest of the
                         stage1_iters + stage2_iters budget
"""
import argparse, inspect, json, math, os, time
from pathlib import Path
import numpy as np
import torch
from scipy.optimize import minimize

from fmfwi.core import ROOT, CONFIGS, Survey, SeisLMFeatures, load_case, velocity_errors


def layer_weights(a):
    ks = [int(k) for k in str(getattr(a, 'layers', '6')).split(',') if k.strip()]
    return {k: 1.0 / len(ks) for k in ks}


def build_segments(a, f0=None):
    s1 = a.stage1_iters
    L = layer_weights(a)
    n1 = math.ceil(s1 / 3); n2 = math.ceil((s1 - n1) / 2); n3 = s1 - n1 - n2
    if a.loss == 'l2':
        base = dict(kind='l2', masked=True)
    elif a.loss == 'hybrid':
        base = dict(kind='hybrid', masked=True, layers=L)
    else:
        base = dict(kind='feat', masked=True, layers=L)
    if getattr(a, 'freq_cont', False):
        fcs = [float(x) * f0 for x in a.fc_factors.split(',')]
        assert len(fcs) == 3
        segs = [dict(base, name=f's1{c}', iters=n, fc=fc) for c, n, fc in zip('abc', (n1, n2, n3), fcs)]
    elif a.loss == 'seislm' and a.depth_cont:
        segs = [dict(name='s1a', kind='feat', masked=True, iters=n1, layers={6: 1.0}),
                dict(name='s1b', kind='feat', masked=True, iters=n2, layers={6: 0.5, 4: 0.5}),
                dict(name='s1c', kind='feat', masked=True, iters=n3, layers={6: 1 / 3, 4: 1 / 3, 2: 1 / 3})]
    else:
        segs = [dict(base, name='s1', iters=s1)]
        if getattr(a, 'adaptive', False):
            segs[0].update(iters=a.s1_max, adaptive=dict(min=a.s1_min, win=10, tol=a.plateau_tol))
    if a.stage2_iters > 0:
        s2 = dict(name='s2', kind='l2', masked=False, iters=a.stage2_iters)
        if getattr(a, 's2_hybrid_ramp', 0) > 0:
            s2.update(kind='hybrid', layers=L, ramp_local=a.s2_hybrid_ramp)
        if getattr(a, 'adaptive', False):
            s2['fill_total'] = a.stage1_iters + a.stage2_iters
        segs.append(s2)
    return segs


def lowpass(x, fc, dt):
    """Zero-phase 4th-order Butterworth-magnitude low-pass along the last axis (|H|^2 as with filtfilt),
    zero-padded to 2x length so there is no wrap-around. Linear, so gradients pass through unchanged."""
    nt = x.shape[-1]
    n = 2 * nt
    f = torch.fft.rfftfreq(n, d=dt).to(x.device)
    h = 1.0 / (1.0 + (f / fc) ** 8)
    return torch.fft.irfft(torch.fft.rfft(x, n=n) * h, n=n)[..., :nt]


class Problem:
    def __init__(self, a, device):
        self.a, self.dev = a, device
        self.cfg = load_case(a.model, device)
        self.sv = Survey(self.cfg, device, shot_batch=a.shot_batch)
        self.vt = self.cfg['v_true']
        self.nw = self.cfg['free'] if 'free' in self.cfg else self.cfg['n_water']   # rows, or cell mask (SEAM)
        t0 = time.time()
        d_obs = self.sv.model_all(self.vt)
        self.amp = float(1.0 / d_obs.abs().max())            # global data scale (same for obs and modelled)
        self.d_obs = d_obs * self.amp
        self.mask = self.sv.early_arrival_mask(self.d_obs)
        self.d_obs_masked = self.d_obs * self.mask
        print(f'observed data {tuple(d_obs.shape)} in {time.time() - t0:.1f}s, amp scale {self.amp:.3e}', flush=True)
        self.fx, self.caches, self.obs_f = None, {}, {}

    @staticmethod
    def data_key(seg):
        return (bool(seg['masked']), seg.get('fc'))

    def observed(self, seg):
        """Observed data as compared in this segment: masked or not, low-passed if seg has 'fc'."""
        key = self.data_key(seg)
        base = self.d_obs_masked if seg['masked'] else self.d_obs
        if key[1] is None:
            return base
        if key not in self.obs_f:
            self.obs_f = {key: lowpass(base, key[1], self.cfg['dt'])}      # keep only the current band
        return self.obs_f[key]

    def ensure_features(self, layers, seg=None):
        seg = seg or dict(masked=True)
        if self.fx is None:
            self.fx = SeisLMFeatures(self.dev, channels=self.a.channels, chunk=self.a.chunk,
                                     random_init=getattr(self.a, 'random_init', False))
            self.fx.time_avg = getattr(self.a, 'time_avg', False)
        key = self.data_key(seg)
        for k in [k for k in self.caches if k != key]:                  # free features of other data/bands
            del self.caches[k]
        cache = self.caches.setdefault(key, {})
        need = [k for k in layers if k not in cache]
        if need:
            t0 = time.time()
            cache.update(self.fx.cache(self.observed(seg), need, store=self.a.cache_store))
            print(f'cached observed features {key} for layers {need} in {time.time() - t0:.1f}s', flush=True)

    @property
    def cache(self):                                                    # back-compat (smoke/gradcheck scripts)
        return self.caches.get((True, None), {})

    def evaluate(self, v, seg, coefs, grad=True):
        """coefs: {'l2': c, 'feat': {k: c_k}} -> (J, raw terms, dJ/dv or None)."""
        raw = {'l2': 0.0}
        fk = coefs.get('feat', {})
        for k in fk:
            raw[f'f{k}'] = 0.0
        if grad:
            v = v.detach().requires_grad_(True)
        obs = self.observed(seg)
        fc = seg.get('fc')
        cache = self.caches.get(self.data_key(seg), {}) if fk else None
        for b in self.sv.batches():
            with torch.set_grad_enabled(grad):
                d = self.sv.model(v, b) * self.amp
            dd = d.detach().requires_grad_(grad)
            with torch.set_grad_enabled(grad):
                md = dd * self.mask[b] if seg['masked'] else dd
                if fc is not None:
                    md = lowpass(md, fc, self.cfg['dt'])
                if coefs.get('l2', 0) > 0:
                    l = 0.5 * (md - obs[b]).square().sum()
                    raw['l2'] += float(l.detach())
                    if grad:
                        (coefs['l2'] * l).backward(retain_graph=bool(fk))
            if fk:
                for j, s in enumerate(b):
                    if grad:
                        g = md[j].detach().requires_grad_(True)
                        r = self.fx.shot_loss(g, s, cache, fk, backward=True)
                        md[j].backward(g.grad, retain_graph=True)
                    else:
                        r = self.fx.shot_loss(md[j], s, cache, fk, backward=False)
                    for k, val in r.items():
                        raw[f'f{k}'] += val
            if grad:
                if dd.grad is not None:
                    d.backward(dd.grad)
                del md
        J = coefs.get('l2', 0) * raw['l2'] + sum(c * raw[f'f{k}'] for k, c in fk.items())
        return J, raw, (v.grad.detach() if grad else None)

    def save_checks(self, out):
        sel = [0, self.sv.ns // 2, self.sv.ns - 1]
        np.savez_compressed(out / 'mask_check.npz', mask=self.mask[sel].half().cpu().numpy(),
                            d_obs=self.d_obs[sel].half().cpu().numpy(), shots=np.array(sel))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', choices=sorted(CONFIGS), required=True)
    ap.add_argument('--loss', choices=['l2', 'seislm', 'hybrid'], required=True)
    ap.add_argument('--channels', choices=['replicate', 'neighbor', 'zeros'], default='replicate')
    ap.add_argument('--time_avg', action='store_true', help='ablation: time-averaged features (one 240-vector per trace)')
    ap.add_argument('--depth_cont', action='store_true')
    ap.add_argument('--random_init', action='store_true', help='ablation: randomly initialized encoder (seed 0)')
    ap.add_argument('--stage1_iters', type=int, default=100)
    ap.add_argument('--stage2_iters', type=int, default=100)
    ap.add_argument('--hybrid_ramp', type=int, default=100)
    ap.add_argument('--layers', default='6', help='N2: comma-separated encoder blocks, e.g. 4,5,6')
    ap.add_argument('--freq_cont', action='store_true', help='N1: stage-1 low-pass continuation')
    ap.add_argument('--fc_factors', default='0.5,0.7,1.0', help='N1: band cutoffs as multiples of f0')
    ap.add_argument('--s2_hybrid_ramp', type=int, default=0, help='N4: stage-2 hybrid ramp length (0 = L2)')
    ap.add_argument('--adaptive', action='store_true', help='N5: plateau-based end of stage 1')
    ap.add_argument('--s1_min', type=int, default=30)
    ap.add_argument('--s1_max', type=int, default=150)
    ap.add_argument('--plateau_tol', type=float, default=0.01)
    ap.add_argument('--init_seed', type=int, default=0,
                    help='repeats: >0 perturbs the start model with a smooth random field (0 = original start model)')
    ap.add_argument('--init_pert', type=float, default=0.03, help='RMS relative amplitude of the start-model perturbation')
    ap.add_argument('--init_corr_m', type=float, default=500.0, help='Gaussian smoothing length (m) of the perturbation')
    ap.add_argument('--shot_batch', type=int, default=5)
    ap.add_argument('--chunk', type=int, default=32)
    ap.add_argument('--cache_store', default='cpu')
    ap.add_argument('--out', required=True)
    ap.add_argument('--max_evals_factor', type=float, default=2.5)
    ap.add_argument('--snap_every', type=int, default=0, help='figures: save the model every N iterations (0 = off)')
    ap.add_argument('--gather_shots', default='',
                    help='figures: shot positions as fractions, e.g. 0.2,0.4,0.6,0.8; observed / modelled / residual '
                         'gathers are saved at the start, at each segment end and at the end (empty = off)')
    a = ap.parse_args()
    torch.manual_seed(0); np.random.seed(0)
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    (out / 'args.json').write_text(json.dumps(vars(a), indent=2))
    dev = torch.device('cuda')
    P = Problem(a, dev)
    if getattr(a, 'init_seed', 0) > 0:
        perturb_start(P, a)
    P.save_checks(out)
    if not (out / 'gathers_init.npz').exists():
        save_gathers(P, P.cfg['v_init'], out, 'init', a)
    run(a, P, out, dev)


@torch.no_grad()
def save_gathers(P, v, out, tag, a):
    """Observed and modelled full-band gathers of a few shots (float16, every 2nd sample) for residual plots."""
    fr = [float(x) for x in str(getattr(a, 'gather_shots', '')).split(',') if x.strip()]
    if not fr:
        return
    shots = sorted({min(P.sv.ns - 1, int(round(f * (P.sv.ns - 1)))) for f in fr})
    dm = P.sv.model(v, shots) * P.amp
    np.savez_compressed(out / f'gathers_{tag}.npz', shots=np.array(shots), dt=P.cfg['dt'] * 2,
                        d_obs=P.d_obs[shots][..., ::2].half().cpu().numpy(), d_mod=dm[..., ::2].half().cpu().numpy(),
                        mask=P.mask[shots][..., ::2].half().cpu().numpy(), rec_x=np.asarray(P.cfg['rec_x']) * P.cfg['dx'],
                        src_x=np.asarray(P.cfg['src_x'])[shots] * P.cfg['dx'])


def perturb_start(P, a):
    """Multiply the start model below the water layer by (1 + init_pert * smooth unit-RMS random field)."""
    v0 = P.cfg['v_init']; nw = P.nw
    nz, nx = v0.shape
    g = torch.Generator(device='cpu').manual_seed(int(a.init_seed))
    w = torch.randn(nz, nx, generator=g, dtype=torch.float64)
    sig = a.init_corr_m / P.cfg['dx']                               # cells
    kz = torch.fft.fftfreq(nz, dtype=torch.float64)[:, None]; kx = torch.fft.fftfreq(nx, dtype=torch.float64)[None, :]
    filt = torch.exp(-2 * (np.pi * sig) ** 2 * (kz ** 2 + kx ** 2))
    f = torch.fft.ifft2(torch.fft.fft2(w) * filt).real
    f = f - f[nw:].mean(); f = f / f[nw:].pow(2).mean().sqrt()
    f[:nw] = 0
    v = (v0.double().cpu() * (1 + a.init_pert * f)).clamp(P.cfg['vmin'], P.cfg['vmax'])
    P.cfg['v_init'] = v.to(v0.dtype).to(v0.device)
    e = velocity_errors(P.cfg['v_init'], P.vt, nw)
    print(f'start model perturbed: seed {a.init_seed}, {a.init_pert:.0%} RMS, {a.init_corr_m:.0f} m -> rms_rel {e["rms_rel"]:.4f}',
          flush=True)


def run(a, P, out, dev):
    """Segmented, resumable L-BFGS-B driver (shared by the 2-D and 3-D problems)."""
    segs = build_segments(a, P.cfg.get('f0'))
    st_path = out / 'state.json'
    state = json.loads(st_path.read_text()) if st_path.exists() else dict(seg=0, it_in_seg=0, it_global=0,
                                                                         n_eval=0, norms={}, done=False)
    if state.get('done'):
        print('already finished'); return
    hist_path = out / 'history.jsonl'
    v = torch.tensor(np.load(out / 'v_latest.npy'), device=dev) if (out / 'v_latest.npy').exists() \
        else P.cfg['v_init'].clone()
    if state['it_global'] == 0:
        e0 = velocity_errors(v, P.vt, P.nw)
        with open(hist_path, 'a') as f:
            f.write(json.dumps(dict(type='iter', it=0, seg='init', **e0)) + '\n')
    if torch.is_tensor(P.nw):
        free = P.nw.clone()
    else:
        free = torch.zeros_like(v, dtype=torch.bool); free[P.nw:] = True
    lo, hi = P.cfg['vmin'] / 1000, P.cfg['vmax'] / 1000

    for si in range(state['seg'], len(segs)):
        seg = segs[si]
        if 'fill_total' in seg:                                     # N5: stage 2 gets the rest of the budget
            seg['iters'] = seg['fill_total'] - (state['it_global'] - state['it_in_seg'])
        remaining = seg['iters'] - state['it_in_seg']
        if remaining <= 0:
            continue
        layers = list(seg.get('layers', {}))
        if layers:
            if 'seg' in inspect.signature(P.ensure_features).parameters:
                P.ensure_features(layers, seg)
            else:                                                   # 3-D problem: masked data only
                P.ensure_features(layers)
        # normalization constants at segment start (kept across resume)
        key = seg['name']
        if key not in state['norms']:
            c0 = {'l2': 1.0 if seg['kind'] in ('l2', 'hybrid') else 0.0,
                  'feat': {k: 1.0 for k in layers}}
            _, raw0, _ = P.evaluate(v, seg, c0, grad=False)
            state['norms'][key] = raw0
            print(f'[{key}] norms {raw0}', flush=True)
        norms = state['norms'][key]
        ctx = dict(it_global=state['it_global'], it_seg=state['it_in_seg'], first_grad_saved=(out / 'grad_first.npy').exists())

        def coefs_now():
            if seg['kind'] == 'l2':
                return {'l2': 1.0 / norms['l2']}
            if seg['kind'] == 'feat':
                return {'feat': {k: w / norms[f'f{k}'] for k, w in seg['layers'].items()}}
            if 'ramp_local' in seg:                                 # N4: ramp counted inside this segment
                alpha = min(1.0, ctx['it_seg'] / seg['ramp_local'])
            else:
                alpha = min(1.0, ctx['it_global'] / a.hybrid_ramp)
            c = {'l2': alpha / norms['l2']}
            if alpha < 1.0:                                         # skip the encoder once fully L2
                c['feat'] = {k: (1 - alpha) * w / norms[f'f{k}'] for k, w in seg['layers'].items()}
            return c

        def unpack(x):
            vv = v.clone()
            vv[free] = torch.tensor(x * 1000.0, dtype=torch.float32, device=dev)
            return vv

        def fun(x):
            t0 = time.time()
            vv = unpack(x)
            c = coefs_now()
            J, raw, g = P.evaluate(vv, seg, c, grad=True)
            state['n_eval'] += 1
            if not ctx['first_grad_saved'] and seg['name'].startswith('s1'):
                np.save(out / 'grad_first.npy', g.cpu().numpy()); ctx['first_grad_saved'] = True
            with open(hist_path, 'a') as f:
                f.write(json.dumps(dict(type='eval', n=state['n_eval'], it=ctx['it_global'], seg=key, J=J,
                                        raw=raw, coefs={k: (v_ if not isinstance(v_, dict) else {str(i): w for i, w in v_.items()})
                                                        for k, v_ in c.items()}, sec=time.time() - t0)) + '\n')
            print(f'[{key}] eval {state["n_eval"]} it {ctx["it_global"]} J={J:.5f} ({time.time() - t0:.1f}s)', flush=True)
            ctx['last_J'] = J
            return J, (g[free].double().cpu().numpy() * 1000.0)

        def callback(xk):
            ctx['it_global'] += 1; ctx['it_seg'] += 1
            vv = unpack(xk)
            np.save(out / 'v_latest.npy', vv.cpu().numpy())
            e = velocity_errors(vv, P.vt, P.nw)
            state.update(seg=si, it_in_seg=ctx['it_seg'], it_global=ctx['it_global'])
            st_path.write_text(json.dumps(state))
            with open(hist_path, 'a') as f:
                f.write(json.dumps(dict(type='iter', it=ctx['it_global'], seg=key, n_eval=state['n_eval'], **e)) + '\n')
            print(f'[{key}] iter {ctx["it_global"]} rms_rel={e["rms_rel"]:.4f} rel_l2={e["rel_l2"]:.4f}', flush=True)
            se = getattr(a, 'snap_every', 0)
            if se and ctx['it_global'] % se == 0:
                (out / 'snaps').mkdir(exist_ok=True)
                np.save(out / 'snaps' / f'v_{ctx["it_global"]:04d}.npy', vv.half().cpu().numpy())
            ad = seg.get('adaptive')
            if ad:                                                  # N5: plateau test on accepted-iterate J
                jh = state.setdefault('jhist', {}).setdefault(key, [1.0])   # J(m0) = 1 by normalization
                jh.append(ctx['last_J'])
                st_path.write_text(json.dumps(state))
                n, w = len(jh) - 1, ad['win']
                if n >= max(ad['min'], w):
                    drop_w, drop_t = jh[-1 - w] - jh[-1], jh[0] - jh[-1]
                    if drop_t > 0 and drop_w < ad['tol'] * drop_t:
                        print(f'[{key}] plateau at it {n}: last-{w} drop {drop_w:.4g} < {ad["tol"]} x {drop_t:.4g}',
                              flush=True)
                        raise StopIteration

        x0 = (v[free] / 1000.0).double().cpu().numpy()
        res = minimize(fun, x0, jac=True, method='L-BFGS-B', callback=callback,
                       bounds=[(lo, hi)] * x0.size,
                       options=dict(maxiter=remaining, maxfun=int(a.max_evals_factor * remaining) + 5,
                                    maxcor=10, gtol=1e-12))
        v = unpack(res.x)
        np.save(out / 'v_latest.npy', v.cpu().numpy())
        np.save(out / f'v_end_{key}.npy', v.cpu().numpy())
        if hasattr(P, 'sv'):
            save_gathers(P, v, out, f'end_{key}', a)
        print(f'[{key}] finished: {res.message} nit={res.nit} nfev={res.nfev}', flush=True)
        with open(hist_path, 'a') as f:
            f.write(json.dumps(dict(type='segment_end', seg=key, message=str(res.message), nit=int(res.nit),
                                    nfev=int(res.nfev), it=ctx['it_global'], **velocity_errors(v, P.vt, P.nw))) + '\n')
        # L2 stalls before producing a usable model are reported, not hidden
        state.update(seg=si + 1, it_in_seg=0, it_global=ctx['it_global'])
        st_path.write_text(json.dumps(state))
    state['done'] = True
    st_path.write_text(json.dumps(state))
    np.save(out / 'v_final.npy', v.cpu().numpy())
    print('done', velocity_errors(v, P.vt, P.nw), flush=True)


if __name__ == '__main__':
    main()
