"""Container entrypoint.
Usage:
  python run.py <dbt1|dbt2|pmt1|pmt2> <input.jsonl> <output.jsonl>
  python run.py <input.jsonl> <output.jsonl>          (task taken from $SPARK_TASK)
Artifacts: dbGaP indexes from $SPARK_INDEX (default /opt/spark/index);
PubMed indexes from $SPARK_BIG (default /opt/spark/pubmed).
"""
import sys, os, subprocess
here = os.path.dirname(os.path.abspath(__file__))
idx = os.environ.get('SPARK_INDEX', os.path.join(here, 'index'))
big = os.environ.get('SPARK_BIG', os.path.join(here, 'pubmed'))
TASKS = ('dbt1', 'dbt2', 'pmt1', 'pmt2')

def main():
    args = sys.argv[1:]
    if len(args) == 2 and os.environ.get('SPARK_TASK') in TASKS:
        args = [os.environ['SPARK_TASK']] + args
    if len(args) != 3 or args[0] not in TASKS:
        print(__doc__); sys.exit(2)
    task, inp, out = args
    src = lambda f: os.path.join(here, 'src', f)
    if task == 'dbt2':
        cmd = [sys.executable, src('dbt2_run.py'), '--profiles', os.path.join(idx, 'study_profiles.jsonl'), '--input', inp, '--output', out]
    elif task == 'dbt1':
        cmd = [sys.executable, src('dbt1_run.py'), '--lexicon', os.path.join(idx, 'concepts.jsonl'), '--variables', os.path.join(idx, 'variables.jsonl'), '--input', inp, '--output', out]
    elif task == 'pmt1':
        cmd = [sys.executable, src('pmt1_run.py'), '--db', os.path.join(big, 'pubmed_abs.db'), '--input', inp, '--output', out]
    else:
        cmd = [sys.executable, src('pmt2_run.py'), '--fts', os.path.join(big, 'pubmed_abs.db'), '--docs', os.path.join(big, 'pubmed_docs.db'), '--input', inp, '--output', out]
    env = dict(os.environ, SPARK_BIG=big)
    rc = subprocess.call(cmd, env=env)
    if rc == 0:
        rc = subprocess.call([sys.executable, src('validate_output.py'), task, out, inp])
    sys.exit(rc)

if __name__ == '__main__':
    main()
