// Build the 5-minute deck from figures/ and results/facts.json.
//   cd slides && npm install pptxgenjs@3.12.0   (once)
//   node make_slides.js ../figures ../results/facts.json ../EE675_final_presentation.pptx
// All result sentences come from facts.json (computed by slide_facts.py from results.csv).
const fs = require("fs");
const path = require("path");
const pptxgen = require("pptxgenjs");

const [figDir = "../figures", factsPath = "../results/facts.json", outPath = "../EE675_final_presentation.pptx"] =
  process.argv.slice(2);
const F = JSON.parse(fs.readFileSync(factsPath, "utf8"));
const LBL = { static_lr: "Static LR", temporal_lr: "Temporal LR", ssm: "Linear SSM (EM)", dfine: "DFINE", gru: "GRU" };

const THEME = {
  name: "EE675 Minimal",
  headFontFace: "Calibri", bodyFontFace: "Calibri",
  colors: { dk1: "222222", lt1: "FFFFFF", dk2: "990000", lt2: "F3F3F3",
            accent1: "990000", accent2: "257DE0", accent3: "F47230", accent4: "00B894",
            accent5: "F2A600", accent6: "666666", hlink: "257DE0", folHlink: "6A4CE2" },
};
const RED = "990000", INK = "222222", MUTED = "666666", TINT = "F3F3F3";

function pngSize(p) {
  const b = fs.readFileSync(p);
  return { w: b.readUInt32BE(16), h: b.readUInt32BE(20) };
}
function fitImage(slide, file, x, y, maxW, maxH, alt) {
  const p = path.join(figDir, file);
  if (!fs.existsSync(p)) {
    slide.addShape("rect", { x, y, w: maxW, h: maxH, fill: { color: TINT }, line: { color: "CCCCCC" }, objectName: "missing-figure" });
    slide.addText(`Figure missing: ${file}\nRun plot_results.py`, { x, y, w: maxW, h: maxH, align: "center", valign: "middle",
      fontSize: 14, color: MUTED, isTextBox: true });
    return;
  }
  const s = pngSize(p);
  let w = maxW, h = (maxW * s.h) / s.w;
  if (h > maxH) { h = maxH; w = (maxH * s.w) / s.h; }
  slide.addImage({ path: p, x: x + (maxW - w) / 2, y, w, h, altText: alt, objectName: file });
}
function stamp(slide) {
  if (!F.synthetic) return;
  slide.addText("SYNTHETIC DATA - PIPELINE TEST, NOT RESULTS", {
    x: 7.9, y: 0.12, w: 5.1, h: 0.36, fontSize: 12, bold: true, color: RED, align: "center",
    line: { color: RED, width: 1.25 }, isTextBox: true, objectName: "synthetic-stamp" });
}
function bullets(slide, items, x, y, w, h, size = 15) {
  slide.addText(items.map((t, i) => ({ text: t, options: { bullet: true, breakLine: i < items.length - 1 } })),
    { x, y, w, h, fontSize: size, color: INK, valign: "top", paraSpaceAfter: 6, isTextBox: true });
}
const pct = (x) => `${Math.round(100 * x)}%`;

const pres = new pptxgen();
pres.layout = "LAYOUT_WIDE"; // 13.33 x 7.5 in
pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
pres.title = "When Do Linear Neural Dynamics Suffice?";

pres.defineSlideMaster({
  title: "TITLE", background: { color: "FFFFFF" },
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: 0.8, y: 1.7, w: 11.7, h: 1.9, fontSize: 40, bold: true,
      color: RED, valign: "bottom", align: "left" }, text: "" } },
    { placeholder: { options: { name: "body", type: "body", x: 0.8, y: 3.75, w: 11.7, h: 0.8, fontSize: 20,
      color: INK, valign: "top", align: "left" }, text: "" } },
  ],
});
pres.defineSlideMaster({
  title: "CONTENT", background: { color: "FFFFFF" },
  margin: [0.5, 0.6, 0.5, 0.6],
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: 0.6, y: 0.45, w: 12.1, h: 0.8, fontSize: 32, bold: true,
      color: RED, valign: "middle", align: "left", margin: 0 }, text: "" } },
    { text: { text: "EE675/BME675 NeuroAI - final project", options: { x: 0.6, y: 7.0, w: 6, h: 0.3, fontSize: 10, color: MUTED, margin: 0 } } },
  ],
  slideNumber: { x: 12.3, y: 7.0, w: 0.5, h: 0.3, fontSize: 10, color: MUTED },
});

