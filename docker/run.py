"""Container entrypoint: python run.py <task> <input.jsonl> <output.jsonl>
task in {dbt1, dbt2}. Artifacts are read from $SPARK_INDEX (default /opt/spark/index)."""
import sys, os, subprocess
here = os.path.dirname(os.path.abspath(__file__))
idx = os.environ.get('SPARK_INDEX', os.path.join(here, 'index'))
def main():
    if len(sys.argv) != 4 or sys.argv[1] not in ('dbt1', 'dbt2'):
        print(__doc__); sys.exit(2)
    task, inp, out = sys.argv[1:]
    if task == 'dbt2':
        cmd = [sys.executable, os.path.join(here, 'src', 'dbt2_run.py'), '--profiles', os.path.join(idx, 'study_profiles.jsonl'), '--input', inp, '--output', out]
    else:
        cmd = [sys.executable, os.path.join(here, 'src', 'dbt1_run.py'), '--lexicon', os.path.join(idx, 'concepts.jsonl'), '--variables', os.path.join(idx, 'variables.jsonl'), '--input', inp, '--output', out]
    rc = subprocess.call(cmd)
    if rc == 0:
        rc = subprocess.call([sys.executable, os.path.join(here, 'src', 'validate_output.py'), task, out, inp])
    sys.exit(rc)
if __name__ == '__main__':
    main()
