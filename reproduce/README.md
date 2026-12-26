# Whose Hope? Reproducible analysis

Open **index.html** in the reviewer bundle and select **Run analysis**. A modern browser and an internet connection for the pinned Python runtime (Pyodide 0.27.7 via jsDelivr) are sufficient. The published web version loads the sibling files over HTTP. Opening the lightweight web version from a file path may block those requests. The reviewer bundle includes the inputs in the page itself.

For offline execution with Python 3.10 or newer, run `python3 run.py` (Windows accepts `py run.py`). No package installation, IDE, login or API key is required. The script rewrites its generated files in results/ and Hope-results.zip. The input CSVs are never edited. No data are submitted to an inference service.

## What is being reproduced

The unit is a goal-linked pathway. Public files use study IDs and categorical decisions. Transcripts, private notes, source names, direct quotations, identity keys and original reviewer sheets are excluded. The program starts from saved qualitative coding. It does not infer motives, adjudicate disagreements anew, or regenerate transcript embeddings.

* episodes.csv maps 148 reviewed human transcript versions to 130 interview units. The excluded nonhuman edition is absent. Episode profiles count pathways against the source code used in the register.
* lineage.csv maps 583 eligible records to 576 retained pathways. Seven links identify components combined during contextual review. reviewed.csv contains the resulting pre-supplementary codes. strict105 and inclusive114 are nested eligibility decisions, not two disjoint samples. Historical 114 is a different cohort from the updated sensitivity set.
* reviews.csv stores independent binary judgments (1 approve, 0 reject) before adjudication. Each field has its own denominator. The supplementary 30 pathways are purposive. AC1 uses chance agreement 2p(1-p), with p the pooled approval frequency. Unanimous approval cannot establish detection of errors.
* adjudication.csv contains the six burden rulings. Five change the coded side. Relief status is unchanged. recipient_groups.csv is an exploratory interpretation of the 18 delivered pathways, not a separately validated classification.
* conditions.csv is a separate register of 94 conditions. previous_conditions.csv contains the previous 90. They are not counts of pathways.

## Outputs and interpretation

Open Hope_Final_Findings.html for the report. Manuscript_1 through Manuscript_6 supply the numerical cells for the current article. Table1 through Table7 preserve the analytical comparison series with earlier results. Cross_tabs and Equal_interview supply supporting checks. Network.svg and Hope_Role_Weights.csv contain the main figure and 44 weighted connections. Four unresolved role assignments stay in the cohort but have no role-based edge. The 22 agency attributions use actual holders independent of the role grouping.

The 29 CSVs are checked against fixed SHA-256 references in checks.json after normalizing line endings. A changed result stops the release. Graphics are regenerated from counts and are not compared as pixels. Use the unmodified files to reproduce the paper.

## Codes

Purpose M = maintain or restore, X = new possibility, B = both. Roles distinguish provider-shaped, self-directed, affected actor reported by others, shared choice, divided roles and unresolved choice. Holder P = provider, S = self-directed, A = affected. Action F = first person, C = group member, R = relayed, P = expected participation, N = unestablished. Outcome O = expected benefit, A = access, R = specific consequence, M = shortfall, N = unclear. Emotion D = downstream, U = upstream, B = both, L = linked with uncertain direction, N = no established link. A question mark denotes an unclassified field outside the analysis. See inputs/codebook.csv for burden and relief definitions. Historical NO_TRANSFER was a residual. The revised code requires evidence of persistence.