// ---------------------------------------------------------------- 1. Title + motivation
{
  pres.addSection({ title: "Motivation" });
  const s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Motivation" });
  s.addText("When Do Linear Neural Dynamics Suffice?", { placeholder: "title" });
  s.addText("A data-regime analysis of handwriting decoding  |  [Your name]  |  EE675/BME675, USC", {
    x: 0.6, y: 1.25, w: 12.1, h: 0.45, fontSize: 18, color: MUTED, margin: 0, isTextBox: true });
  bullets(s, [
    "Willett et al. 2021: an RNN decodes attempted handwriting from motor cortex (~90 char/min)",
    "But BCIs must be recalibrated as signals drift - patients give little calibration data",
    "Electrodes fail and samples drop - observations are incomplete",
    "Linear state-space models are simple, interpretable, fast, and handle missing data explicitly",
  ], 0.6, 2.1, 6.6, 3.8, 18);
  s.addShape("roundRect", { x: 7.7, y: 2.1, w: 5.0, h: 3.6, fill: { color: TINT }, line: { color: TINT }, rectRadius: 0.12, objectName: "question-card" });
  s.addText([
    { text: "Question", options: { bold: true, color: RED, fontSize: 18, breakLine: true } },
    { text: "Under which data regimes is a linear SSM sufficient, and when does nonlinear model complexity pay off?", options: { fontSize: 20, color: INK, breakLine: true } },
    { text: " ", options: { fontSize: 10, breakLine: true } },
    { text: "Data scarcity, three ways: fewer trials, fewer electrodes, fewer observed time bins", options: { fontSize: 15, color: MUTED, italic: true } },
  ], { x: 8.0, y: 2.3, w: 4.4, h: 3.2, valign: "top", isTextBox: true, margin: 0 });
  stamp(s);
  s.addNotes(
`[~25 s] Willett and colleagues showed that a recurrent neural network can turn attempted handwriting in motor cortex into text at about 90 characters per minute. In practice, BCI decoders must be recalibrated as neural signals drift, patients can provide only limited calibration data, and electrodes or samples go missing. Linear state-space models are simple, interpretable and handle missing observations explicitly through the Kalman filter. So my question is: under which data regimes is a linear SSM enough, and when does nonlinear complexity actually pay off? I define data scarcity three ways: fewer trials, fewer electrodes, and fewer observed time bins.`);
}

// ---------------------------------------------------------------- 2. Dataset + models
{
  pres.addSection({ title: "Data and models" });
  const s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Data and models" });
  s.addText("Dataset and four model families", { placeholder: "title" });
  fitImage(s, "fig1_neural_heatmap.png", 0.6, 1.45, 5.9, 4.0, "Heatmap of one attempted-handwriting trial: electrodes by time");
  s.addText("Participant T5, 2 x 96-electrode Utah arrays in hand knob of motor cortex. 31 characters x 27 trials, single session. 0-1.2 s after go cue, 20 ms bins, sqrt + z-score (train stats only).",
    { x: 0.6, y: 5.6, w: 5.9, h: 1.1, fontSize: 13, color: MUTED, valign: "top", isTextBox: true, margin: 0 });
  const C = F.complexity || {};
  const hdr = ["Model", "Neural representation", "Temporal dynamics", "Params"].map((t) =>
    ({ text: t, options: { bold: true, color: "FFFFFF", fill: { color: RED } } }));
  const rows = [
    ["static_lr", "Linear (time-averaged rates)", "None"],
    ["temporal_lr", "Linear (5 time chunks)", "None (coarse timing)"],
    ["ssm", "Linear (C z_t)", "Linear, z_t+1 = A z_t, EM + Kalman"],
    ["dfine", "Nonlinear (MLP manifold)", "Linear + Kalman (Erturk et al.)"],
    ["gru", "Nonlinear (learned)", "Nonlinear recurrent"],
  ].map(([m, r, d]) => [LBL[m], r, d, C[m] ? C[m].params.toLocaleString("en-US") : "-"]);
  s.addTable([hdr, ...rows], { x: 6.9, y: 1.5, w: 5.8, colW: [1.45, 1.95, 1.75, 0.65], fontSize: 12, color: INK,
    border: { type: "solid", pt: 0.5, color: "DDDDDD" }, rowH: 0.55, valign: "middle", margin: 0.05 });
  s.addText("SSM and DFINE are fit unsupervised; their smoothed latents go to the same regularized logistic-regression readout. GRU is trained end-to-end.",
    { x: 6.9, y: 5.0, w: 5.8, h: 1.0, fontSize: 13, color: MUTED, italic: true, isTextBox: true, margin: 0 });
  stamp(s);
  s.addNotes(
`[~45 s] The data are from participant T5 in the BrainGate trial: two 96-electrode arrays in hand motor cortex. Here is a single trial of the letter "a": each row is an electrode, sorted by when it peaks, so you can already see a sequence of activity unfolding over about a second. I use the single-character task: 31 characters, 27 repetitions each, from one session, binned at 20 ms with a square-root transform and z-scoring fit on training trials only.
I compare models that differ in two axes: how they represent neural activity and how they model time. Static logistic regression uses no time at all. Temporal LR keeps coarse timing but no dynamics. The linear SSM is linear in both, fit with EM and Kalman smoothing. DFINE, from the Shanechi lab, keeps linear Kalman dynamics but learns a nonlinear manifold embedding. The GRU is nonlinear in both. SSM and DFINE share exactly the same logistic readout, so differences between them isolate the nonlinear embedding.`);
}

