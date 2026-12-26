# Whose Hope? Reproducible analysis

Open **index.html** in the reviewer bundle and select **Run analysis**. A modern browser and an internet connection for the pinned Python runtime (Pyodide 0.27.7 via jsDelivr) are sufficient. The published web version loads the sibling files over HTTP. Opening the lightweight web version from a file path may block those requests. The reviewer bundle includes the inputs in the page itself.

For offline execution with Python 3.10 or newer, run `python3 run.py` (Windows accepts `py run.py`). No package installation, IDE, login or API key is required. The script rewrites its generated files in results/ and Hope-results.zip. The input CSVs are never edited. No data are submitted to an inference service.

## What is being reproduced

The unit is a goal-linked pathway. Public files use study IDs and categorical decisions. Transcripts, private notes, source names, direct quotations, identity keys and original reviewer sheets are excluded. The program starts from saved qualitative coding. It does not infer motives, adjudicate disagreements anew, or regenerate transcript embeddings.

* episodes.csv maps 148 reviewed human transcript versions to 130 interview units. The excluded nonhuman edition is absent. Episode profiles count pathways against the source code used in the register.
* lineage.csv maps 583 eligible records to 576 retained pathways. Seven links identify components combined during contextual review. reviewed.csv contains the resulting pre-supplementary codes. strict105 and inclusive114 are nested eligibility decisions, not two disjoint samples.
* reviews.csv stores independent binary judgments (1 approve, 0 reject) before adjudication. Each field has its own denominator. The supplementary 30 pathways are purposive. AC1 uses chance agreement 2p(1-p), with p the pooled approval frequency. Unanimous approval cannot establish detection of errors.
* adjudication.csv contains the six burden rulings. Five change the coded side. Relief status is unchanged. recipient_groups.csv is an exploratory interpretation of the 18 delivered pathways, not a separately validated classification.
* conditions.csv is a separate register of 94 conditions. These are conditions, not pathways.

## Outputs and interpretation

Open Figures_and_Tables.docx for ten exhibits in manuscript order, or Figures_and_Tables.html for the browser preview. Network_edition.docx restores the earlier circular Figure 3. The main figure compares the two largest groups (54 and 33). Table 3 includes all 105 pathways.

* Python recomputes agreement, purposes and roles, burden and relief, entry conditions, outcomes and sensitivity. It verifies 29 intermediate CSVs against checks.json, then checks all 290 displayed cells, including row labels and headings, against the manuscript fingerprints in paper.json. Paper_Table_1.csv through Paper_Table_6.csv retain the printed precision. Manuscript_*.csv contain intermediate values.
* Figure 1 is a fixed conceptual drawing. Python regenerates the purpose and reporting charts and the earlier network as SVGs and verifies their normalized drawing instructions. For exact print fidelity Word uses the original verified PNGs for these figures. Figure 3 in the revised edition is drawn from the group counts onto fixed typeset axes (axes.bin contains compressed RGB labels). The complete image must match the reference pixels. The printed labels and layouts are edition-specific. A changed dataset requires new editorial checks.
* layout.zip contains stripped Word styles and a layout with cell placeholders. paper.json contains labels, reference hashes, and the revised layout. Neither contains the manuscript narrative. The report and extended CSVs retain their own diagnostic numbering. Use the Paper_ files for submission.
* The network covers 101 resolved roles, with all 22 clear agency holders. Four uncertain choices remain in the tables. Recipient groups are exploratory.

## Codes

Purpose M = maintain or restore, X = new possibility, B = both. Roles distinguish provider-shaped, self-directed, affected actor reported by others, shared choice, divided roles and unresolved choice. Holder P = provider, S = self-directed, A = affected. Action F = first person, C = group member, R = relayed, P = expected participation, N = unestablished. Outcome O = expected benefit, A = access, R = specific consequence, M = shortfall, N = unclear. Emotion D = downstream, U = upstream, B = both, L = linked with uncertain direction, N = no established link. A question mark denotes an unclassified field outside the analysis. See inputs/codebook.csv for burden and relief definitions. NO_TRANSFER requires evidence of persistence.
