"""Build the final report (Word) from the project's results and figures.

  python report/make_report.py          -> report/EE675_final_report.docx
Numbers quoted in the text were taken from results/results.csv, results/paired_differences.csv
and results/latent_recovery_s*.csv (session t5.2019.05.08, 3 splits).
"""
from pathlib import Path
from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[1]
FIG = ROOT / "figures"
OUT = ROOT / "report" / "EE675_final_report.docx"
RED = RGBColor(0x99, 0x00, 0x00)

doc = Document()
sec = doc.sections[0]
sec.page_width, sec.page_height = Inches(8.5), Inches(11)
for side in ("left_margin", "right_margin", "top_margin", "bottom_margin"):
    setattr(sec, side, Inches(1))

st = doc.styles["Normal"]
st.font.name = "Calibri"
st.element.rPr.rFonts.set(qn("w:eastAsia"), "Calibri")
st.font.size = Pt(11)
st.paragraph_format.space_after = Pt(5)
st.paragraph_format.line_spacing = 1.08
for name, size in (("Heading 1", 14), ("Heading 2", 12)):
    h = doc.styles[name]
    h.font.name = "Calibri"; h.font.size = Pt(size); h.font.bold = True; h.font.color.rgb = RED
    h.element.rPr.rFonts.set(qn("w:asciiTheme"), "")
    h.paragraph_format.space_before = Pt(10 if size == 14 else 7)
    h.paragraph_format.space_after = Pt(4)

# page numbers in footer
fp = sec.footer.paragraphs[0]
fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
for kind, text in (("begin", None), (None, "PAGE"), ("end", None)):
    r = fp.add_run()
    if kind:
        el = OxmlElement("w:fldChar"); el.set(qn("w:fldCharType"), kind); r._r.append(el)
    else:
        el = OxmlElement("w:instrText"); el.set(qn("xml:space"), "preserve"); el.text = text; r._r.append(el)
    r.font.size = Pt(9)


def P(text="", bold_lead=None, italic=False, align=None, size=None, after=None):
    p = doc.add_paragraph()
    if bold_lead:
        r = p.add_run(bold_lead); r.bold = True
        if size: r.font.size = Pt(size)
    r = p.add_run(text); r.italic = italic
    if size: r.font.size = Pt(size)
    if align: p.alignment = align
    if after is not None: p.paragraph_format.space_after = Pt(after)
    return p


def B(items, style="List Bullet"):
    for it in items:
        p = doc.add_paragraph(style=style)
        p.paragraph_format.space_after = Pt(2)
        if isinstance(it, tuple):
            r = p.add_run(it[0]); r.bold = True
            p.add_run(it[1])
        else:
            p.add_run(it)


def EQ(text):
    p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(3)
    r = p.add_run(text); r.italic = True; r.font.name = "Cambria"; r.font.size = Pt(11)


def FIGURE(files, widths, caption):
    if len(files) == 1:
        p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_after = Pt(0); p.paragraph_format.keep_with_next = True
        p.add_run().add_picture(str(FIG / files[0]), width=Inches(widths[0]))
    else:
        t = doc.add_table(rows=1, cols=len(files)); t.alignment = WD_TABLE_ALIGNMENT.CENTER
        for c, f, w in zip(t.rows[0].cells, files, widths):
            cp = c.paragraphs[0]; cp.alignment = WD_ALIGN_PARAGRAPH.CENTER
            cp.add_run().add_picture(str(FIG / f), width=Inches(w))
    cap = doc.add_paragraph(); cap.paragraph_format.space_after = Pt(8)
    lead, rest = caption.split(".", 1)
    r = cap.add_run(lead + "."); r.bold = True; r.font.size = Pt(9.5)
    r = cap.add_run(rest); r.font.size = Pt(9.5)


def TABLE(header, rows, widths, caption, bold_cells=()):
    cap = doc.add_paragraph(); cap.paragraph_format.space_after = Pt(2); cap.paragraph_format.keep_with_next = True
    lead, rest = caption.split(".", 1)
    r = cap.add_run(lead + "."); r.bold = True; r.font.size = Pt(9.5)
    r = cap.add_run(rest); r.font.size = Pt(9.5)
    t = doc.add_table(rows=1 + len(rows), cols=len(header)); t.style = "Light Grid Accent 1" if False else "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for j, h in enumerate(header):
        c = t.rows[0].cells[j]; c.text = ""
        rr = c.paragraphs[0].add_run(h); rr.bold = True; rr.font.size = Pt(9.5)
        shd = OxmlElement("w:shd"); shd.set(qn("w:val"), "clear"); shd.set(qn("w:fill"), "F2F2F2")
        c._tc.get_or_add_tcPr().append(shd)
    for i, row in enumerate(rows, 1):
        for j, v in enumerate(row):
            c = t.rows[i].cells[j]; c.text = ""
            rr = c.paragraphs[0].add_run(str(v)); rr.font.size = Pt(9.5)
            if (i - 1, j) in bold_cells: rr.bold = True
    for ri, row in enumerate(t.rows):
        trPr = row._tr.get_or_add_trPr(); cs = OxmlElement("w:cantSplit"); trPr.append(cs)
        for j, w in enumerate(widths):
            row.cells[j].width = Inches(w)
            pf = row.cells[j].paragraphs[0].paragraph_format
            pf.space_after = Pt(0)
            pf.keep_with_next = ri < len(t.rows) - 1      # keep the whole table on one page
    doc.add_paragraph().paragraph_format.space_after = Pt(2)


# =====================================================================================
# Title
# =====================================================================================
t = doc.add_paragraph(); t.alignment = WD_ALIGN_PARAGRAPH.CENTER; t.paragraph_format.space_after = Pt(2)
r = t.add_run("When Do Linear Neural Dynamics Suffice?\nA Data-Regime Analysis of Handwriting Decoding")
r.bold = True; r.font.size = Pt(16); r.font.color.rgb = RED
P("[Your name]  ·  EE675/BME675 Data Analysis and Control Techniques for Neurotechnology Design (NeuroAI)  ·  "
  "University of Southern California", align=WD_ALIGN_PARAGRAPH.CENTER, size=10, after=8)