// ---------------------------------------------------------------- 3. Experimental design
{
  pres.addSection({ title: "Design" });
  const s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Design" });
  s.addText("Three definitions of data scarcity", { placeholder: "title" });
  const cards = [
    ["1", "2 → 20", "training trials / character", "Labeled-data scarcity", "All 192 electrodes, complete trials. Nested subsets, fixed test set."],
    ["2", "16 → 192", "observed electrodes", "Spatial scarcity", "20 trials/char. Random nested electrode subsets; models retrained."],
    ["3", "0 → 90%", "time bins missing at test", "Temporal scarcity", "Trained on complete trials; random bins masked at test. Kalman skips updates; GRU gets mean-imputation."],
  ];
  cards.forEach(([n, big, unit, head, desc], i) => {
    const x = 0.6 + i * 4.1;
    s.addShape("roundRect", { x, y: 1.55, w: 3.8, h: 4.0, fill: { color: TINT }, line: { color: TINT }, rectRadius: 0.12, objectName: `card-${n}` });
    s.addShape("ellipse", { x: x + 0.3, y: 1.8, w: 0.5, h: 0.5, fill: { color: RED }, line: { color: RED }, objectName: `badge-${n}` });
    s.addText(n, { x: x + 0.3, y: 1.8, w: 0.5, h: 0.5, fontSize: 16, bold: true, color: "FFFFFF", align: "center", valign: "middle", margin: 0, isTextBox: true });
    s.addText(head, { x: x + 0.95, y: 1.8, w: 2.7, h: 0.5, fontSize: 17, bold: true, color: INK, valign: "middle", margin: 0, isTextBox: true });
    s.addText(big, { x: x + 0.3, y: 2.5, w: 3.3, h: 0.95, fontSize: 44, bold: true, color: RED, margin: 0, isTextBox: true });
    s.addText(unit, { x: x + 0.3, y: 3.45, w: 3.3, h: 0.4, fontSize: 15, color: MUTED, margin: 0, isTextBox: true });
    s.addText(desc, { x: x + 0.3, y: 3.95, w: 3.3, h: 1.5, fontSize: 14, color: INK, valign: "top", margin: 0, isTextBox: true });
  });
  s.addText(`Fair comparison: identical splits, electrode subsets and masks for every model  |  ${F.n_splits} repeated stratified splits, 7 test trials/char  |  all preprocessing and readout penalties fit on training data only  |  chance = 3.2%`,
    { x: 0.6, y: 5.85, w: 12.1, h: 0.8, fontSize: 14, color: MUTED, valign: "top", isTextBox: true, margin: 0 });
  stamp(s);
  s.addNotes(
`[~35 s] I define data scarcity three ways. First, labeled data: I train with 2, 5, 10 or 20 trials per character, using nested subsets and a fixed test set. Second, spatial: I keep 20 trials per character but only observe 16 to 192 randomly chosen electrodes. Third, temporal: models are trained on complete trials, then at test time I delete up to 90% of the time bins. The Kalman filter simply skips the measurement update at a missing bin; the GRU receives mean-imputed inputs. Every model sees identical splits, subsets and masks, and every fitted quantity uses training data only.`);
}

