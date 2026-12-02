"""Build the 2-D velocity models used in the experiments (run locally; writes data/models/*.npz).

Marmousi: original Marmousi (Geoazur vp.bin, 2301 x 751 at 4 m, SHA-256 checked when downloaded),
  resampled to 15 m over 0-9 km x 0-3 km (601 x 201) with a 300 m, 1500 m/s water layer added on
  top -> 601 x 221 at 15 m (paper Sec. 3.2). The paper's Data section cites Marmousi II while its code
  uses Marm.bin; Fig. 5 (5.5 km/s layers) matches the original model, so we use that (documented
  inference). Initial model: Gaussian-smoothed true model below the water layer.
Overthrust 2-D: SEG/EAGE 3-D Overthrust (Zenodo 4252588, overthrust_3D_true_model.h5), inline 456
  along y (y = 11.375 km), first 501 x-samples (12.5 km), 187 depth samples at 25 m, plus a 500 m
  water column (20 rows at 1500 m/s) -> 207 x 501 (paper Sec. 3.3.1). Initial model: laterally
  invariant linear v(z) below the water.
"""
import argparse, json
from pathlib import Path
import numpy as np
from scipy.ndimage import gaussian_filter, map_coordinates

ROOT = Path(__file__).resolve().parents[1]


def rel_errors(v, vt, free):
    d = (v - vt)[free]
    return dict(rel_l2=float(np.linalg.norm(d) / np.linalg.norm(vt[free])),
                rms_rel=float(np.sqrt(np.mean((d / vt[free]) ** 2))))


def marmousi(sigma):
    raw = np.fromfile(ROOT / 'data/raw/marmousi_vp_upstream.bin', dtype='<f4')
    vp = raw.reshape(2301, 751).T.astype(np.float64)          # [z=751, x=2301], 4 m
    assert vp[0].max() < 1600, 'unexpected layout'
    zq = np.arange(201) * 15.0 / 4.0                           # 0..3000 m
    xq = np.arange(601) * 15.0 / 4.0                           # 0..9000 m
    Z, X = np.meshgrid(zq, xq, indexing='ij')
    v = map_coordinates(vp, [Z, X], order=1, mode='nearest')
    nw = 20
    vt = np.vstack([np.full((nw, 601), 1500.0), v]).astype(np.float32)
    v0 = vt.copy().astype(np.float64)
    sub = gaussian_filter(v.astype(np.float64), sigma=sigma, mode='nearest')
    v0[nw:] = sub
    return vt, v0.astype(np.float32), nw


def overthrust(h5path):
    import h5py
    with h5py.File(h5path, 'r') as f:
        keys = list(f.keys())
        info = {k: (f[k].shape, str(f[k].dtype)) for k in keys}
        print('h5 keys', info)
        m = np.array(f['m']) if 'm' in f else np.array(f[keys[0]])
        n = np.array(f['n']) if 'n' in f else None
        d = np.array(f['d']) if 'd' in f else None
        print('n', n, 'd', d)
    # JUDI convention: m = squared slowness in s^2/km^2, array shaped (nx, ny, nz)
    v3 = 1.0 / np.sqrt(m) * 1000.0 if m.max() < 1.0 else m.astype(np.float64)
    print('3d shape', v3.shape, 'v range', v3.min(), v3.max())
    return v3


def overthrust_2d(v3):
    # Zenodo/JUDI file: stored (z, y, x) = (207, 801, 801) at 25 m; the 500 m water column (20 rows of
    # 1500 m/s) is already on top of the 187 geological samples.
    nw = 20
    assert v3.shape == (207, 801, 801) and np.allclose(v3[:nw], 1500.0) and not np.allclose(v3[nw], 1500.0)
    # inline 456 (index 455) of the last axis, first 501 samples (12.5 km) of the middle axis; this is
    # the orientation that reproduces the paper's Fig. 9 (checked visually against both other cuts).
    v = v3[nw:, :501, 455].astype(np.float64)
    vt = np.vstack([np.full((nw, v.shape[1]), 1500.0), v]).astype(np.float32)
    # 2.0 -> 6.0 km/s linear below the water bottom: gives RMS relative error 0.1725, matching the
    # paper's 2-D Overthrust starting error (~0.17, Fig. 10b) and the colours of Fig. 9(b).
    top, bot = 2000.0, 6000.0
    lin = np.linspace(top, bot, v.shape[0])[:, None] * np.ones((1, v.shape[1]))
    v0 = np.vstack([np.full((nw, v.shape[1]), 1500.0), lin]).astype(np.float32)
    return vt, v0, nw