P("Brain–computer interfaces (BCIs) must be recalibrated frequently, often from little data and with unreliable "
  "recordings. We asked under which data regimes a linear state-space model (SSM) is sufficient for decoding attempted "
  "handwriting from motor cortex, and when nonlinear models help. Using 837 single-character trials from participant T5 "
  "(Willett et al., 2021; 31 characters, 192 electrodes), we compared a linear SSM fit by expectation–maximization (EM), "
  "DFINE (nonlinear embedding with linear dynamics), a GRU, and two logistic-regression baselines under three forms of "
  "data scarcity: fewer labeled trials, fewer electrodes, and missing time bins. The linear SSM was the best or tied-best "
  "model with any number of training trials and beat the GRU on every split (41% vs 10% accuracy with two trials per "
  "character; chance 3.2%). DFINE was best only when 16 electrodes were observed, and a control with a linear encoder showed that this advantage did not come from its nonlinearity. Under test-time masking the SSM kept "
  "89% of its accuracy with 75% of bins missing, whereas DFINE kept 36% despite also using Kalman inference; DFINE's "
  "learned transition matrix was unstable (largest eigenvalue magnitude 1.21 vs 0.99), and across DFINE architectures less stable dynamics predicted worse robustness (r = −0.88). Training curves showed the GRU overfitting from the first steps with two trials per character, whereas the SSM's held-out likelihood improved at every EM iteration. Our hypothesis was supported for "
  "label scarcity but contradicted for electrode count, and missing-data robustness required stable learned dynamics "
  "rather than Kalman inference alone.", bold_lead="Abstract. ", size=10, after=6)

# =====================================================================================
doc.add_heading("1. Introduction", level=1)
# =====================================================================================
P("Willett et al. (2021) showed that a recurrent neural network (RNN) can decode attempted handwriting from intracortical "
  "recordings in motor cortex at about 90 characters per minute. Clinical BCIs, however, operate under constraints that "
  "favour simple decoders. Neural signals drift, so decoders are recalibrated, and patients can provide only limited "
  "calibration data (Sussillo et al., 2016). Electrodes degrade, and samples can drop out during use. Nonlinear networks "
  "are flexible but data-hungry; linear state-space models are compact, interpretable and, through the Kalman filter "
  "(Kalman, 1960), handle missing observations explicitly.")
P("Linear dynamical models have a long history in BCI decoding (Wu et al., 2006; Gilja et al., 2012) and are fit "
  "without supervision by EM with Kalman smoothing (Shumway & Stoffer, 1982; Ghahramani & Hinton, 1996). Deep latent "
  "dynamical models such as LFADS (Pandarinath et al., 2018) capture nonlinear dynamics but need substantial data. "
  "DFINE (Abbaspourazad, Erturk et al., 2023) sits between the two: it learns a nonlinear embedding of neural activity "
  "but keeps linear latent dynamics, so Kalman inference (including with missing data) remains available. Comparing a "
  "linear SSM, DFINE and a fully nonlinear RNN therefore lets us separate a nonlinear representation from nonlinear "
  "dynamics.")
P("Question. ", bold_lead=None).runs[0].bold = True
doc.paragraphs[-1].add_run("Under what data regimes is a linear SSM sufficient for decoding handwriting from neural "
                           "activity, and when does nonlinear model complexity become beneficial? We define data "
                           "scarcity in three ways: fewer labeled training trials, fewer observed electrodes, and missing "
                           "time bins.")
P("Hypothesis. ", bold_lead=None).runs[0].bold = True
doc.paragraphs[-1].add_run("Simpler linear models will be competitive, or better, when data are scarce, because their "
                           "structural constraints limit overfitting; nonlinear models will benefit more from richer "
                           "observations (more electrodes) and larger training sets, so their advantage should grow with "
                           "data. The goal is not state-of-the-art accuracy but understanding which regime favours which "
                           "model, and why.")

# =====================================================================================
doc.add_heading("2. Methods", level=1)
# =====================================================================================
doc.add_heading("2.1 Data, inputs and outputs", level=2)
P("We used the public single-character data of Willett et al. (2021) for participant T5, a man with paralysis from "
  "spinal cord injury in the BrainGate2 trial, with two 96-electrode Utah arrays in the hand area of left precentral "
  "gyrus. On each trial T5 was cued with a character and, after a go cue, attempted to write it. We analysed one "
  "session (t5.2019.05.08) to avoid between-day drift: 31 characters (a–z, >, comma, apostrophe, ~, ?) × 27 trials = "
  "837 trials, perfectly balanced (chance accuracy 1/31 = 3.2%). Threshold crossings were provided in 10 ms bins. We "
  "verified that the go cue lies at bin 50 of each trial cube by matching the cubes against the continuous recording "
  "(zero error).")
B([("Input: ", "a matrix X ∈ ℝ^(60×192) per trial: threshold crossings from 0 to 1.2 s after the go cue, summed into "
               "20 ms bins, square-root transformed to stabilise variance, and z-scored per electrode using statistics of "
               "the training trials only (recomputed for every fit)."),
   ("Output: ", "the attempted character y ∈ {1,…,31}; models output a probability for each character. This is offline "
                "single-character classification, not the continuous sentence decoding of the original paper, whose "
                "speed is motivation rather than a comparable benchmark.")])

doc.add_heading("2.2 Models and why they suit the question", level=2)
P("The five models were chosen to vary the representation of neural activity and the temporal model independently "
  "(Table 1). The two latent models are fit without labels and share one supervised readout, so differences between "
  "them isolate the representation.")
