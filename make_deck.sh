#!/usr/bin/env bash
# Rebuild figures, facts and the deck from a results CSV.
#   ./make_deck.sh                                   # real results
#   ./make_deck.sh results/synthetic_results.csv data/synthetic_singleLetters.mat figures/synthetic_test DRAFT_synthetic.pptx
set -euo pipefail
cd "$(dirname "$0")"
RES=${1:-results/results.csv}; DATA=${2:-${HW_DATA:-data/singleLetters.npz}}; FIG=${3:-figures}; OUT=${4:-EE675_final_presentation.pptx}
FACTS="${RES%.csv}_facts.json"
PYTHONWARNINGS=ignore python3 plot_results.py --results "$RES" --data "$DATA" --figdir "$FIG" > "${RES%.csv}_summary.txt"
python3 slide_facts.py --results "$RES" --out "$FACTS" > /dev/null
export NODE_PATH="$(pwd)/slides/node_modules"
[ -d slides/node_modules ] || (cd slides && npm install --silent pptxgenjs@3.12.0)
(cd slides && node make_slides.js "../$FIG" "../$FACTS" "../$OUT")
echo "deck: $OUT   summary: ${RES%.csv}_summary.txt"
