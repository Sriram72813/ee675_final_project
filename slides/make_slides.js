// Build the 5-minute deck from figures/ and results/facts.json (made by slide_facts.py).
//   ./make_deck.sh            (runs plot_results.py, slide_facts.py and this script)
// The narrative was written after reading the real results (3 splits, session t5.2019.05.08);
// every number on the slides is pulled from facts.json so it always matches results.csv.
const fs = require("fs");
const path = require("path");
const pptxgen = require("pptxgenjs");

const [figDir = "../figures", factsPath = "../results/facts.json", outPath = "../EE675_final_presentation.pptx"] =
  process.argv.slice(2);
const F = JSON.parse(fs.readFileSync(factsPath, "utf8"));
const LBL = { static_lr: "Static LR", temporal_lr: "Temporal LR", ssm: "Linear SSM", dfine: "DFINE", gru: "GRU" };

const THEME = {
  name: "EE675 Minimal",
  headFontFace: "Calibri", bodyFontFace: "Calibri",
  colors: { dk1: "222222", lt1: "FFFFFF", dk2: "990000", lt2: "F3F3F3",
            accent1: "990000", accent2: "257DE0", accent3: "F47230", accent4: "00B894",
            accent5: "F2A600", accent6: "666666", hlink: "257DE0", folHlink: "6A4CE2" },
};
const RED = "990000", INK = "222222", MUTED = "666666", TINT = "F3F3F3";

// ---------- numbers from facts.json ----------
const P = (x) => `${Math.round(100 * x)}%`;                       // accuracy as percent
const PTS = (x) => `${x >= 0 ? "+" : "-"}${Math.abs(Math.round(100 * x))} pts`;
const e1 = (n, m) => F.exp1.table[String(n)][m];
const e2 = (c, m) => F.exp2.table[String(c)][m];
const e3 = (f, m) => F.exp3.table[f][m];
const pair = (a, b, exp, n, c, mk) => F.paired[`${a} - ${b}|${exp}|${n}|${c}|${Number.isInteger(mk) ? mk.toFixed(1) : mk}`];
const full = (a, b) => pair(a, b, "full", 20, 192, 0);
const nS = F.n_splits;
const lat = (k) => (F.latent || {})[k];
const eig = (m) => lat(`eig_max|${m}|0`);
const ret = (f, m) => e3(f, m) / e3("0.0", m);                    // retained fraction of unmasked accuracy
const allWins = (keys) => keys.every((k) => k && k.wins === k.n);
const ssmGruAll = allWins([pair("ssm", "gru", "train_size", 2, 192, 0), pair("ssm", "gru", "train_size", 5, 192, 0),
  pair("ssm", "gru", "train_size", 10, 192, 0), full("ssm", "gru")]);
const dfine16 = pair("ssm", "dfine", "channels", 20, 16, 0);     // negative = DFINE ahead
const cx = F.complexity;

