# Whose Hope? Reproducible analysis

**[Run the complete analysis in your browser](https://gelarehgf.github.io/The-IF-Hope-Theory/reproduce/)** · [Methods and code definitions](reproduce/README.md) · [Python script](reproduce/run.py) · [Coded inputs](reproduce/inputs/)

Open the analysis page and select **Run analysis**. The browser calculates all three research questions and checks 29 CSV outputs. Download the tables, weighted network, four charts and full report as one ZIP. No IDE or sign-in is required.

The final study uses 105 primary pathways across 57 interviews and a nested 114-pathway sensitivity cohort. The release reconstructs the reported results from reviewed decisions, including six supplementary adjudications and pre-adjudication Gwet’s AC1. Raw transcripts and reviewer narratives are excluded. For blind review use the separately supplied anonymous bundle, since public repository metadata identifies the account.

## Earlier research materials

The sections below document earlier versions and are retained for provenance. Use the reproduction link above for current manuscript results.


Provisional research data and reproduction materials for the Hope study. The current corpus contains 149 reviewed transcript versions, representing 130 distinct human interviews or panels following repeat-recording reconciliation, plus one reviewed non-interview source. The coded register contains 650 deduplicated goal accounts and 586 reporting pathway arrangements. Thirteen related case studies contribute 29 crosswalked decision accounts.

### Interactive RQ evidence explorer

[Open the current evidence explorer](https://gelarehgf.github.io/The-IF-Hope-Theory/). This single dashboard switches between RQ1 goal-linked Hope components, RQ2 actor roles and influence, and RQ3 burden allocation and outcomes. Select an interview and a coded record to inspect the evidence IDs and the reported-link statuses. The dashboard uses only the pseudonymized coded data. The website address belongs to the named publication repository and is for the final publication edition.

### Current data availability

The [data-availability folder](data-availability/) contains pseudonymized qualitative coding, source-unit and evidence crosswalks, CSV and Excel tables, and the standalone Python reproduction program. It also contains 2,118 semantic embeddings of pseudonymized coded-summary records. Original transcript files, direct excerpts, identity keys, source titles, and full-transcript embeddings are retained locally.

- [Data availability README](data-availability/README.md)
- [Core evidence table](data-availability/tables/hope_construct_evidence.csv)
- [Case decision crosswalk](data-availability/tables/Hope_Case_Study_Crosswalk.csv)
- [Coding codebook](data-availability/tables/Hope_Coding_Codebook.csv)
- [Verified reproduction checks](data-availability/Reproduction_Checks.json)
- [Single Python program](data-availability/reproduce_hope_data.py)

From the repository checkout:

```sh
cd data-availability
python3 reproduce_hope_data.py --output rebuilt
```

The repository provides inspectable plain-text CSV and JSON. The default execution requires only standard Python and recreates both Excel workbooks. The optional model build uses the pinned local sentence-transformer and dependency versions documented in the data README. Counts reproduce from saved qualitative decisions; embeddings support supplementary semantic comparisons.

### Historical RQ1 dashboard

The original RQ1 Evidence Explorer remains preserved in the repository history as an earlier snapshot based on the 138 episode records and source workbook registered on December 8, 2026. Its episode-level construct status and co-presence links describe that older register. It does not incorporate the expanded source roster, deduplicated goal-specific links, actor-role review, burden allocation, or later emotion analysis. Use the current data availability tables for current whole-corpus findings. The historical dashboard is separate from the anonymized data edition.

### Review status

The data are provisional. Author and citation metadata will be provided with the final publication edition. For anonymous review, use an identity-neutral copy of the data-availability folder without the named repository history or historical dashboard.

### Manuscript analysis

The [manuscript cohort tables and evidence register](data-availability/README.md#manuscript-cohort-199-serious-adversity-pathways) cover 199 serious-adversity pathways across 83 interview or panel units. The existing single Python program reproduces all five manuscript tables and the associated cluster sensitivity calculations.
