# Docker images

One image per task. All run on CPU with `--network none`.

| Image | Dockerfile | Task |
|---|---|---|
| spark-dbt1 | docker/Dockerfile.dbt1 | dbGaP Task 1 |
| spark-dbt2 | docker/Dockerfile.dbt2 | dbGaP Task 2 |
| spark-pmt1 | docker/Dockerfile.pmt1 | PubMed/PMC Task 1 |
| spark-pmt2 | docker/Dockerfile.pmt2 | PubMed/PMC Task 2 |

Build from the repository root:

    podman build -f docker/Dockerfile.dbgap -t spark-dbgap .
    podman build -f docker/Dockerfile.dbt1 -t spark-dbt1 .
    podman build -f docker/Dockerfile.dbt2 -t spark-dbt2 .
    podman build -f docker/Dockerfile.pmt1 -t spark-pmt1 .
    podman build -f docker/Dockerfile.pmt2 -t spark-pmt2 .

Run (the dbGaP images contain their indexes):

    podman run --rm --network none -v $PWD/io:/io spark-dbt1 /io/dbt1_input.jsonl /io/dbt1_output.jsonl
    podman run --rm --network none -v $PWD/io:/io spark-dbt2 /io/dbt2_input.jsonl /io/dbt2_output.jsonl

The PubMed images read prebuilt indexes mounted at /opt/spark/pubmed
(pubmed_abs.db, pubmed_docs.db, pubmed_rowmap.db):

    podman run --rm --network none -v /var/tmp/spark-index:/opt/spark/pubmed:ro -v $PWD/io:/io spark-pmt1 /io/pmt1_input.jsonl /io/pmt1_output.jsonl
    podman run --rm --network none -v /var/tmp/spark-index:/opt/spark/pubmed:ro -v $PWD/io:/io spark-pmt2 /io/pmt2_input.jsonl /io/pmt2_output.jsonl

Each run validates its output format before exiting. The exact input/output paths and mount
conventions will be aligned with NLM's technical submission instructions when they are available.