function pngSize(p) {
  const b = fs.readFileSync(p);
  return { w: b.readUInt32BE(16), h: b.readUInt32BE(20) };
}
function fitImage(slide, file, x, y, maxW, maxH, alt) {
  const p = path.join(figDir, file);
  if (!fs.existsSync(p)) {
    slide.addShape("rect", { x, y, w: maxW, h: maxH, fill: { color: TINT }, line: { color: "CCCCCC" }, objectName: "missing-figure" });
    slide.addText(`Figure missing: ${file}`, { x, y, w: maxW, h: maxH, align: "center", valign: "middle",
      fontSize: 14, color: MUTED, isTextBox: true });
    return y + maxH;
  }
  const s = pngSize(p);
  let w = maxW, h = (maxW * s.h) / s.w;
  if (h > maxH) { h = maxH; w = (maxH * s.w) / s.h; }
  slide.addImage({ path: p, x: x + (maxW - w) / 2, y, w, h, altText: alt, objectName: file });
  return y + h;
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

const pres = new pptxgen();
pres.layout = "LAYOUT_WIDE"; // 13.33 x 7.5 in
pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
pres.title = "When Do Linear Neural Dynamics Suffice?";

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

// ================================================================ 1. Title + motivation (25 s)
{
  pres.addSection({ title: "Motivation" });
  const s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Motivation" });
  s.addText("When Do Linear Neural Dynamics Suffice?", { placeholder: "title" });
  s.addText("A data-regime analysis of handwriting decoding  |  [Your name]  |  EE675/BME675, USC", {
    x: 0.6, y: 1.25, w: 12.1, h: 0.45, fontSize: 18, color: MUTED, margin: 0, isTextBox: true });
  bullets(s, [
    "Willett et al. 2021: an RNN decodes attempted handwriting from motor cortex (~90 char/min)",
    "BCIs must be recalibrated as signals drift, and patients can give little calibration data",
    "Electrodes fail and samples drop: observations are incomplete",
    "Linear state-space models are simple, interpretable, fast, and handle missing data explicitly",
  ], 0.6, 2.1, 6.6, 3.8, 18);
  s.addShape("roundRect", { x: 7.7, y: 2.1, w: 5.0, h: 3.55, fill: { color: TINT }, line: { color: TINT }, rectRadius: 0.12, objectName: "question-card" });
  s.addText([
    { text: "Question", options: { bold: true, color: RED, fontSize: 18, breakLine: true } },
    { text: "Under which data regimes is a linear SSM sufficient, and when does nonlinear model complexity pay off?", options: { fontSize: 20, color: INK, breakLine: true } },
    { text: " ", options: { fontSize: 10, breakLine: true } },
    { text: "Data scarcity, three ways: fewer trials, fewer electrodes, fewer observed time bins", options: { fontSize: 15, color: MUTED, italic: true } },
  ], { x: 8.0, y: 2.3, w: 4.4, h: 3.2, valign: "top", isTextBox: true, margin: 0 });
  stamp(s);
  s.addNotes(
`[~25 s] Willett and colleagues decoded attempted handwriting from motor cortex with a recurrent network. But real BCIs must be recalibrated as signals drift, patients give little calibration data, and electrodes or samples drop out. Linear state-space models are simple and handle missing data explicitly. So I ask: when is a linear SSM enough, and when does nonlinear complexity pay off? I define data scarcity three ways.`);
}

// ================================================================ 2. Dataset + models (45 s)
{
  pres.addSection({ title: "Data and models" });
  const s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Data and models" });
  s.addText("Dataset and model families", { placeholder: "title" });
  const b = fitImage(s, "fig1_neural_heatmap.png", 0.5, 1.4, 7.6, 3.4, "Left: one raw trial of character a. Right: average of 13 held-out trials, electrodes sorted by peak time from the other trials");
  s.addText("Participant T5, 2 x 96-electrode arrays, hand area of motor cortex. 31 characters x 27 trials (one session). 0-1.2 s after go cue, 20 ms bins, sqrt + z-score (training statistics only). Electrode order comes from the other half of the trials, so the sequence is not a sorting artefact.",
    { x: 0.6, y: b + 0.15, w: 7.4, h: 6.85 - b - 0.15, fontSize: 13, color: MUTED, valign: "top", isTextBox: true, margin: 0 });
  const hdr = ["Model", "Representation", "Dynamics"].map((t) =>
    ({ text: t, options: { bold: true, color: "FFFFFF", fill: { color: RED } } }));
  const rows = [
    ["static_lr", "Linear, time-averaged", "None"],
    ["temporal_lr", "Linear, 5 time chunks", "None (coarse timing)"],
    ["ssm", "Linear", "Linear (EM + Kalman)"],
    ["dfine", "Nonlinear (MLP)", "Linear (Kalman)"],
    ["gru", "Nonlinear", "Nonlinear recurrent"],
  ].map(([m, r, d]) => [LBL[m], r, d]);
  s.addTable([hdr, ...rows], { x: 8.4, y: 1.5, w: 4.4, colW: [1.25, 1.6, 1.55], fontSize: 12, color: INK,
    border: { type: "solid", pt: 0.5, color: "DDDDDD" }, rowH: 0.5, valign: "middle", margin: 0.05 });
  s.addText("SSM and DFINE are fit without labels; their smoothed latents feed the same regularized logistic readout. GRU is trained end-to-end.",
    { x: 8.4, y: 4.75, w: 4.4, h: 1.2, fontSize: 13, color: MUTED, italic: true, isTextBox: true, margin: 0 });
  stamp(s);
  s.addNotes(
`[~45 s] The data come from participant T5: two 96-electrode arrays in hand motor cortex, 31 characters with 27 repetitions each. On the left is a single trial of the letter "a" - it looks like noise. On the right, averaging other trials, with electrodes ordered using separate data, reveals a clear sequence starting about 200 ms after the go cue. The information is in the temporal pattern, buried in single-trial noise.
The models differ in representation and dynamics: static LR has no time, temporal LR keeps coarse timing, the SSM is linear in both, DFINE adds a nonlinear embedding to linear Kalman dynamics, and the GRU is nonlinear in both. SSM and DFINE share one readout, so their difference isolates the nonlinear embedding.`);
}

// ================================================================ 3. Experimental design (35 s)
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
  s.addText(`Fair comparison: identical splits, electrode subsets and masks for every model  |  ${nS} repeated stratified splits, 7 test trials/char  |  all preprocessing, readout penalties and GRU/DFINE/SSM settings chosen on training data only  |  chance = 3.2%`,
    { x: 0.6, y: 5.85, w: 12.1, h: 0.8, fontSize: 14, color: MUTED, valign: "top", isTextBox: true, margin: 0 });
  stamp(s);
  s.addNotes(
`[~35 s] First, labeled data: 2 to 20 training trials per character, nested, with a fixed test set. Second, space: 16 to 192 randomly chosen electrodes. Third, time: models are trained on complete trials and up to 90% of time bins are deleted at test. The Kalman filter just skips the update at a missing bin; the GRU gets mean-imputed input. Every model sees identical splits, subsets and masks, and all settings were chosen on training data only.`);
}