TABLE(["Model", "Representation", "Temporal model", "Training signal", "Params*"],
      [["Static LR", "linear, time-averaged rates", "none", "labels", "6.0k"],
       ["Temporal LR", "linear, 5 time chunks", "coarse timing only", "labels", "29.8k"],
       ["Linear SSM", "linear (y = Cz)", "linear, Kalman", "neural data (EM) → labels", "18.4k"],
       ["DFINE", "nonlinear MLP manifold", "linear, Kalman", "neural data (prediction) → labels", "23.6k"],
       ["GRU", "learned nonlinear", "nonlinear recurrent", "labels (end-to-end)", "51.6k"]],
      [1.0, 1.6, 1.3, 1.75, 0.65],
      "Table 1. Models compared. *Fitted parameters of the full pipeline including the readout, at 192 electrodes.")

P("Static and temporal logistic regression (LR). ", bold_lead=None).runs[0].bold = True
doc.paragraphs[-1].add_run("Each electrode is averaged over the whole trial (192 features) or over five 240 ms chunks "
                           "(960 features), followed by L2-regularised multinomial LR. Static LR measures how much character "
                           "information is in overall firing rates; temporal LR is the key control for the SSM, because "
                           "it keeps timing but has no dynamical model.")
P("Linear SSM. ", bold_lead=None).runs[0].bold = True
doc.paragraphs[-1].add_run("A linear Gaussian latent dynamical system")
EQ("zₜ₊₁ = A zₜ + wₜ,   wₜ ~ 𝒩(0, Q);        yₜ = C zₜ + vₜ,   vₜ ~ 𝒩(0, R),  R diagonal")
P("with latent dimension d = 32 (capped at the number of electrodes). Parameters (A, C, Q, R and the initial-state "
  "mean and covariance) are initialised by PCA and learned by 20 iterations of EM, whose E-step is an information-form "
  "Kalman filter and Rauch–Tung–Striebel smoother (Rauch et al., 1965) that never inverts a 192 × 192 matrix. Smoothed "
  "latent trajectories are averaged into 10 time chunks and classified by the same LR readout. The SSM suits this "
  "problem because it (i) learns structure from neural data without labels, which should help when labels are scarce; "
  "(ii) compresses 192 noisy channels into a denoised low-dimensional state; and (iii) handles missing time bins "
  "exactly, by skipping the Kalman measurement update and propagating the state with A.")
P("DFINE. ", bold_lead=None).runs[0].bold = True
doc.paragraphs[-1].add_run("We used the official torchDFINE model code unchanged. An MLP encoder (192→32→32→32→16, tanh) "
                           "maps each bin to a manifold factor aₜ; a linear model xₜ₊₁ = A xₜ + wₜ, aₜ = C xₜ + rₜ "
                           "(dim 16) is tracked by a Kalman filter; a mirrored MLP decoder maps back to the 192 electrodes. "
                           "It is a deterministic, predictive autoencoder with a linear-Gaussian state-space model in its "
                           "latent space. DFINE is a good intermediate model because it adds a nonlinear embedding to the "
                           "SSM while keeping linear dynamics and native missing-data inference. Smoothed xₜ feeds the same "
                           "readout as the SSM.")
P("GRU. ", bold_lead=None).runs[0].bold = True
doc.paragraphs[-1].add_run("One GRU layer (Cho et al., 2014) with 64 units reads the 60 × 192 sequence; the mean of the "
                           "hidden states over time feeds a linear layer and softmax over 31 classes. It is the flexible, "
                           "fully nonlinear model, analogous to the RNN of Willett et al. Missing bins are mean-imputed (0 "
                           "after z-scoring).")

doc.add_heading("2.3 Training and test objectives", level=2)
B([("Linear SSM (unsupervised stage): ", "maximise the likelihood of the training neural data, log p(y₁:T | A, C, Q, R), "
                                         "by EM. We verified that the log-likelihood increased monotonically and that our "
                                         "smoother matched a textbook covariance-form implementation to 10⁻¹⁵."),
   ("DFINE (unsupervised stage): ", "minimise the sum of k-step-ahead prediction errors in electrode space, "
                                    "Σₖ‖yₜ₊ₖ − dec(C Aᵏ x̂ₜ|ₜ)‖² for k = 1…4 (20–80 ms), plus an L2 penalty on network "
                                    "weights (the torchDFINE defaults), by Adam with gradient clipping (600 steps, "
                                    "lr 0.02)."),
   ("Readout for LR, SSM and DFINE (supervised): ", "minimise multinomial cross-entropy plus an L2 penalty on the "
                                                   "weights; the penalty strength is chosen from {10⁻⁴,…,1} by stratified "
                                                   "inner cross-validation on the training trials."),
   ("GRU (supervised): ", "minimise cross-entropy with AdamW (weight decay 10⁻²), dropout 0.3 and Gaussian input-noise "
                          "augmentation (σ = 2) for 3000 steps."),
   ("Test objectives: ", "held-out classification accuracy (primary), held-out log-likelihood of the true label "
                         "(cross-entropy), retained accuracy under masking (accuracy divided by the model's unmasked "
                         "accuracy), fitted parameter count, and training time.")])
P("Hyper-parameters that were not fixed in advance (SSM latent dimension, GRU regularisation and step budget, DFINE "
  "step budget and learning rate) were chosen once on a validation split of the training pool (15 trials per character "
  "to fit, 5 to validate); the test trials were never used for any choice (Appendix A).")

doc.add_heading("2.4 Experimental design", level=2)
P("For each of three repetitions we drew a stratified split: 7 test trials per character (217 trials) and an ordered "
  "pool of 20 training trials per character. Every model received identical splits, electrode subsets and masks, so "
  "comparisons are paired.")
B([("Experiment 1, labeled-data scarcity: ", "2, 5, 10 or 20 training trials per character (nested subsets of the pool), "
                                             "all electrodes, complete trials."),
   ("Experiment 2, spatial scarcity: ", "16, 64, 128 or 192 randomly chosen electrodes (nested subsets), 20 trials per "
                                        "character; models retrained on each subset."),
   ("Experiment 3, temporal scarcity: ", "models trained on complete trials (20 per character, 192 electrodes); at test, "
                                         "25–90% of each trial's time bins are removed at random (whole 192-electrode "
                                         "observation vectors, nested masks, original timing preserved). The Kalman "
                                         "models skip updates; static and temporal LR average the observed bins; the GRU "
                                         "receives mean-imputed inputs.")])