// ---------------------------------------------------------------- 4. Training + spatial
{
  pres.addSection({ title: "Results" });
  const s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Results" });
  s.addText("Training-data and electrode scarcity", { placeholder: "title" });
  fitImage(s, "fig2_training_trials.png", 0.5, 1.4, 6.0, 4.0, "Accuracy versus training trials per character");
  fitImage(s, "fig3_channels.png", 6.8, 1.4, 6.0, 4.0, "Accuracy versus number of observed electrodes");
  bullets(s, F.exp1.bullets.slice(0, 3), 0.6, 5.5, 5.9, 1.4, 13);
  bullets(s, F.exp2.bullets, 6.9, 5.5, 5.9, 1.4, 13);
  stamp(s);
  const t1 = F.exp1.table, ks = Object.keys(t1);
  s.addNotes(
`[~75 s] Left: accuracy versus training trials per character; shaded bands are the range across ${F.n_splits} splits, dotted line is chance.
${F.exp1.bullets.join(". ")}.
Interpretation to say: [If a structured model wins at low data] The linear SSM constrains the model to a ${16}-dimensional linear dynamical system learned without labels; that structure acts as a regularizer, so it needs fewer labeled trials. [If the GRU catches up at 20] the extra flexibility only pays off once there is enough data to estimate its ~50k parameters. [If temporal LR is close to SSM] most of the benefit is from keeping temporal information, not from dynamics per se.
Right: accuracy versus number of electrodes at 20 trials per character. ${F.exp2.bullets.join(". ")}.
Interpretation: electrodes carry redundant information - a low-dimensional latent state can be recovered from a subset - which is why accuracy saturates well before 192 channels.`);
}

// ---------------------------------------------------------------- 5. Temporal + complexity
{
  const s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Results" });
  s.addText("Missing time bins and model complexity", { placeholder: "title" });
  fitImage(s, "fig4_masking.png", 0.5, 1.4, 7.6, 3.9, "Accuracy and relative retention versus fraction of missing time bins");
  fitImage(s, "fig5_complexity.png", 8.3, 1.4, 4.5, 3.9, "Accuracy versus parameter count");
  bullets(s, F.exp3.bullets, 0.6, 5.45, 7.4, 1.4, 13);
  bullets(s, [F.complexity_bullet], 8.4, 5.45, 4.4, 1.4, 13);
  stamp(s);
  s.addNotes(
`[~75 s] Left: models trained on complete trials, tested with random time bins removed. ${F.exp3.bullets.join(". ")}.
Interpretation: the SSM and DFINE treat a missing bin as "no measurement" - the Kalman filter propagates the latent state with the learned dynamics A and the smoother pulls in later observations - so the latent trajectory degrades gracefully. The GRU was never trained with gaps and sees zeros, which is a distribution shift; this tests my GRU implementation, not the limit of recurrent models - training with masking augmentation would likely help it.
Right: accuracy against number of fitted parameters on a log axis, with fit time. ${F.complexity_bullet}. The question is whether each extra order of magnitude in parameters buys accuracy.`);
}

