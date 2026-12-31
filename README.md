# NIH/NLM SPARK challenge systems (team jasonkerby)

CPU-only systems for the four NLM SPARK tasks. No hosted model APIs are used.

| Entry point | Task | Metric |
|---|---|---|
| src/dbt1_run.py | dbGaP Task 1: variable to ontology mapping | Mapping Alignment Accuracy |
| src/dbt2_run.py | dbGaP Task 2: cohort feasibility / study discovery | NDCG, binary relevance |
| src/pmt1_run.py | PubMed/PMC Task 1: known-item retrieval | MRR (top 5) |
| src/pmt2_run.py | PubMed/PMC Task 2: citation-grounded synthesis | Grounded Nugget F1 |

## Data (not included in this repository)
Challenge data, vocabularies and indexes are not committed. Fetch and build them as follows.

1. dbGaP snapshot:
   curl -O https://ftp.ncbi.nlm.nih.gov/dbgap/NLM_Challenge/dbgap.tar.gz && tar xzf dbgap.tar.gz -C data/dbgap_snapshot
   then python3 src/extract_dbgap.py && python3 src/build_study_profiles.py
2. RxNorm Current Prescribable Content (no license): download from https://www.nlm.nih.gov/research/umls/rxnorm/docs/prescribe.html and unpack RXNCONSO.RRF into data/vocab/rrf/.
3. SNOMED CT labels from the public EBI OLS4 API: python3 src/fetch_snomed_ols.py (development copy).
4. LOINC codes and names from the public NLM Clinical Tables service: python3 src/fetch_loinc_ct.py
5. Licensed vocabularies, once a UMLS license is approved, go under data/vocab/licensed/ and are picked up automatically by src/vocab_loader.py:
   - data/vocab/licensed/umls/MRCONSO.RRF (UMLS Metathesaurus)
   - data/vocab/licensed/snomed/**/sct2_Description_Snapshot*.txt (SNOMED CT RF2)
   - data/vocab/licensed/loinc/Loinc.csv (full LOINC release)
   Then run python3 src/vocab_loader.py. Do not redistribute these files.
6. PubMed baseline: python3 src/build_pubmed_abs.py streams https://ftp.ncbi.nlm.nih.gov/pubmed/.pubmed-spark/ and writes a title/abstract/MeSH index plus per-file text shards under SPARK_BIG (default /var/tmp/spark-index). Then python3 src/build_rowmap.py && python3 src/build_docstore.py

## Run
    python3 src/dbt2_run.py --input INPUT.jsonl --output OUTPUT.jsonl
    python3 src/dbt1_run.py --input INPUT.jsonl --output OUTPUT.jsonl
    python3 src/pmt1_run.py --input INPUT.jsonl --output OUTPUT.jsonl
    python3 src/pmt2_run.py --input INPUT.jsonl --output OUTPUT.jsonl
    python3 src/validate_output.py <dbt1|dbt2|pmt1|pmt2> OUTPUT.jsonl INPUT.jsonl

Container for the dbGaP tasks (CPU, offline):
    podman build -f docker/Dockerfile -t spark-dbgap .
    podman run --rm --network none -v $PWD/io:/io spark-dbgap dbt2 /io/dbt2_input.jsonl /io/dbt2_output.jsonl

## Methods
dbGaP Task 2: per-study text profile built from study metadata, dataset descriptions, genotype metadata and variable
names, descriptions and coded values. Field-weighted BM25, rule-based facet boosts (molecular data type, platform,
study design, population, primary vs secondary disease), and an idf-weighted query-term coverage boost.

dbGaP Task 1: exact normalized match to a lexicon term, then dbGaP curated ontology tags on the variable, then tags
propagated from variables with the same description, then a BM25 lexicon candidate whose name is covered by the query;
otherwise ONT_NONE.

PubMed Task 1: BM25 (SQLite FTS5) over title, abstract and MeSH terms.
PubMed Task 2: extractive baseline. Retrieves abstracts, selects sentences that cover the question terms, and writes
numbered citations, sentence-level citation links and reference excerpts. No generative model yet.
