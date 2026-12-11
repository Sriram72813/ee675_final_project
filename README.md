# When Do Linear Neural Dynamics Suffice? — handwriting decoding under data scarcity

EE675/BME675 (NeuroAI) final project. Single-character classification from motor-cortex
threshold crossings (Willett et al., 2021), comparing:

| Model | Representation | Temporal dynamics |
|---|---|---|
| Static LR | linear, time-averaged | none |
| Temporal LR (optional baseline) | linear, 5 time chunks | none (coarse timing) |
| Linear SSM (EM + Kalman/RTS) | linear | linear |
| DFINE (official torchDFINE model) | nonlinear MLP manifold | linear + Kalman |
| GRU | learned nonlinear | nonlinear recurrent |

under three kinds of data scarcity: training trials (2–20/char), electrodes (16–192), and missing
time bins at test (0–90 %), plus an accuracy–complexity comparison.

## Results (session t5.2019.05.08, 3 splits; mean accuracy, chance 3.2%)

| | Static LR | Temporal LR | Linear SSM | DFINE | GRU |
|---|---|---|---|---|---|
| 2 trials/char | 14% | 30% | **41%** | 22% | 10% |
| 20 trials/char | 65% | **84%** | **84%** | 73% | 65% |
| 16 electrodes | 14% | 36% | 41% | **46%** | 17% |
| 75% bins missing | 35% | 69% | **75%** | 26% | 11% |
| parameters | 6k | 30k | 18k | 24k | 52k |

1. The linear SSM is best or tied at every training size and beats the GRU on every split; its
   advantage over timing-only temporal LR is confined to the scarcest-label regime (2 trials/char).
2. DFINE's nonlinear embedding wins only with few electrodes (16); linear models lead at 128+.
3. Under test-time masking the SSM degrades gracefully while DFINE collapses despite Kalman
   inference: its learned transition matrix is unstable (largest |eigenvalue| 1.18–1.24 vs 0.99,
   all splits; `latent_recovery.py`, figure `figS_latent_recovery.png`).

Figures: `figures/fig1`–`fig5`, `figS`. Raw rows: `results/results.csv`; per-split paired
differences: `results/paired_differences.csv`. Deck: `EE675_final_presentation.pptx`
(rebuild with `./make_deck.sh`). Hyper-parameter selection: `TUNING.md`.

## 1. Get the data (one manual step)

Dryad blocks scripted downloads, so do this in a browser:

1. Download `handwritingBCIData.tar.gz` (1.4 GB) from https://doi.org/10.5061/dryad.wh70rxwmv and extract it.
2. Compress one session's single-letter file (needs numpy + scipy):
   ```bash
   python extract_session.py handwritingBCIData/Datasets/t5.2019.05.08/singleLetters.mat
   ```
   This writes `singleLetters_t5.2019.05.08.npz` (uint8 counts, a few MB).
3. Put it at `data/singleLetters.npz` (rename it). Either copy it locally, or upload it to
   the `main` branch on GitHub (Add file → Upload files) so a cloud session can use it.

Then verify the structure and the go-cue bin (the script checks the cube alignment against the
continuous recording):
```bash
HW_DATA=data/singleLetters.npz python preprocess.py --inspect --data data/singleLetters.npz
```
If the reported go-cue offset differs from `GO_BIN = 50` in `config.py`, update it.

## 2. Run

```bash
pip install numpy scipy scikit-learn pandas matplotlib torch
export HW_DATA=data/singleLetters.npz
python tune.py --model gru         # one-time check on a validation split of the TRAINING pool
python tune.py --model dfine       # (test trials are never used); copy the best values into config.py
python run_all.py --benchmark      # time one fit of each model
python run_all.py --reps 0 1 2     # all three experiments; resumable, results/results.csv
python plot_results.py             # figures/fig1..fig5 + results/summary.csv, paired_differences.csv
python slide_facts.py              # results/facts.json (numbers for the slides)
cd slides && npm install pptxgenjs@3.12.0 && node make_slides.js ../figures ../results/facts.json ../EE675_final_presentation.pptx
```
Measured cost per fit on 4 CPU cores (synthetic data of the same size): static LR ≈ 3 s,
temporal LR ≈ 10 s, SSM ≈ 10 s, GRU ≈ 30 s, DFINE ≈ 75 s. Three repetitions of everything take
about 45 minutes.

## Design decisions (all fixed before seeing test data)

* Window 0–1.2 s after go cue, 20 ms bins (T = 60), sqrt transform, per-electrode z-score fit on the
  training trials of each fit.
* Splits: per repetition, 7 test trials per character are held out; the other 20 form an ordered
  pool, and the 2/5/10/20-trial training sets are nested prefixes of it. Electrode subsets are
  nested prefixes of a random permutation. Time-bin masks are nested (exactly `round(f·T)` bins
  missing per trial). All are identical across models.
* Readout: StandardScaler + L2 multinomial logistic regression; penalty chosen by stratified
  inner CV on the training data only (validation data comes out of the labeled budget).
* SSM: d = 32 (chosen from 8/16/32 on validation, see TUNING.md; capped at the number of electrodes, so d = 16 with 16 electrodes), PCA initialization, 20 EM iterations, diagonal R, information-form Kalman filter
  (never inverts a 192×192 matrix) and RTS smoother. Tested against a naive KF/RTS (≤1e-15
  difference with masks) and the EM log-likelihood is monotone.
* Missing bins: the Kalman filter (SSM, DFINE) skips the measurement update; GRU sees
  mean imputation (0 after z-scoring); static/temporal LR average observed bins only. Masked bins
  are also zeroed in the input for every model so nothing can leak.
* DFINE: the official model code (`third_party/torchDFINE`, unchanged, upstream commit in
  `UPSTREAM_COMMIT.txt`); only the trainer is replaced by a minimal loop with the torchDFINE
  defaults (Adam, grad-clip 1, 1–4-step-ahead MSE, L2 on NN weights). Unsupervised; smoothed
  dynamic latents feed the same readout as the SSM.
* Parameter counts include the readout. Repeated splits overlap, so figures show the range across
  splits and the paired table reports mean / min / max of per-split differences, not p-values.

## Files

`config.py` settings · `preprocess.py` loading/splits/masks · `models.py` LR, SSM, GRU ·
`dfine_model.py` DFINE adapter · `experiments.py` sweeps · `run_all.py` entry point ·
`plot_results.py` figures · `slide_facts.py` + `slides/make_slides.js` deck ·
`make_synthetic.py` synthetic file in the same format, **for pipeline testing only**.


Claude Code was used to assist in writing the code for this final project.