P("We report means over the three splits with the minimum–maximum range. Because the splits overlap, we describe "
  "per-split paired wins rather than significance tests.")

# =====================================================================================
doc.add_heading("3. Results", level=1)
# =====================================================================================
FIGURE(["fig1_neural_heatmap.png"], [5.6],
       "Figure 1. Neural activity during attempted writing of 'a'. Left: one trial (square-root counts). Right: average of "
       "13 held-out trials (z-scored, smoothed for display only). Electrodes are ordered by peak time computed on the other "
       "14 trials, so the sequence is not an artefact of sorting.")
P("Single trials are dominated by noise; most 20 ms bins contain zero or one threshold crossing per electrode "
  "(Fig. 1, left). Averaging reveals a reproducible spatiotemporal sequence that begins about 200 ms after the go cue "
  "(Fig. 1, right). Decoding therefore hinges on recovering a temporal pattern from noisy single trials, a setting in "
  "which a denoising latent-state model could help.")

doc.add_heading("3.1 Labeled-data scarcity favours the linear SSM", level=2)
FIGURE(["fig2_training_trials.png", "fig3_channels.png"], [2.9, 2.9],
       "Figure 2. Left: accuracy vs. training trials per character (192 electrodes). Right: accuracy vs. observed "
       "electrodes (20 trials/char). Lines: mean of 3 splits; bands: min–max; dotted: chance.")
TABLE(["Trials/char", "Static LR", "Temporal LR", "Linear SSM", "DFINE", "GRU", "SSM − GRU (wins)"],
      [["2", "14", "30", "41", "22", "10", "+31 (3/3)"],
       ["5", "33", "62", "65", "44", "33", "+31 (3/3)"],
       ["10", "50", "74", "76", "66", "59", "+17 (3/3)"],
       ["20", "65", "84", "84", "73", "65", "+19 (3/3)"]],
      [0.85, 0.75, 0.9, 0.85, 0.65, 0.6, 1.2],
      "Table 2. Experiment 1 accuracy (%), mean over 3 splits. Last column: paired SSM − GRU difference in "
      "percentage points and the number of splits in which the SSM won.",
      bold_cells={(0, 3), (1, 3), (2, 3), (3, 2), (3, 3)})
P("The linear SSM was the best or tied-best model with any number of training trials (Table 2, Fig. 2 left) and beat the "
  "GRU on every split in every condition. The gap was largest when labels were scarcest: with two trials per character "
  "(62 labeled trials in total) the SSM reached 41% while the GRU reached 10%, barely above chance. The GRU gained the "
  "most per doubling of data and the gap narrowed from 31 to 19 points, but there was no crossover within the 20 "
  "training trials per character available. DFINE was intermediate (22% → 73%).")
P("Two mechanisms explain the SSM's advantage. First, the SSM learns its 18k parameters from neural activity without "
  "labels (62 trials × 60 bins × 192 electrodes even in the smallest condition) and needs labels only for a small "
  "readout on a compact latent space; the GRU must learn all 52k parameters from 62 labels and memorises them (100% "
  "training accuracy during tuning). Second, the assumption of low-dimensional linear dynamics acts as a strong "
  "regulariser, which is valuable precisely when data cannot constrain a flexible model.")
P("The temporal-LR control qualifies this. From five trials per character upward, temporal LR, which keeps coarse "
  "timing but has no dynamics, matched the SSM within 2 points (84% vs 84% at 20 trials). Its advantage over static LR "
  "(+19 points at 20 trials) shows that timing carries much of the information, and the SSM's explicit dynamical model "
  "added accuracy mainly in the scarcest regime (+11 points at two trials, on all three splits), where denoising single "
  "trials matters most. The held-out log-likelihood, however, separated the two at every training size: with 20 trials "
  "per character the SSM's cross-entropy was 0.69 nats per trial versus 1.15 for temporal LR (Table 4). The SSM was right "
  "as often but assigned better-calibrated probabilities. At two trials per character the GRU's cross-entropy was 8.8 "
  "nats (vs 2.4 for the SSM): it was confidently wrong, the signature of overfitting.")

doc.add_heading("3.2 Few electrodes favour DFINE, but not because of its nonlinearity", level=2)
TABLE(["Electrodes", "Static LR", "Temporal LR", "Linear SSM", "DFINE", "GRU", "SSM − DFINE (SSM wins)"],
      [["16", "14", "36", "41", "46", "17", "−5 (0/3)"],
       ["64", "43", "70", "66", "65", "40", "+1 (2/3)"],
       ["128", "58", "80", "81", "71", "59", "+11 (3/3)"],
       ["192", "65", "84", "84", "73", "65", "+11 (3/3)"]],
      [0.85, 0.75, 0.9, 0.85, 0.65, 0.6, 1.3],
      "Table 3. Experiment 2 accuracy (%), 20 trials per character, mean over 3 splits.",
      bold_cells={(0, 4), (1, 2), (2, 3), (3, 2), (3, 3)})
P("Contrary to our hypothesis, the nonlinear models did not benefit disproportionately from more electrodes (Table 3, "
  "Fig. 2 right). DFINE was the best model with only 16 electrodes (46% vs 41% for the SSM, ahead on all three splits, "
  "also the lowest cross-entropy, 1.98 vs 2.56 nats), roughly tied at 64, and clearly behind the linear models at 128 "
  "and 192 (71–73% vs 81–84%). The GRU stayed far behind at every electrode count.")
