# Foundation Model-Assisted Full Waveform Inversion: reproduction, extensions and salt-model tests

An independent PyTorch implementation of **foundation-model-assisted full waveform inversion (FWI)**
([Alfarhan et al., 2026, arXiv:2608.05763](https://arxiv.org/abs/2608.05763)), four extensions of the method, and a
salt-model study on SEAM Phase I and BP 2004 set up after [Zhao et al. (2022)](https://doi.org/10.1029/2022JB024483).

The method compares simulated and recorded seismograms in the feature space of a **frozen** seismic foundation model,
[SeisLM](https://github.com/liutianlin0121/seisLM), instead of sample by sample. The encoder's weights never change;
only the velocity model is optimised. Because the pretrained features vary smoothly with time shifts, the misfit is
much less prone to cycle skipping than the usual L2 misfit.

## Main results

Final RMS relative velocity error (lower is better). All methods use the same code, data, starting model and
100 + 100 L-BFGS-B iterations.

| Test | L2 | SeisLM (paper's method) | Best of our extensions |
|---|---|---|---|
| Overthrust, 1-D start (start 0.172) | 0.194 | 0.066 | 0.065 (N4, single run) |
| Marmousi, smoothed start (start 0.141) | 0.128 | 0.097 | **0.093** (N1+N2+N4, better from 3 of 3 starts) |
| 1-D inversion test, starts up to 4 periods off (success rate) | 0 % | 66 % | **100 %** (N1, N1+N2+N4) |
| BP 2004, smoothed start (start 0.139) | 0.123 | 0.115 | **0.102** (N1+N2+N4) |
| SEAM, 1-D start (start 0.213) | 0.219 | 0.204 | **0.199** (N5) |

* The paper's central claim reproduces: L2 cycle-skips on Overthrust, the feature misfit does not, and an encoder
  with random weights behaves like L2, so the benefit comes from pretraining.
* Frequency continuation of the feature misfit (N1) is the most effective extension. The same schedule with plain
  L2 (control) recovers only 1.5 % of the 1-D starts.
* On salt, one extension is best in all 6 model/start cases, with clear gains in 2; the others are ties
  (≤ 0.002). From a constant starting model no method recovers the salt.

## Methods

| Name | What it changes |
|---|---|
| L2 | baseline: L2 misfit on early arrivals (stage 1), then on the full data (stage 2) |
| SeisLM | paper's method: feature misfit of the frozen SeisLM-base encoder (block 6) in stage 1, L2 in stage 2 |
| Hybrid | paper's variant: slides from the feature misfit to L2 during stage 1 |
| N1 | frequency continuation of the feature misfit in stage 1 (low-pass at 0.5, 0.7, 1.0 × f0) |
| N2 | multi-layer feature misfit (blocks 4, 5, 6) |
| N4 | gradual stage 2: ramps from the feature misfit to L2 over 50 iterations |
| N5 | adaptive end of stage 1 when the misfit plateaus |
| N1+N2+N4 | combination |
| Control | N1's schedule with the L2 misfit |

## Repository layout

```
fmfwi/              Python package (run from the repository root: python -m fmfwi.<module>)
  core.py           survey and wave simulation (Deepwave), early-arrival mask, frozen SeisLM feature extractor,
                    experiment settings for every model (CONFIGS)
  invert.py         two-stage FWI driver (L-BFGS-B) with all losses and extensions
  segy_read.py      minimal SEG-Y reader
  prepare_*.py      build true and starting models from the raw model files
  gradcheck*.py     adjoint vs finite-difference gradient checks
  diagnostics.py    the paper's 1-D misfit maps and layer-wise shift test
  diag_round2.py    1-D misfit maps for the extensions
  oned_r2.py        our 1-D inversion test (200 random starts, all methods)
  analyze.py, plots_fwi.py, salt_summary.py   figures and tables from the run outputs
jobs/               the exact cluster job files that produced the results
  replication/      gradient checks, 1-D diagnostics, Marmousi and Overthrust with L2 / SeisLM / hybrid
  extensions/       N1, N2, N4, N5, N1+N2+N4 and the control, in 1-D and 2-D
  repeats/          best variants from two perturbed starting models
  salt_study/       SEAM and BP 2004: 30 inversions (5 methods × 3 starts × 2 models)
notebooks/          executed notebooks that reload the saved outputs and redraw every figure and table
data/models/        prepared velocity models (.npz: true model, starting model, water mask)
data/licences/      SEAM licence (CC BY 4.0) and the BP 2004 documents that must accompany the BP data
reporting/          scripts that built the project report, slides, abstracts and explainers
                    (they read the full run outputs in outputs/, which are not in this repository)
```

## Setup

Tested with Python 3.13 on Linux with an NVIDIA GPU (CUDA). `invert.py` requires a GPU.

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
pip install git+https://github.com/liutianlin0121/seisLM.git
```

Download the SeisLM-base weights (MIT licence) into `data/seislm_base/`:

```bash
python -c "from huggingface_hub import snapshot_download; snapshot_download('ltlltl2006/seislm-base', revision='a9e9f79', local_dir='data/seislm_base')"
```

## Usage

```bash
# paper's method on Overthrust from the 1-D starting model
python -m fmfwi.invert --model overthrust --loss seislm --out runs/ot_seislm

# our combination N1+N2+N4 on Marmousi
python -m fmfwi.invert --model marmousi --loss seislm --freq_cont --layers 4,5,6 --s2_hybrid_ramp 50 --out runs/marm_n124

# salt model, with model snapshots and shot gathers for figures
python -m fmfwi.invert --model seam_lin --loss seislm --adaptive --snap_every 10 --gather_shots 0.25,0.5,0.75 --out runs_salt/seam_lin_n5
```

| Method | Flags |
|---|---|
| L2 / SeisLM / Hybrid | `--loss l2` / `--loss seislm` / `--loss hybrid` |
| N1 | `--loss seislm --freq_cont` |
| Control | `--loss l2 --freq_cont` |
| N2 | `--loss seislm --layers 4,5,6` |
| N4 | `--loss seislm --s2_hybrid_ramp 50` |
| N5 | `--loss seislm --adaptive` |
| N1+N2+N4 | `--loss seislm --freq_cont --layers 4,5,6 --s2_hybrid_ramp 50` |
| Repeats | add `--init_seed 1` or `--init_seed 2` (3 % smooth perturbation of the start) |

Models: `marmousi`, `overthrust`, and `{seam,bp2004}_{smooth,lin,const}`. Each run writes `history.jsonl`
(error and misfit per iteration), the final model `v_final.npy` and its arguments to `--out`.
Other experiments: `python -m fmfwi.oned_r2` (1-D inversion test), `python -m fmfwi.diagnostics` (misfit maps),
`python -m fmfwi.gradcheck` (gradient check). The job files in `jobs/` show the exact commands of every result.

## Data

The prepared models in `data/models/` are enough to run every experiment. To rebuild them from the original files,
put the raw files under `data/raw/` and run `python -m fmfwi.prepare_models`, `prepare_seam` or `prepare_bp2004`.

* Marmousi ([Versteeg, 1994](https://doi.org/10.1190/1.1437051)), original model from the Geoazur WIND project.
* SEG/EAGE 3-D Overthrust model (Aminzadeh et al., 1997), 2-D section.
* SEAM Phase I 2-D model, © SEG Advanced Modeling Corporation, [CC BY 4.0](https://seg.org/SEAM/open-data).
* 2004 BP velocity benchmark, courtesy of BP (Billette & Brandsberg-Dahl, 2005). The BP documents in
  `data/licences/` must accompany the data; our modifications are listed in `README_Modification`.

## Limitations

Synthetic data simulated with the same acoustic solver as the inversion, without noise; most settings were run once.
See the discussion in the paper draft for details.

## References

* Alfarhan, Ravasi, Chen, Turkiyyah & Keyes (2026). Foundation model-assisted full waveform inversion. arXiv:2608.05763.
* Liu et al. (2024). SeisLM: a foundation model for seismic waveforms. arXiv:2410.15765.
* Zhao, Sen, Denel, Sun & Williamson (2022). A hybrid optimization framework for seismic full waveform inversion. JGR Solid Earth, 127, e2022JB024483.
* Richardson (2023). Deepwave. https://github.com/ar4/deepwave

## Licence

Code: MIT (see `LICENSE`). The velocity models keep their original licences (see Data).
