# Reproducing the manuscript exhibits

Open index.html and select **Run analysis**. The page bundles the same script and coded inputs provided here. It fetches Pyodide 0.27.7 from jsDelivr and runs Python locally in the tab. It neither requests nor uploads any interviews. For offline reproduction with Python 3.10 or newer, run `python3 run.py` in this folder. Outputs are written beside the script.

## What is calculated

The 583 source records map to 576 distinct pathways after seven pair consolidations. The script checks this mapping, calculates Gwet’s AC1 from paired proposal decisions and applies six burden adjudications, five of which change a code. The main cohort has 105 pathways across 57 interviews. The sensitivity cohort adds nine programme-linked pathways. The two cohorts overlap.

Use results/core for the final analyses. The prior and context subfolders show the earlier and broader coding specifications. Results include eight directional comparisons, the 94-condition register, the overlap of reported relief and consequences, and checks giving each interview equal weight. The four arrangements are descriptive groupings. One split choice and four unclear choices fall outside them. An absent link does not imply absent resolve.

## Word output

The primary deliverable is results/Figures_and_Tables.docx. Each exhibit starts on a fresh page. The layout package stores editable Word geometry, labels, formatting and workbook structure with placeholders for quantities. It contains no screenshots or completed data charts. The two conceptual illustrations are authored diagrams, not statistical estimates. Word pagination can vary with software and fonts.

* Figure 1 compares provider-shaped and self-directed accounts with native Word shapes.
* Figure 2 recomputes purposes and expansion shares. The final two categories use within-role denominators.
* Figure 3 recomputes obligations and reported relief in provider-shaped and self-directed pathways. Parenthetical counts use the corresponding group.
* Figure 4 recomputes consequences by reporting position and the full-cohort prevalence of agency and emotion.
* Figure 5 restores the editable Hope framework and separates theory from organizational interpretation.

The six numbered CSVs at the top of the ZIP follow manuscript order. They cover review decisions, purpose and role, burden and relief, entry conditions, reported outcomes and cohort sensitivity. Internal analysis tables use their own numbering. The check file records hashes of the expected Word parts. The script verifies every part, including chart caches, embedded workbooks, shape text, table cells, captions and notes. It stops on mismatch. The package reproduces the analysis from reviewed codes. It cannot reconstruct interview interpretation or independently validate it.

For a fresh copy of the one-click page after an authorized change, run `python3 build_page.py`. Do not include interview text or personal data in any input.