P("We first suspected that DFINE's nonlinear encoder extracts more from a sparse, non-Gaussian view of the latent "
  "state. A follow-up sweep of DFINE's encoder/decoder (Appendix D, Fig. D2) rejected this. A DFINE with no hidden "
  "layers, i.e. a linear embedding, reached 44% (36–50%) at 16 electrodes, matching the default nonlinear encoder (46%) "
  "and still beating the SSM on all three splits (+1 to +5 points). DFINE's few-electrode advantage must therefore come "
  "from its other differences from the SSM: it is trained to predict future activity rather than to maximise the "
  "Gaussian likelihood of the raw counts, and it fits a separate 16-dimensional manifold layer with its own noise model, "
  "which may handle sparse, near-binary 16-channel data better than EM's Gaussian model of the raw channels (the SSM's "
  "latent dimension is also capped at 16 there). With many electrodes the latent state is redundantly observed (the SSM "
  "keeps 97% of its 192-electrode accuracy with 128 electrodes), and the linear models lead.")
P("The sweep also showed that DFINE's architecture matters at 192 electrodes, a choice we had fixed in advance at the "
  "torchDFINE default. Two hidden layers of 64 units reached 79% (77–81%) and the linear encoder 78%, versus 73% for the "
  "default; a large encoder (three layers of 128 units, 126k parameters) failed to train (27%, and 8% at 16 electrodes). "
  "Because this sweep looked at test accuracy, we report it as a sensitivity analysis rather than replacing the main "
  "results: a well-chosen DFINE narrows its gap to the SSM (84%) from 11 to about 5 points but does not close it, and "
  "a nonlinear encoder still gave no advantage over a linear one.")

doc.add_heading("3.3 Robustness to missing bins requires stable learned dynamics", level=2)
FIGURE(["fig4_masking.png"], [5.6],
       "Figure 3. Experiment 3: models trained on complete trials and tested with random time bins removed. Left: "
       "accuracy (bands: min–max over splits). Right: accuracy relative to each model's unmasked accuracy.")
P("The linear SSM degraded most gracefully (Fig. 3): it retained 96% of its accuracy with half the bins missing and "
  "89% with 75% missing (75% absolute accuracy), and beat the GRU at every masking level on every split (by 34–64 points on average)"
  ". Temporal LR was nearly as robust (94% and 82% retained), because averaging the observed bins within a chunk "
  "is itself a reasonable estimator when bins are missing at random. With 90% missing (6 of 60 bins observed) both fell "
  "to 47%, still far above chance. The GRU collapsed (44% retained at 50%, 17% at 75%), as expected for a network "
  "never exposed to gaps, whose recurrent state propagates the error from every imputed zero. This tests our GRU "
  "recipe, not recurrent models in general.")
P("The unexpected result was DFINE. Although it uses the same Kalman inference as the SSM, it retained only 71% of its "
  "accuracy at 50% missing and 36% at 75%, ending near chance at 90%. To find out why, we fit both models on each split "
  "and measured (i) how well the smoothed latent trajectory computed from masked input matched the trajectory from "
  "complete input (R², test trials), (ii) the eigenvalues of the learned transition matrix A, and (iii) the model's "
  "k-step-ahead prediction error (Fig. 4).")
FIGURE(["figS_latent_recovery.png"], [5.0],
       "Figure 4. Diagnostic (split 0; same pattern on all splits). Left: R² between latents inferred from masked and "
       "complete input; off-scale values are clipped. Right: k-step-ahead prediction error relative to 1-step.")
B([("DFINE learned unstable dynamics on every split. ", "The largest eigenvalue magnitude of A was 1.18–1.24 (mean "
                                                        "1.21; median eigenvalue 1.03), versus 0.994 for the SSM on every "
                                                        "split (median 0.65)."),
   ("Its latent estimates diverged across long gaps. ", "Latent R² fell from 0.91 (25% masked) and 0.73 (50%) to at "
                                                        "most 0.36 at 75% (negative on 2 of 3 splits) and diverged at 90%, "
                                                        "whereas the SSM kept 0.86, 0.74 and 0.56 at 50%, 75% and 90%."),
   ("Its long-horizon predictions degraded. ", "Prediction error 400 ms ahead was 15% (9–23%) higher than 20 ms ahead "
                                               "for DFINE, but only 3% higher for the SSM, whose error plateaued.")])
P("The explanation lies in the training objectives. DFINE is trained to predict only 1–4 steps (≤ 80 ms) ahead. Over "
  "four steps an eigenvalue of 1.2 inflates a state by about 2× and costs little; with every bin observed, the Kalman "
  "updates re-anchor the state every 20 ms, so the instability is invisible during training and on complete data. At 75–"
  "90% masking, gaps average 4–10 bins and the filter applies A repeatedly (1.2¹⁰ ≈ 6), so the latent state grows "
  "without bound and the readout receives out-of-distribution features. EM, in contrast, maximises the likelihood of "
  "the entire trajectory, so unstable dynamics are heavily penalised. The lesson is that Kalman inference makes a model "
  "robust to missing data only if its learned dynamics are stable over the horizons it must bridge.")
P("Two further observations support this explanation (Appendix D). The instability is learned: the largest eigenvalue "
  "of DFINE's A rose from 1.00 at initialisation to 1.21 after 600 training steps, on every split. And across the twelve "
  "working DFINE architecture fits at 192 electrodes, a larger eigenvalue predicted worse robustness (correlation −0.88 "
  "between the largest |eigenvalue| and the accuracy retained with 75% of bins missing). The most stable variant, the "
  "linear encoder (|λ|max ≈ 1.05), retained 68% at 75% missing versus 36% for the default, but no architecture reached "
  "|λ| < 1 or the SSM's 89%. The training objective, not the network size, is the likely cause.")