def overthrust_3d(v3, top=2000.0, bot=6000.0):
    """Paper Sec. 3.3.2: upper 180 depth, first 280 crossline, first 400 inline samples of the original
    (z, y, x) array, decimated by 2 -> 90 x 140 x 200 at 50 m; plus a 500 m water column (10 rows) ->
    100 x 140 x 200. Initial model: laterally invariant linear v(z) below the water (top/bot calibrated
    to the paper's starting error 0.266)."""
    nw25 = 20
    assert v3.shape == (207, 801, 801)
    # Inline = the file's middle axis (the axis of our 2-D section, whose thrust matches Fig. 9);
    # crossline = last axis. Take 400 inline x 280 crossline, then transpose to (z, y=crossline, x=inline).
    geo = v3[nw25:nw25 + 180:2, :400:2, :280:2].astype(np.float64).transpose(0, 2, 1)   # (90, 140, 200)
    nw = 10
    vt = np.concatenate([np.full((nw,) + geo.shape[1:], 1500.0), geo]).astype(np.float32)
    lin = np.linspace(top, bot, geo.shape[0])[:, None, None] * np.ones((1,) + geo.shape[1:])
    v0 = np.concatenate([np.full((nw,) + geo.shape[1:], 1500.0), lin]).astype(np.float32)
    return vt, v0, nw


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--sigma', type=float, default=30.0)
    ap.add_argument('--only', default='both')
    a = ap.parse_args()
    out = ROOT / 'data/models'
    out.mkdir(parents=True, exist_ok=True)
    if a.only in ('both', 'marmousi'):
        vt, v0, nw = marmousi(a.sigma)
        free = np.zeros_like(vt, bool); free[nw:] = True
        print('marmousi', vt.shape, vt.min(), vt.max(), 'init errors', rel_errors(v0, vt, free))
        np.savez(out / 'marmousi.npz', v_true=vt, v_init=v0, n_water=nw, dx=15.0, sigma=a.sigma)
    if a.only in ('both', 'overthrust'):
        v3 = overthrust(ROOT / 'data/raw/overthrust_3D_true_model.h5')
        vt, v0, nw = overthrust_2d(v3)
        free = np.zeros_like(vt, bool); free[nw:] = True
        print('overthrust2d', vt.shape, vt.min(), vt.max(), 'init errors', rel_errors(v0, vt, free))
        np.savez(out / 'overthrust2d.npz', v_true=vt, v_init=v0, n_water=nw, dx=25.0)
    if a.only in ('all', 'overthrust3d'):
        # 2.0 -> 6.0 km/s (same profile as 2-D, matches the colours of Fig. 13b) gives RMS error 0.177;
        # the paper reports 0.266, which no linear profile resembling Fig. 13b reproduces (1.5 -> 5.0 km/s
        # would give 0.308). Kept the figure-consistent profile and documented the difference.
        v3 = overthrust(ROOT / 'data/raw/overthrust_3D_true_model.h5')
        vt, v0, nw = overthrust_3d(v3)
        free = np.zeros_like(vt, bool); free[nw:] = True
        print('overthrust3d', vt.shape, vt.min(), vt.max(), 'init errors', rel_errors(v0, vt, free))
        np.savez(out / 'overthrust3d.npz', v_true=vt, v_init=v0, n_water=nw, dx=50.0)