// ---------------------------------------------------------------- 6. Conclusions
{
  pres.addSection({ title: "Conclusions" });
  const s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Conclusions" });
  s.addText("Takeaways", { placeholder: "title" });
  const linearish = ["ssm", "temporal_lr", "static_lr"];
  const e1 = F.exp1, lowWinner = LBL[e1.best_low], highWinner = LBL[e1.best_high];
  const t1 = linearish.includes(e1.best_low)
    ? `Few labels favor structure: with 2 trials/char the best model was ${lowWinner}; ${highWinner} led at 20 trials/char.`
    : `Nonlinearity did not need more data here: ${lowWinner} was best even at 2 trials/char.`;
  const e3 = F.exp3.table["0.9"] || {};
  const best90 = Object.keys(e3).sort((a, b) => e3[b] - e3[a])[0];
  const t3 = ["ssm", "dfine"].includes(best90)
    ? `Explicit state estimation buys robustness: at 90% missing bins, ${LBL[best90]} kept ${pct(e3[best90])} accuracy (GRU ${pct(e3.gru || 0)}).`
    : `Kalman inference alone did not guarantee robustness: ${LBL[best90]} was best at 90% missing bins.`;
  const t2 = F.exp2.bullets[2];
  const items = [t1, t2, t3];
  items.forEach((t, i) => {
    const y = 1.55 + i * 1.35;
    s.addShape("ellipse", { x: 0.6, y: y + 0.05, w: 0.55, h: 0.55, fill: { color: RED }, line: { color: RED }, objectName: `take-${i + 1}` });
    s.addText(String(i + 1), { x: 0.6, y: y + 0.05, w: 0.55, h: 0.55, fontSize: 18, bold: true, color: "FFFFFF", align: "center", valign: "middle", margin: 0, isTextBox: true });
    s.addText(t, { x: 1.4, y, w: 6.6, h: 1.15, fontSize: 17, color: INK, valign: "top", margin: 0, isTextBox: true });
  });
  s.addText("For decoder selection: start with a linear SSM when calibration data are scarce or observations are unreliable; add nonlinear capacity only where the data regime shows it pays off.",
    { x: 1.4, y: 5.65, w: 6.6, h: 1.0, fontSize: 15, bold: true, color: RED, valign: "top", margin: 0, isTextBox: true });
  s.addShape("roundRect", { x: 8.5, y: 1.55, w: 4.2, h: 5.1, fill: { color: TINT }, line: { color: TINT }, rectRadius: 0.12, objectName: "limitations-card" });
  s.addText([
    { text: "Limitations", options: { bold: true, color: RED, fontSize: 17, breakLine: true } },
    { text: "Offline single-character classification, not continuous real-time decoding", options: { bullet: true, breakLine: true } },
    { text: "Smoothing uses the whole trial (non-causal)", options: { bullet: true, breakLine: true } },
    { text: "Models differ in objective, supervision and size - GRU > SSM would not prove the brain is nonlinear", options: { bullet: true, breakLine: true } },
    { text: "One session; within-session scarcity is a proxy for recalibration, not cross-day drift", options: { bullet: true, breakLine: true } },
    { text: `${F.n_splits} overlapping splits: descriptive ranges, not significance tests`, options: { bullet: true } },
  ], { x: 8.75, y: 1.75, w: 3.75, h: 4.8, fontSize: 13, color: INK, valign: "top", paraSpaceAfter: 6, isTextBox: true, margin: 0 });
  stamp(s);
  s.addNotes(
`[~45 s] Three takeaways. One: ${t1} Two: ${t2}. Three: ${t3}
Practically, for a BCI that needs fast recalibration or must tolerate dropped samples, a linear SSM is a strong default, and nonlinear capacity should be added where the data regime shows it helps. Limitations: this is offline single-character classification with non-causal smoothing; the models differ in more than nonlinearity, so a GRU win would not prove the neural dynamics are nonlinear; and within-session scarcity is a proxy for, not a test of, cross-day recalibration. Thank you.
[REVISE these sentences after reading your real figures - they are generated from results.csv by simple rules.]`);
}

// ---------------------------------------------------------------- Backup
{
  pres.addSection({ title: "Backup" });
  const s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Backup" });
  s.addText("Backup: methods details", { placeholder: "title" });
  bullets(s, [
    "Window 0-1.2 s after go cue, 20 ms bins (T = 60); sqrt counts; per-electrode z-score fit on training trials",
    "Readout (all LR-based models): standardize + L2 multinomial LR, penalty from {1e-4 ... 1} by stratified inner CV on training trials",
    "Linear SSM: d = 16, PCA init, 20 EM iterations, diagonal R, information-form Kalman filter + RTS smoother; EM log-likelihood monotone (checked). Latents averaged in 10 time chunks -> LR",
    "DFINE: official torchDFINE model (MLP 32-32-32, tanh, dim_a = dim_x = 16, 1-4-step-ahead MSE); unsupervised; smoothed x -> same LR readout; masks handled natively",
    "GRU: 1 layer, 64 units, last hidden state -> linear; AdamW, white-noise input augmentation; fixed step budget set once on a validation split of the training pool",
    "Masking: identical nested random masks per test trial; masked bins zeroed for all models; static/temporal LR average observed bins only",
  ], 0.6, 1.45, 12.1, 5.3, 14);
  stamp(s);
  s.addNotes("Backup slide for Q&A only.");
}

pres.writeFile({ fileName: outPath }).then(async () => {
  try {
    const { applyTheme } = require(process.env.PPTX_SKILL_DIR ? path.join(process.env.PPTX_SKILL_DIR, "scripts/apply_theme.js") : "./apply_theme.js");
    await applyTheme(outPath, THEME);
  } catch (e) { console.warn("theme not applied (optional):", e.message); }
  console.log("wrote", outPath);
});