doc.add_heading("3.4 Accuracy, likelihood and complexity", level=2)
TABLE(["Model", "Accuracy", "Held-out log-loss (nats)", "Params", "Fit time (s)"],
      [["Linear SSM", "84% (82–85)", "0.69 (0.65–0.74)", "18.4k", "57"],
       ["Temporal LR", "84% (83–84)", "1.15 (0.88–1.31)", "29.8k", "41"],
       ["DFINE", "73% (67–76)", "0.99 (0.89–1.11)", "23.6k", "142"],
       ["GRU", "65% (59–68)", "1.13 (1.03–1.24)", "51.6k", "107"],
       ["Static LR", "65% (63–69)", "1.34 (1.31–1.40)", "6.0k", "14"]],
      [1.2, 1.15, 1.75, 0.8, 0.95],
      "Table 4. Full-data comparison (mean and min–max over 3 splits). Log-loss is the mean negative log-probability "
      "of the true character on test trials (lower is better; chance = ln 31 = 3.43).",
      bold_cells={(0, 1), (0, 2), (1, 1)})
P("Additional parameters did not buy accuracy (Table 4; Fig. D3). The SSM achieved the highest accuracy and by far the "
  "best held-out log-likelihood with 18k parameters and trained 2–2.5 times faster than DFINE or the GRU on a CPU; the "
  "GRU, with 52k parameters, tied the 6k-parameter static baseline. We considered AIC and BIC (Akaike, 1974; Schwarz, "
  "1978) but did not use them for this comparison. The SSM's and DFINE's own likelihoods describe neural activity "
  "whereas the classifiers' describe labels, so they are not comparable. Even computed on the labels, the training "
  "log-likelihood of 620 trials can differ by at most 620 ln 31 ≈ 2,130 nats, while the AIC penalties 2k differ by "
  "25,000–100,000, so AIC and BIC would rank the pipelines purely by parameter count. Moreover, all models are "
  "regularised, so k overstates their effective complexity. Held-out log-likelihood, the quantity AIC approximates, is "
  "the appropriate criterion here, and it ranks the SSM first.")

doc.add_heading("3.5 Do the neural models overfit? Training curves", level=2)
P("To check whether the GRU's and DFINE's weaker results reflect overfitting, we tracked training and held-out "
  "performance during training with two and twenty trials per character (Appendix D, Fig. D1; all settings were fixed "
  "beforehand and nothing was selected from these curves).")
B([("GRU, 2 trials/char: overfits immediately. ", "Training accuracy reached 100% within about 600 steps while held-out "
                                                   "cross-entropy rose monotonically from its value at initialisation "
                                                   "(3.4 → 8.9 nats); held-out accuracy never exceeded 12%. No training "
                                                   "budget would have helped: 62 labels cannot constrain 52k parameters."),
   ("GRU, 20 trials/char: data-limited, not over-trained. ", "Held-out loss was still decreasing at the 3000-step "
                                                             "budget (minimum at step 2900), with a train/test accuracy gap "
                                                             "of 85% vs 66%."),
   ("DFINE, 2 trials/char: overfits its own objective early. ", "Held-out prediction loss was lowest after 100 steps "
                                                                "and downstream accuracy peaked at 34% there, versus 21% "
                                                                "at the 600 steps used. Early stopping on held-out "
                                                                "unlabeled neural data, which needs no labels, could "
                                                                "recover much of this gap. With 20 trials/char DFINE did "
                                                                "not overfit (accuracy flat at about 75% from step 100)."),
   ("Linear SSM: no overfitting. ", "Held-out log-likelihood improved at every EM iteration with both 2 and 20 trials "
                                    "per character; the train–test gap was 3.3 nats per time bin with two trials and "
                                    "0.6 with twenty.")])
P("The SSM's label efficiency is therefore not an artefact of training budgets, though DFINE's low-data result would "
  "improve with early stopping.")

# =====================================================================================
doc.add_heading("4. Conclusion", level=1)
# =====================================================================================
P("Across three definitions of data scarcity, the evidence supports three conclusions.")
B([("Linear dynamics were sufficient in every regime tested, and decisively better when labels were scarce. ",
    "Unsupervised learning of linear latent dynamics followed by a small supervised readout was the most label-efficient "
    "approach (41% vs 10% for the GRU with two trials per character). Beyond the scarcest regime most of its accuracy "
    "advantage came from exploiting timing, which a timing-aware linear baseline also captured, but its probabilities "
    "remained the best calibrated."),
   ("Nonlinearity did not pay off in any regime we tested. ",
    "DFINE was the best model with 16 electrodes, but a linear-encoder DFINE did as well, so that advantage comes from "
    "its predictive, two-layer latent structure rather than from nonlinearity; with 128 or more electrodes the linear "
    "SSM led every DFINE variant, and the GRU trailed everywhere."),
   ("Robustness to missing data requires stable learned dynamics, not only Kalman inference. ",
    "The SSM, with stable dynamics from likelihood-based fitting, degraded gracefully; DFINE, whose short-horizon "
    "objective left its dynamics unstable, failed despite identical inference machinery.")], style="List Number")
P("Hypothesis assessment. ", bold_lead=None).runs[0].bold = True
doc.paragraphs[-1].add_run("The first half of the hypothesis was supported: linear models were competitive or better "
                           "when labeled data were scarce. The second half was only partly supported. The GRU did gain "
                           "the most from additional training data, consistent with nonlinear models needing more data, "
                           "but no crossover occurred within the 20 trials per character this dataset allows, and richer "
                           "observations favoured linear, not nonlinear, models. We think the hypothesis failed for "
                           "electrodes because added electrodes make the latent state more redundantly observed, which "
                           "reduces rather than increases the need for a flexible observation model, while also enlarging "
                           "the nonlinear models' input layers. The architecture control sharpened this: even where a "
                           "nonlinear model won, its nonlinearity was not the reason. For practitioners: when calibration "
                           "data are scarce or recordings are unreliable, a linear SSM is a strong default; with very few "
                           "usable channels, a DFINE-style predictive latent model, even with a linear encoder, is worth "
                           "trying.")
