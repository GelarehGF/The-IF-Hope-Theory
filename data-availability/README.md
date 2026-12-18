# Hope data availability — provisional analysis

## Reproduce the tables

Run from this directory:

```sh
python3 reproduce_hope_data.py --output rebuilt
```

The single executable uses only the Python standard library. All reviewed coding is supplied as readable JSON in `coding/`. The script recreates the CSV tables, Excel workbooks, interview-level summaries, case-study crosswalk, and emotion-sequence comparisons without an LLM. Results are calculated from the saved qualitative decisions. Independent recoding from raw narratives is a separate research activity.

Current coverage: 149 reviewed transcript versions, 130 distinct human interviews or panels, one reviewed non-interview, 650 deduplicated goal accounts, 586 reporting pathway arrangements, 13 related case studies and 29 case decision accounts. Source repeats and multiple goal-specific ties to one arrangement retain their crosswalks.

## Data files

- `tables/hope_episode_inventory.csv` is the episode register and review coverage.
- `tables/hope_reporting_goals.csv`, `hope_goal_relationships.csv` and `hope_goal_crosswalk.csv` distinguish original and deduplicated goal accounts, with evidence IDs on each link.
- `tables/hope_goal_pathway_barrier_emotion.csv` joins each linked goal, pathway, barrier and emotion record.
- `tables/hope_construct_evidence.csv` and the emotion evidence/link tables preserve the registered passage identifiers and coding.
- `tables/hope_rq2_rq3_pathway_results.csv` and `hope_pathway_crosswalk.csv` contain actor, influence, burden, relief, action/outcome codes and original-to-reporting route mappings.
- `tables/hope_rq123_integrated.csv` preserves the earlier exact-match subset and its distinct denominator.
- The case-study source register, event crosswalk, evidence index and emotion sequence/action/provider/follow-through tables are available as CSV; the program recreates their Excel workbook.
- `tables/Hope_Coding_Codebook.csv` defines the principal categories. The original statuses are retained in all linked tables.
- `tables/hope_rebuild_checksums.csv` records deterministic output checksums.

The current-corpus figures remain in the research results report and are omitted from this data package.

## Pseudonymized shareable draft

This edition suppresses guest names, source titles, direct quotations, original filenames and source fingerprints. Guest codes are recorded in the episode register; confirmed repeated recordings and identified returning guests retain consistent coding. Legacy paragraph identifiers that contained names have opaque aliases and a one-to-one mapping in the local edition. Other original Evidence IDs are retained. The exact quote and identity key are held only in the local edition.

This edition regenerates the same numerical findings from pseudonymized reviewed decisions. The raw source documents are withheld. Qualitative goal, route and actor labels remain as pseudonymized coding summaries; contextual identification can still be possible in a corpus of publicly accessible interviews, so this is a shareable draft and not a claim of irreversible anonymization.

**Anonymous review edition.** Author names, affiliations, named repository links and citation metadata identifying the authors are withheld for blind review. The author and citation information will be provided in the publication edition after review. This shareable data edition is published; an identity-neutral copy can be used for anonymous review.


## Semantic embeddings and auditability

The program has a genuine, offline sentence-embedding implementation using sentence-transformers/all-MiniLM-L6-v2, pinned to the revision and file fingerprints in `embeddings/model_manifest.json`. It encodes 384-dimensional vectors on CPU, splits long inputs into nonoverlapping token chunks, and uses normalized mean pooling.

Both editions use the identical 2,118 pseudonymized coded-summary inputs and frozen vectors in `embeddings/semantic_inputs.csv` and `embeddings/coded_record_vectors.csv` (the local edition also supports gzip). The input table identifies the original coding record, interview group, construct, coding status and associated Evidence IDs. It retains 650 coded goal labels, 583 human-interview reporting pathways (three private-cohort pathways are outside this embedding analysis), 238 available human-interview barrier summaries, 80 goals with a coded agency link, and 567 coded emotion mentions. The agency-linked labels retain 78 evidenced and two partial link statuses. The label represents a coded relationship to a goal; it is not an embedding of the withheld agency quotation.

The same program regenerates four semantic analysis tables from the stored vectors using the standard library. Cosine scores are calculated across normalized, equally weighted available construct means; duplicate text labels within an interview and construct receive one weight. The interview is the comparison unit. The similarity tables are exploratory semantic comparisons of existing codes; they do not establish additional Hope links, causal influence, or psychological hope. The original RQ1–RQ3 and emotion counts are computed independently from the reviewed coding.

To regenerate the embeddings themselves, use the recorded model snapshot and pinned dependencies:

```sh
python3 -m pip install -r requirements-embeddings.txt
python3 reproduce_hope_data.py --build-embeddings --model-path /path/to/pinned-model-snapshot --output rebuilt
```

The ordinary reproduction command does not need an installed embedding model. It checks the frozen semantic-input hashes and recalculates the numerical analysis from the stored vectors. Fresh model encoding can differ slightly across numerical environments even when model weights are identical.

The qualitative coding preceded the embedding audit. The source-to-code decision trail is available in the local edition, including exact excerpts, actor attribution and code statuses. Embedding retrieval does not recreate researcher judgment from text alone. Organization Studies encourages data sharing where appropriate to the ethics and rights involved and accepts an explanation when some data cannot be shared. See [Organization Studies author guidelines](https://journals.sagepub.com/author-instructions/OSS). Text embedding inversion can reveal original content; see [Morris et al., EMNLP 2023](https://aclanthology.org/2023.emnlp-main.765/). For that reason, the shareable semantic vectors are encoded from pseudonymized coding summaries, while the full transcript index stays local.

## Repository file format

This repository distributes the inspected, pseudonymized tables as plain-text CSV and coding JSON, including the numeric embedding vectors. The standalone Python program regenerates both Excel workbooks and all numerical results from these inputs. The prebuilt binary workbooks are kept in the local draft. No original transcript, private vector index or identity key is included.