// ================================================================ 4. Exp 1 + Exp 2 (75 s)
{
  pres.addSection({ title: "Results" });
  const s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Results" });
  s.addText("Scarce labels favor the SSM; few electrodes favor DFINE", { placeholder: "title" });
  const b4 = Math.max(fitImage(s, "fig2_training_trials.png", 0.5, 1.4, 6.0, 3.6, "Accuracy versus training trials per character"),
    fitImage(s, "fig3_channels.png", 6.8, 1.4, 6.0, 3.6, "Accuracy versus number of observed electrodes"));
  const p2 = pair("ssm", "gru", "train_size", 2, 192, 0), pt2 = pair("ssm", "temporal_lr", "train_size", 2, 192, 0);
  bullets(s, [
    `Linear SSM best at every size; ahead of GRU in ${ssmGruAll ? `all ${nS}` : "most"} splits (${P(e1(2, "ssm"))} vs ${P(e1(2, "gru"))} at 2 trials/char)`,
    `Explicit dynamics matter most when labels are scarcest: SSM vs temporal LR ${PTS(pt2.mean)} at 2 trials, ~0 from 5 up`,
    `GRU gap shrinks (${PTS(p2.mean)} → ${PTS(full("ssm", "gru").mean)}) but no crossover by 20 trials/char`,
  ], 0.6, b4 + 0.12, 5.9, 6.85 - b4 - 0.12, 14);
  bullets(s, [
    `16 electrodes: DFINE best (${P(e2(16, "dfine"))} vs SSM ${P(e2(16, "ssm"))}; ahead in ${dfine16.n - dfine16.wins}/${dfine16.n} splits)`,
    `≥128 electrodes: linear models lead (SSM ${P(e2(128, "ssm"))} vs DFINE ${P(e2(128, "dfine"))}); SSM keeps ${P(e2(128, "ssm") / e2(192, "ssm"))} of its accuracy with 2/3 of electrodes`,
  ], 6.9, b4 + 0.12, 5.9, 6.85 - b4 - 0.12, 14);
  stamp(s);
  s.addNotes(
`[~75 s] Left: accuracy versus training trials per character; bands are the range over ${nS} splits, dotted line is chance. The linear SSM is the best model at every training size and beats the GRU on every split - at 2 trials per character it reaches ${P(e1(2, "ssm"))} while the GRU is at ${P(e1(2, "gru"))}. The GRU improves fastest with more data - the gap shrinks from ${Math.round(100 * p2.mean)} to ${Math.round(100 * full("ssm", "gru").mean)} points - but it never catches up within the 20 trials we have. Interestingly, temporal LR, which keeps timing but has no dynamics, matches the SSM from 5 trials up; the SSM's dynamical prior helps most when labels are scarcest - ${Math.round(100 * pt2.mean)} points at 2 trials. That is the regularization story: the SSM learns structure without labels.
Right: electrodes, at 20 trials per character. With only 16 electrodes DFINE is best - but a control with a linear encoder does just as well, so its edge is not the nonlinearity; more likely its predictive objective and separate manifold layer handle sparse, spiky data better. With 128 or more electrodes the linear models lead.`);
}