P("Limitations. ", bold_lead=None).runs[0].bold = True
doc.paragraphs[-1].add_run("This is offline single-character classification with non-causal smoothing, not real-time "
                           "decoding. The models differ in objective, supervision and size as well as in nonlinearity, so "
                           "the results do not show that motor cortical dynamics are linear. The GRU and DFINE were tuned "
                           "only lightly (the GRU's validation accuracy ranged from 17% to 74% across reasonable settings, "
                           "the SSM's from 74% to 87%); DFINE's architecture was fixed at the default before the main runs, "
                           "and a post-hoc sweep found better encoders (up to 79% at 192 electrodes) that narrow but do "
                           "not close its gap to the SSM; neither neural model was trained with masking or early stopping. We used one participant and one session, so within-session scarcity "
                           "stands in for, but does not test, cross-day recalibration. Three overlapping splits support "
                           "descriptive ranges, not significance tests.")
P("Next steps. ", bold_lead=None).runs[0].bold = True
doc.paragraphs[-1].add_run("(1) Test whether stability explains DFINE's failure by constraining the spectral radius of A, "
                           "lengthening the prediction horizon, or training with random masks; the same masking "
                           "augmentation is the fair test for the GRU. (2) Add early stopping on held-out unlabeled neural "
                           "data to DFINE (its low-data accuracy peaked at 34% vs 21% at the budget used), and isolate "
                           "which non-nonlinear component, the predictive objective or the separate manifold layer, gives "
                           "it the few-electrode advantage. "
                           "(3) Extend the training-size curve with additional sessions or the sentence data to locate a "
                           "possible SSM–GRU crossover, and test cross-session transfer to address real recalibration. "
                           "(4) Evaluate causal (filtered) inference for real-time use, and point-process observation "
                           "models better suited to sparse counts.")

# =====================================================================================
doc.add_heading("References", level=1)
refs = [
    "Abbaspourazad H*, Erturk E*, Pesaran B, Shanechi MM. Dynamical flexible inference of nonlinear latent factors and "
    "structures in neural population activity. Nature Biomedical Engineering (2023).",
    "Akaike H. A new look at the statistical model identification. IEEE Trans. Automatic Control 19, 716–723 (1974).",
    "Cho K et al. Learning phrase representations using RNN encoder–decoder for statistical machine translation. EMNLP (2014).",
    "Ghahramani Z, Hinton GE. Parameter estimation for linear dynamical systems. Tech. Rep. CRG-TR-96-2, Univ. of Toronto (1996).",
    "Gilja V et al. A high-performance neural prosthesis enabled by control algorithm design. Nature Neuroscience 15, "
    "1752–1757 (2012).",
    "Kalman RE. A new approach to linear filtering and prediction problems. J. Basic Engineering 82, 35–45 (1960).",
    "Pandarinath C et al. Inferring single-trial neural population dynamics using sequential auto-encoders. Nature "
    "Methods 15, 805–815 (2018).",
    "Rauch HE, Tung F, Striebel CT. Maximum likelihood estimates of linear dynamic systems. AIAA Journal 3, 1445–1450 (1965).",
    "Schwarz G. Estimating the dimension of a model. Annals of Statistics 6, 461–464 (1978).",
    "Shumway RH, Stoffer DS. An approach to time series smoothing and forecasting using the EM algorithm. J. Time Series "
    "Analysis 3, 253–264 (1982).",
    "Sussillo D, Stavisky SD, Kao JC, Ryu SI, Shenoy KV. Making brain–machine interfaces robust to future neural "
    "variability. Nature Communications 7, 13749 (2016).",
    "Willett FR, Avansino DT, Hochberg LR, Henderson JM, Shenoy KV. High-performance brain-to-text communication via "
    "handwriting. Nature 593, 249–254 (2021). Data: doi:10.5061/dryad.wh70rxwmv.",
    "Wu W, Gao Y, Bienenstock E, Donoghue JP, Black MJ. Bayesian population decoding of motor cortical activity using a "
    "Kalman filter. Neural Computation 18, 80–118 (2006).",
]
for rtext in refs:
    p = doc.add_paragraph(rtext); p.paragraph_format.space_after = Pt(2)
    p.paragraph_format.left_indent = Inches(0.25); p.paragraph_format.first_line_indent = Inches(-0.25)
    for r in p.runs: r.font.size = Pt(9.5)

# =====================================================================================
# Appendices
# =====================================================================================
pb = doc.add_paragraph(); pb.add_run().add_break(WD_BREAK.PAGE)
doc.add_heading("Appendix A. Hyper-parameter selection", level=1)
P("All choices used split 0's training pool only (15 trials per character to fit, 5 to validate, 155 validation trials). "
  "Rule for every model: take the setting with the best validation accuracy. Selected settings in bold.")
TABLE(["Model", "Setting", "Train acc.", "Val. acc."],
      [["GRU", "1500 steps, wd 1e-4, no noise, last hidden state", "1.000", "0.265"],
       ["GRU", "1500 steps, wd 1e-4, no noise, mean of hidden states", "1.000", "0.174"],
       ["GRU", "1500 steps, wd 1e-2, noise σ=1, last hidden state", "1.000", "0.335"],
       ["GRU", "1500 steps, wd 1e-2, noise σ=1, mean of hidden states", "1.000", "0.716"],
       ["GRU", "1500 steps, wd 1e-2, noise σ=2, mean of hidden states", "0.815", "0.548"],
       ["GRU", "3000 steps, wd 1e-2, noise σ=1, mean of hidden states", "1.000", "0.703"],
       ["GRU", "3000 steps, wd 1e-2, noise σ=2, mean of hidden states", "0.931", "0.742"],
       ["DFINE", "300 steps, lr 0.01 / 0.02", "1.000", "0.684 / 0.716"],
       ["DFINE", "600 steps, lr 0.01", "1.000", "0.710"],
       ["DFINE", "600 steps, lr 0.02", "0.951", "0.735"],
       ["DFINE", "1200 steps, lr 0.01 / 0.02", "1.000", "0.684 / 0.677"],
       ["Linear SSM", "d = 8 / 16", "1.000", "0.742 / 0.852"],
       ["Linear SSM", "d = 32", "1.000", "0.865"]],
      [1.0, 3.5, 0.8, 1.0],
      "Table A1. Validation results (selection of the full grid; complete list in TUNING.md).",
      bold_cells={(6, 1), (6, 3), (9, 1), (9, 3), (12, 1), (12, 3)})
