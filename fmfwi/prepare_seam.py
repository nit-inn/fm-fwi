"""SEAM Phase I 2-D salt model -> data/models/seam_<start>.npz (true model, starting model, free-cell mask).

Source: SEAM Phase I Elastic Earth Model subset 2-D (North 23,900 m), SEG Advanced Modeling Corp., CC BY 4.0,
https://seg.org/SEAM/open-data. Original grid: 20 m (x) x 10 m (z), 1751 x 1501 points, Vp 1490-4800 m/s.

Following Zhao et al. (2022, JGR Solid Earth, e2022JB024483, Sec. 3.1): a ~22 km x 7.5 km section around the salt
body, inverted on a ~37.5 m grid, 4 Hz Ricker, starting models (a) constant 1.6 km/s below the sea floor and
(b) true model smoothed with a Gaussian of sigma = 0.375 km, both with the true water column. We add (c) a 1-D
linear gradient below the sea floor (the type of start used in our Overthrust test).
Crop window and grid are ours (the paper gives only grid sizes).

Run:  python -m fmfwi.prepare_seam
"""
import numpy as np
from scipy.ndimage import gaussian_filter, map_coordinates
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
from fmfwi.segy_read import read_segy

SRC = ROOT / 'data/raw/seam/extracted/SEAM_I_2D_Model/SEAM_Vp_Elastic_N23900.sgy'
DX0, DZ0 = 20.0, 10.0               # original grid (m)
X0, X1, Z1 = 4000.0, 26000.0, 7500.0  # crop (m)
H = 37.5                            # new grid (m)
V_WATER = 1490.0


def main():
    v, info = read_segy(SRC)
    vp = v.T.astype(np.float64)                                  # [z, x]
    xs = np.arange(X0, X1 + 1e-6, H); zs = np.arange(0.0, Z1 + 1e-6, H)
    zz, xx = np.meshgrid(zs / DZ0, xs / DX0, indexing='ij')
    vt = map_coordinates(vp, [zz, xx], order=1, mode='nearest')
    water = vt < V_WATER + 1.0                                      # water cells (sea floor varies laterally)
    # treat any cell above the deepest water cell of its column as water too (no isolated water pockets)
    wb = np.array([np.where(water[:, j])[0].max() + 1 if water[:, j].any() else 0 for j in range(vt.shape[1])])
    water = np.arange(vt.shape[0])[:, None] < wb[None, :]
    vt[water] = V_WATER
    n_water = int(wb.min())                                         # rows that are water everywhere
    nz, nx = vt.shape
    starts = {}
    # (a) constant 1.6 km/s below the sea floor
    s = np.full_like(vt, 1600.0); s[water] = V_WATER; starts['const'] = s
    # (b) Gaussian smoothing sigma = 0.375 km (paper), water restored
    s = gaussian_filter(vt, sigma=375.0 / H, mode='nearest'); s[water] = V_WATER; starts['smooth'] = s
    # (c) 1-D linear gradient from 1.6 km/s at the sea floor to 4.0 km/s at the bottom of the section
    zrow = np.arange(nz)[:, None] - wb[None, :]
    s = 1600.0 + (4000.0 - 1600.0) * np.clip(zrow, 0, None) / (nz - wb.min()); s[water] = V_WATER; starts['lin'] = s
    out = ROOT / 'data/models'
    for k, s in starts.items():
        np.savez_compressed(out / f'seam_{k}.npz', v_true=vt.astype(np.float32), v_init=s.astype(np.float32),
                            n_water=n_water, free=~water, x0_m=X0, h_m=H)
        d = (s - vt)[~water]
        print(f'seam_{k}: grid {nz} x {nx} at {H} m, water rows {n_water}-{wb.max()}, '
              f'start rms_rel (below water) {np.sqrt(np.mean((d / vt[~water]) ** 2)):.4f}')


if __name__ == '__main__':
    main()