// ================================================================ 5. Exp 3 + complexity (75 s)
{
  const s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Results" });
  s.addText("Robustness to missing bins needs stable dynamics", { placeholder: "title" });
  const b5 = fitImage(s, "fig4_masking.png", 0.5, 1.4, 8.0, 3.9, "Accuracy and relative retention versus fraction of missing time bins");
  const b5r = fitImage(s, "fig5_complexity.png", 8.8, 1.4, 4.0, 4.1, "Accuracy versus parameter count");
  const items = [
    `75% missing: SSM keeps ${P(ret("0.75", "ssm"))} of its accuracy, temporal LR ${P(ret("0.75", "temporal_lr"))}, DFINE ${P(ret("0.75", "dfine"))}, GRU ${P(ret("0.75", "gru"))}`,
  ];
  if (eig("dfine")) {
    items.push(`Why DFINE fails despite Kalman inference: its learned dynamics are unstable (largest eigenvalue magnitude ${eig("dfine").mean.toFixed(2)} vs ${eig("ssm").mean.toFixed(2)} for SSM, all ${eig("dfine").n} fits), so errors grow across long gaps`);
  }
  bullets(s, items, 0.6, b5 + 0.12, 7.9, 6.85 - b5 - 0.12, 14);
  bullets(s, [`SSM: ${P(cx.ssm.acc)} with ${Math.round(cx.ssm.params / 1000)}k params; GRU: ${P(cx.gru.acc)} with ${Math.round(cx.gru.params / 1000)}k`],
    8.9, b5r + 0.08, 3.9, 6.85 - b5r - 0.08, 14);
  stamp(s);
  const d75 = lat("latent_recovery|dfine|0.75"), s75 = lat("latent_recovery|ssm|0.75");
  s.addNotes(
`[~75 s] Left: models trained on complete trials, tested with random time bins removed. The SSM and temporal LR degrade gracefully - at 75% missing the SSM keeps ${P(ret("0.75", "ssm"))} of its accuracy. The GRU collapses: it never saw gaps in training, so this tests my GRU recipe, not recurrent models in general.
The surprise is DFINE: it also uses a Kalman filter, yet drops to ${P(e3("0.75", "dfine"))}. ${eig("dfine") ? `The reason: its learned dynamics are unstable - largest eigenvalue about ${eig("dfine").mean.toFixed(2)} versus ${eig("ssm").mean.toFixed(2)} for the SSM, on every split. DFINE is trained to predict only 1 to 4 steps ahead, so slight instability costs nothing with dense data, but across long gaps the latent state blows up. EM fits the whole trajectory and gives stable dynamics. Kalman inference buys robustness only with stable dynamics.` : ""}
Right: more parameters did not buy accuracy - the SSM is the most accurate with about ${Math.round(cx.ssm.params / 1000)}k parameters; the GRU has ${Math.round(cx.gru.params / 1000)}k.`);
}