P("The GRU's validation accuracy varied from 17% to 74% across reasonable settings, while the SSM's varied from 74% to 87% "
  "over a fourfold change in latent dimension. Input-noise augmentation and averaging the hidden states over time were "
  "essential for the GRU; without them it would have been an uninformative baseline.")

doc.add_heading("Appendix B. Implementation and verification", level=1)
B(["Kalman filter/smoother: information form with diagonal R, batched over trials; with no missing data the covariances "
   "are shared across trials. Verified against a naive covariance-form Kalman filter and RTS smoother with random masks "
   "(maximum absolute difference 8 × 10⁻¹⁶). EM log-likelihood increased monotonically.",
   "Missing data: masked bins are set to zero in the input for every model so that no masked value can leak; the Kalman "
   "models additionally skip the measurement update at those steps.",
   "Masks: for each test trial exactly round(f × 60) bins are missing; masks are nested across f and identical across "
   "models. Electrode subsets are nested prefixes of a random permutation per split.",
   "DFINE: official model code (torchDFINE, unchanged) with a minimal training loop reproducing the repository defaults "
   "(Adam, gradient clipping at 1, k-step MSE with k = 1–4, L2 scale 2 × 10⁻³, step learning-rate decay).",
   "Readout: features standardised, multinomial LR with L2 penalty C ∈ {10⁻⁴, 10⁻³, 10⁻², 10⁻¹, 1} by stratified "
   "inner CV (folds = min(5, trials per class)).",
   "Compute: 4 CPU cores, no GPU; the full sweep (5 models × 7 training configurations × 3 splits, plus masking) took "
   "about 50 minutes running two processes in parallel.",
   "Code, results and figures: github.com/Sriram72813/ee675_final_project (python run_all.py; plot_results.py; "
   "latent_recovery.py)."])

doc.add_heading("Appendix C. Held-out log-loss in Experiments 1 and 2", level=1)
TABLE(["Condition", "Static LR", "Temporal LR", "Linear SSM", "DFINE", "GRU"],
      [["2 trials/char", "3.20", "3.11", "2.35", "3.11", "8.77"],
       ["5 trials/char", "2.33", "1.61", "1.37", "2.06", "3.66"],
       ["10 trials/char", "1.80", "1.12", "1.00", "1.26", "1.43"],
       ["20 trials/char", "1.34", "1.15", "0.69", "0.99", "1.13"],
       ["16 electrodes", "3.15", "2.65", "2.56", "1.98", "2.79"],
       ["64 electrodes", "1.94", "1.77", "1.26", "1.38", "1.97"],
       ["128 electrodes", "1.47", "0.90", "0.75", "1.16", "1.39"]],
      [1.3, 0.9, 1.0, 1.0, 0.8, 0.8],
      "Table C1. Mean held-out cross-entropy (nats per trial; lower is better; chance = 3.43). Experiment 2 rows use 20 "
      "trials per character.",
      bold_cells={(0, 3), (1, 3), (2, 3), (3, 3), (4, 4), (5, 3), (6, 3)})

doc.add_heading("Appendix D. Training curves and DFINE architecture sweep", level=1)
FIGURE(["figS2_learning_curves.png"], [6.5],
       "Figure D1. Training (dashed) vs. held-out (solid) curves, mean and min–max over 3 splits, 192 electrodes. "
       "Top: 2 trials/char; bottom: 20 trials/char. Columns: GRU cross-entropy and accuracy; DFINE k-step prediction "
       "loss and readout accuracy; SSM negative log-likelihood per time bin. Dotted line: training budget used in the "
       "main experiments.")
FIGURE(["figS3_dfine_arch.png"], [6.5],
       "Figure D2. DFINE encoder/decoder sweep (20 trials/char, 3 splits; tick labels give parameters at 192 electrodes). "
       "Left: accuracy at 192 (solid) and 16 (dashed) electrodes; blue lines: linear SSM. Middle: accuracy retained with "
       "50% and 75% of bins missing (192 electrodes). Right: largest |eigenvalue| of A; values above 1 are unstable.")
FIGURE(["fig5_complexity.png"], [3.2],
       "Figure D3. Accuracy (20 trials/char, 192 electrodes) vs. fitted parameters (log scale); bars: min–max over "
       "splits; mean fit time in the legend.")
TABLE(["Encoder hidden layers", "Params (192 el.)", "Acc. 192 el.", "Acc. 16 el.", "Retained, 75% missing", "|λ|max (192 el.)"],
      [["none (linear)", "12k", "78% (77–78)", "44% (36–50)", "68%", "1.05"],
       ["[16]", "13k", "75% (73–77)", "40% (27–49)", "58%", "1.12"],
       ["[32,32,32] (default)", "24k", "73% (67–76)", "46% (35–52)", "36%", "1.26"],
       ["[64,64]", "41k", "79% (77–81)", "42% (30–50)", "65%", "1.12"],
       ["[128,128,128]", "126k", "27% (14–34)", "8% (4–17)", "20%", "1.31"],
       ["Linear SSM (reference)", "18k", "84% (82–85)", "41% (31–48)", "89%", "0.99"]],
      [1.6, 1.0, 1.0, 1.0, 1.15, 0.95],
      "Table D1. DFINE architecture sweep, mean (min–max) over 3 splits. This sweep used test accuracy, so it is a "
      "sensitivity analysis; the main results keep the architecture fixed in advance.",
      bold_cells={(3, 2), (0, 3), (2, 3), (5, 2), (5, 4), (5, 5)})

OUT.parent.mkdir(exist_ok=True)
doc.save(OUT)
print("wrote", OUT)
