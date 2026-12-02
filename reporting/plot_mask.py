"""Plot observed gathers (trace-normalized) with the stage-1 mask boundary (red) for a visual check."""
import numpy as np, matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

f, ax = plt.subplots(2, 3, figsize=(15, 8))
for r, (n, dt) in enumerate([('marm', 0.001), ('ot', 0.0015)]):
    z = np.load(f'outputs/mask_check/{n}.npz')
    d, m = z['d_obs'].astype(float), z['mask'].astype(float)
    for c in range(3):
        g = d[c] / np.abs(d[c]).max(axis=1, keepdims=True)
        a = ax[r, c]
        a.imshow(g.T, cmap='gray', aspect='auto', vmin=-0.3, vmax=0.3, extent=[0, g.shape[0], g.shape[1] * dt, 0])
        a.contour(np.arange(g.shape[0]), np.arange(g.shape[1]) * dt, m[c].T, levels=[0.5], colors='r')
        a.set_title(f'{n} shot {z["shots"][c]}')
plt.tight_layout()
plt.savefig('outputs/mask_check/mask_check.png', dpi=60)