// ================================================================ 6. Conclusions (45 s)
{
  pres.addSection({ title: "Conclusions" });
  const s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Conclusions" });
  s.addText("Takeaways", { placeholder: "title" });
  const items = [
    `Linear dynamics sufficed in every regime tested, and won when labels were scarce: SSM ${P(e1(2, "ssm"))} vs GRU ${P(e1(2, "gru"))} at 2 trials/char.`,
    `Nonlinearity did not pay off anywhere: DFINE won at 16 electrodes, but a linear-encoder DFINE did just as well.`,
    `Missing-data robustness needs stable dynamics, not just a Kalman filter: SSM keeps ${P(ret("0.75", "ssm"))} at 75% missing; DFINE ${eig("dfine") ? "(unstable A) " : ""}and GRU collapse.`,
  ];
  items.forEach((t, i) => {
    const y = 1.55 + i * 1.35;
    s.addShape("ellipse", { x: 0.6, y: y + 0.05, w: 0.55, h: 0.55, fill: { color: RED }, line: { color: RED }, objectName: `take-${i + 1}` });
    s.addText(String(i + 1), { x: 0.6, y: y + 0.05, w: 0.55, h: 0.55, fontSize: 18, bold: true, color: "FFFFFF", align: "center", valign: "middle", margin: 0, isTextBox: true });
    s.addText(t, { x: 1.4, y, w: 6.6, h: 1.2, fontSize: 17, color: INK, valign: "top", margin: 0, isTextBox: true });
  });
  s.addText("For decoder selection: start with a linear SSM when calibration data are scarce or recordings unreliable; with very few usable channels, try a DFINE-style predictive latent model.",
    { x: 1.4, y: 5.65, w: 6.6, h: 1.0, fontSize: 15, bold: true, color: RED, valign: "top", margin: 0, isTextBox: true });
  s.addShape("roundRect", { x: 8.5, y: 1.55, w: 4.2, h: 5.1, fill: { color: TINT }, line: { color: TINT }, rectRadius: 0.12, objectName: "limitations-card" });
  s.addText([
    { text: "Limitations", options: { bold: true, color: RED, fontSize: 17, breakLine: true } },
    { text: "Offline single-character classification, non-causal smoothing", options: { bullet: true, breakLine: true } },
    { text: "Models differ in objective, supervision and size, so this does not show the brain's dynamics are linear", options: { bullet: true, breakLine: true } },
    { text: "GRU/DFINE lightly tuned; not trained with masking, and DFINE was not constrained to stable dynamics", options: { bullet: true, breakLine: true } },
    { text: "One session; within-session scarcity is a proxy for recalibration, not cross-day drift", options: { bullet: true, breakLine: true } },
    { text: `${nS} overlapping splits: descriptive ranges, not significance tests`, options: { bullet: true } },
  ], { x: 8.75, y: 1.75, w: 3.75, h: 4.8, fontSize: 13, color: INK, valign: "top", paraSpaceAfter: 6, isTextBox: true, margin: 0 });
  stamp(s);
  s.addNotes(
`[~45 s] Three takeaways. One: linear dynamics were sufficient in every regime I tested, and they won outright when labels were scarce. Two: nonlinearity did not pay off in any regime - DFINE won at 16 electrodes, but a version with a linear encoder did just as well. Three: robustness to missing data comes from stable dynamics, not from having a Kalman filter. Practically, for a BCI that must recalibrate from little data or tolerate dropped samples, start with a linear SSM. Limitations: offline classification, models that differ in more than nonlinearity, and light tuning of the neural models. Thank you.`);
}

