"""2004 BP velocity-estimation benchmark, left (Western Gulf of Mexico) part -> data/models/bp2004_<start>.npz.

Data courtesy of BP (Frederic Billette); reference Billette & Brandsberg-Dahl (2005), EAGE abstract. Distribution
terms: documentation must accompany the data; modifications are recorded in data/raw/bp2004/README_Modification.
Original grid 12.5 m (x) x 6.25 m (z), 5395 x 1911, 67.4 km x 11.9 km.

Stand-in for the Gulf of Mexico blind-test model of Zhao et al. (2022, Sec. 3.2), which is not publicly available.
Crop 0-22 km x 0-8 km, resampled to 37.5 m (same grid as our SEAM set-up). Starting models: (a) constant 1.7 km/s
below the sea floor (the start used by Zhao et al. for their Gulf of Mexico test), (b) true model smoothed with a
Gaussian of sigma = 0.375 km, (c) 1-D linear gradient below the sea floor. Water from BP's water-layer index file.

Run:  python -m fmfwi.prepare_bp2004
"""
from pathlib import Path
import numpy as np
from scipy.ndimage import gaussian_filter, map_coordinates
from fmfwi.segy_read import read_segy

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / 'data/raw/bp2004/extracted'
DX0, DZ0 = 12.5, 6.25
X0, X1, Z1 = 0.0, 22000.0, 8000.0
H = 37.5


def main():
    vp = read_segy(RAW / 'vel_exact.segy')[0].T.astype(np.float64)            # [z, x]
    wbi = read_segy(RAW / 'wbindex.segy')[0].T                                 # 1 in water
    xs = np.arange(X0, X1 + 1e-6, H); zs = np.arange(0.0, Z1 + 1e-6, H)
    zz, xx = np.meshgrid(zs / DZ0, xs / DX0, indexing='ij')
    vt = map_coordinates(vp, [zz, xx], order=1, mode='nearest')
    wat = map_coordinates(wbi.astype(np.float64), [zz, xx], order=0, mode='nearest') > 0.5
    wb = np.array([np.where(wat[:, j])[0].max() + 1 if wat[:, j].any() else 0 for j in range(vt.shape[1])])
    water = np.arange(vt.shape[0])[:, None] < wb[None, :]
    v_water = float(np.median(vt[water]))
    vt[water] = v_water
    n_water = int(wb.min()); nz, nx = vt.shape
    starts = {}
    s = np.full_like(vt, 1700.0); s[water] = v_water; starts['const'] = s
    s = gaussian_filter(vt, sigma=375.0 / H, mode='nearest'); s[water] = v_water; starts['smooth'] = s
    zrow = np.arange(nz)[:, None] - wb[None, :]
    s = 1600.0 + (4000.0 - 1600.0) * np.clip(zrow, 0, None) / (nz - wb.min()); s[water] = v_water; starts['lin'] = s
    for k, s in starts.items():
        np.savez_compressed(ROOT / 'data/models' / f'bp2004_{k}.npz', v_true=vt.astype(np.float32),
                            v_init=s.astype(np.float32), n_water=n_water, free=~water, x0_m=X0, h_m=H)
        d = (s - vt)[~water]
        print(f'bp2004_{k}: grid {nz} x {nx} at {H} m, water {v_water:.0f} m/s rows {n_water}-{wb.max()}, '
              f'v {vt.min():.0f}-{vt.max():.0f}, start rms_rel {np.sqrt(np.mean((d / vt[~water]) ** 2)):.4f}')


if __name__ == '__main__':
    main()
