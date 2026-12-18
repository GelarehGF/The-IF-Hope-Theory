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

## Manuscript cohort: 199 serious-adversity pathways

The current manuscript analyzes 199 unique pathway arrangements across 83 interview or panel units, selected from the 583 eligible human-interview pathways. The full-corpus registers and the earlier 185-pathway exact-match subset retain their original scope.

- [Manuscript Table 1 — valued-future purpose](tables/manuscript_table1_future_purpose.csv)
- [Manuscript Table 2 — goal and pathway roles](tables/manuscript_table2_actor_roles.csv)
- [Manuscript Table 3 — outcomes by roles](tables/manuscript_table3_outcomes_by_roles.csv)
- [Manuscript Table 4 — burden allocation](tables/manuscript_table4_burden_allocation.csv)
- [Manuscript Table 5 — emotion relationships](tables/manuscript_table5_emotion_directions.csv)
- [Pathway-level coding and evidence register](tables/manuscript_pathway_evidence_register.csv), [linked emotion evidence](tables/manuscript_linked_emotion_evidence.csv), and [directional emotion evidence](tables/manuscript_directional_emotion_evidence.csv)
- [Headline counts](tables/manuscript_headline_counts.csv), [interview-cluster sensitivity](tables/manuscript_interview_cluster_sensitivity.csv), [emotion target counts](tables/manuscript_emotion_targets.csv), [emotion voice counts](tables/manuscript_emotion_voice.csv), and [integrated RQ counts](tables/manuscript_integrated_three_way_counts.csv)
- [Evidence reference audit](tables/manuscript_evidence_reference_audit.csv)

The input decisions are provided in `coding/manuscript_pathway_decisions.csv`, `coding/manuscript_emotion_mentions.csv` and `coding/manuscript_emotion_directions.csv`. The same `python3 reproduce_hope_data.py --output rebuilt` command regenerates all 14 additional manuscript tables. Role arrangements are calculated from goal and pathway-choice codes. Outcome and burden codes are checked against the full-corpus register. The 20,000-resample interview-cluster sensitivity uses the original seed and recorded quantile convention. Both data editions reproduce all five tables and the original numerical results. Existing core outputs have not changed.

The manuscript data use controlled categorical fields and existing IDs/locators, with the established aliases applied to legacy locators containing names. Guest names, raw transcripts, direct quotations, source titles and private mappings are excluded from these new files. One legacy RQ2 reference has no match in the base evidence register and is retained with its explicit audit status. The other 833 distinct identifiers/locators are present in base tables. The analysis remains provisional pending independent human validation.

### Manuscript decision-code legend

| Field | Code meanings |
|---|---|
| purpose_code | M maintain or restore; X open a new possibility; B both purposes |
| goal_code | V provider/advocate; S focal actor's own goal; B affected party's goal as relayed; J joint framing; U unresolved |
| choice_code | V provider choice; S focal actor's own choice; B affected-party choice as relayed; J shared route choice/design; L leader known but choice unresolved; H hypothetical/advised route; U unresolved |
| action_code | F first-person reported action; C action reported by a member of the acting group; R action reported by another speaker; P proposed or expected participation; N action unspecified; U actor/action unresolved |
| outcome_code | O offered/expected benefit; A access or participation; R specific reported consequence; M shortfall/trade-off; N unspecified |
| relief_code | DELIVERED specific burden relief in reported practice; OPERATING route changes a condition without individual relief established; SAFEGUARD implemented safeguard with realized risk change untraced; OFFERED relief proposed; NO_TRANSFER specific relief unestablished |
| voice | self_report or relayed |
| direction | target_to_emotion or emotion_to_target, with explicit attribution |

A blank status or empty evidence-ID list retains the recorded absence of that specific evidence. Exact locators and evidence references are not substituted for missing claims.