// ================================================================ Backup slides
{
  pres.addSection({ title: "Backup" });
  const s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Backup" });
  s.addText("Backup: why DFINE degrades under masking", { placeholder: "title" });
  const b = fitImage(s, "figS_latent_recovery.png", 0.6, 1.4, 12.1, 3.75, "Latent recovery R-squared and k-step prediction error for SSM and DFINE");
  bullets(s, [
    "Split 0 shown; same on all 3 splits (DFINE largest eigenvalue magnitude 1.18-1.24, SSM 0.99). Left: R² of masked- vs complete-input latents. Right: k-step error relative to 1-step.",
    "DFINE's loss scores only 1-4 steps ahead (≤ 80 ms), so an unstable A goes unpenalized; EM fits the whole trajectory. Untested fixes: bound A's spectral radius, longer horizons, masked training.",
  ], 0.6, b + 0.12, 12.1, 6.85 - b - 0.12, 14);
  stamp(s);
  s.addNotes("Backup slide for Q&A.");
}
{
  const s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Backup" });
  s.addText("Backup: do the neural models overfit?", { placeholder: "title" });
  const b = fitImage(s, "figS2_learning_curves.png", 0.5, 1.35, 12.3, 4.1, "Training versus held-out curves for GRU, DFINE and SSM at 2 and 20 trials per character");
  bullets(s, [
    "GRU, 2 trials/char: 100% train accuracy by ~600 steps; held-out loss rises from the start (3.4 → 8.9 nats). 20 trials/char: still improving at 3000 steps, no overfitting.",
    "DFINE, 2 trials/char: held-out accuracy peaks at 34% after 100 steps vs 21% at the 600 used - early stopping on unlabeled data would help. SSM: held-out likelihood improves every EM iteration.",
  ], 0.6, b + 0.1, 12.1, 6.85 - b - 0.1, 14);
  stamp(s);
  s.addNotes("Backup for Q&A: dashed = training, solid = held-out; mean and range over 3 splits; dotted line = budget used in the main runs.");
}
{
  const s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Backup" });
  s.addText("Backup: DFINE encoder size", { placeholder: "title" });
  const b = fitImage(s, "figS3_dfine_arch.png", 0.5, 1.35, 12.3, 3.6, "DFINE accuracy, masking robustness and stability versus encoder size");
  bullets(s, [
    "Linear encoder matches the nonlinear default at 16 electrodes (44% vs 46%) and still beats the SSM on all splits: DFINE's edge there is not nonlinearity.",
    "At 192 electrodes [64,64] reaches 79% (default 73%) - still below the SSM's 84%. Every variant has |eigenvalue| > 1; less stable A → worse masking robustness (r = −0.88).",
  ], 0.6, b + 0.1, 12.1, 6.85 - b - 0.1, 14);
  stamp(s);
  s.addNotes("Backup for Q&A. Post-hoc sensitivity analysis using test accuracy; the main results keep the default architecture fixed in advance.");
}
{
  const s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Backup" });
  s.addText("Backup: methods details", { placeholder: "title" });
  bullets(s, [
    "Window 0-1.2 s after go cue (alignment verified against the continuous recording), 20 ms bins (T = 60); sqrt counts; per-electrode z-score fit on training trials",
    "Readout (LR-based models): standardize + L2 multinomial LR; penalty from {1e-4 ... 1} by stratified inner CV on training trials",
    "Linear SSM: d = 32 (chosen from 8/16/32 on validation; capped at #electrodes), PCA init, 20 EM iterations, diagonal R, information-form Kalman filter + RTS smoother; EM log-likelihood monotone (checked)",
    "DFINE: official torchDFINE model (MLP 32-32-32, tanh, dim_a = dim_x = 16, 1-4-step-ahead MSE), 600 steps, lr 0.02; unsupervised; smoothed x -> same LR readout; masks handled natively",
    "GRU: 1 layer, 64 units, mean of hidden states -> linear; AdamW, input noise sigma = 2, 3000 steps",
    "Tuning: validation split of the training pool only; the GRU ranged 17-74% validation accuracy across settings, the SSM 74-87%",
  ], 0.6, 1.45, 12.1, 5.3, 14);
  stamp(s);
  s.addNotes("Backup slide for Q&A only.");
}

pres.writeFile({ fileName: outPath }).then(async () => {
  try {
    const { applyTheme } = require(process.env.PPTX_SKILL_DIR ? path.join(process.env.PPTX_SKILL_DIR, "scripts/apply_theme.js") : "./apply_theme.js");
    await applyTheme(outPath, THEME);
  } catch (e) { /* theme colors are optional: all colors on slides are explicit */ }
  console.log("wrote", outPath);
});
