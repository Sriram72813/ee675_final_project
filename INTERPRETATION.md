# Reading the results — outcome → interpretation → caveat

Use this after `./make_deck.sh` has produced real figures. Pick the row that matches what you
actually see; do not pick the row that matches the hypothesis.

## Exp 1 — training trials per character

| What you see | What it supports | What it does not show |
|---|---|---|
| SSM ≥ GRU at 2–5 trials, GRU catches up / overtakes at 20 | Linear latent structure (learned without labels) acts as a regularizer; nonlinear capacity needs more labels to pay off. A crossover is the cleanest version of the hypothesis. | That neural dynamics are nonlinear: the GRU also differs in objective (supervised), size and readout. |
| SSM ≥ GRU at every size | In this whole range the data never become rich enough for the GRU's ~50k parameters; 20 trials × 31 classes is still "small data". | That a GRU could never win — larger data, augmentation, or pretraining could change it. |
| GRU ≥ SSM at every size | Supervised end-to-end training extracts class information the unsupervised SSM (fit to reconstruct activity) discards. | That linear dynamics are inadequate — the SSM latents are not trained for classification. |
| Temporal LR ≈ SSM | The gain is from keeping *timing*, not from modeling *dynamics*. Important honest negative. | — |
| DFINE > SSM (same readout) | A nonlinear observation embedding helps even with linear latent dynamics — the cleanest controlled comparison in the project. | — |
| DFINE < SSM at low data, ≥ at high data | The MLP embedding costs data before it pays off (same story as GRU, smaller scale). | — |

## Exp 2 — electrodes

* Saturation well before 192 → electrodes are **redundant**: activity lives on a low-dimensional
  manifold, so a subset still pins down the latent state (link to latent-dimensionality ideas from
  the course).
* A model that degrades most at 16 electrodes relies on fine spatial detail (often the
  high-dimensional input models, static/temporal LR or GRU).
* Remember electrodes are random subsets; real electrode loss is not random (it can be
  array-specific), so this is a best-case redundancy estimate.

## Exp 3 — missing time bins (test-time masking, trained on complete trials)

* SSM / DFINE retaining accuracy → **explicit state estimation**: the Kalman filter propagates the
  state with A at missing bins and the smoother uses later observations; the posterior covariance
  grows honestly instead of seeing fake zeros.
* GRU collapsing → it was never trained with gaps and sees mean-imputed zeros (distribution
  shift). This tests *this* GRU recipe, not recurrent models in general; masking augmentation
  during training would likely help (say so if asked).
* Temporal LR degrading slowly → averaging observed bins is itself a reasonable missing-data
  strategy at coarse time scales; dynamics matter most at extreme masking (75–90%).

## Complexity

Report accuracy per parameter and fit time. A model that is within ~2 points of the best with
~5× fewer parameters and seconds of training is the practical recommendation for frequent
recalibration.

## Likely questions (1 minute of Q&A)

1. *Is the comparison fair — the SSM is unsupervised?* Yes and that is the point: the SSM learns
   dynamics without labels, then a linear readout. DFINE uses the identical readout, so SSM vs
   DFINE is the controlled test of nonlinearity; GRU vs SSM is the practical comparison.
2. *Why smoothing, not filtering?* Offline single-character classification; causal filtering is a
   one-line change (`kalman_smooth` → forward pass only) and would be the next step for online use.
3. *Did you tune on the test set?* No. LR penalties use inner CV on training trials; the GRU and
   DFINE step budgets were set once on a validation split of the training pool (`tune.py`).
4. *How many repeats / significance?* 3 overlapping stratified splits; I report per-split paired
   differences (results/paired_differences.csv) descriptively, not p-values.
5. *Why not a foundation model?* Out of scope; fine-tuning on spikes would take more time than
   the course allowed and answers a different question (transfer, not data-regime structure).
