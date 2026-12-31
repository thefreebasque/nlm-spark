# SPARK dbGaP image (CPU only, no network needed at run time).
# Build from the repo root:  podman build -f docker/Dockerfile -t spark-dbgap .
# Run:  podman run --rm --network none -v $PWD/io:/io spark-dbgap dbt2 /io/input.jsonl /io/output.jsonl
FROM docker.io/library/python:3.13-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 SPARK_INDEX=/opt/spark/index
WORKDIR /opt/spark
COPY src/ /opt/spark/src/
COPY docker/run.py /opt/spark/run.py
COPY index/study_profiles.jsonl index/concepts.jsonl index/variables.jsonl /opt/spark/index/
ENTRYPOINT ["python", "/opt/spark/run.py"]
