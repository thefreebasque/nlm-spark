"""Format checks for SPARK output JSONL files (shapes taken from the official sample submissions).
Usage: python3 src/validate_output.py <dbt1|dbt2|pmt1|pmt2> output.jsonl [input.jsonl]"""
import json, re, sys
PHS = re.compile(r'^phs\d{6}\.v\d+\.p\d+$')
PMREF = re.compile(r'^(PMID: ?\d+|PMC\d+|PMCID: ?PMC\d+)')
def main():
    task, path = sys.argv[1], sys.argv[2]
    errs = []; ids = []; n = 0
    for i, l in enumerate(open(path, encoding='utf-8'), 1):
        if not l.strip(): continue
        n += 1
        try: d = json.loads(l)
        except Exception as e: errs.append(f'line {i}: bad json {e}'); continue
        md = d.get('metadata', {})
        key = 'mapping_id' if task == 'dbt1' else 'info_need_id'
        for k in ('team_id', 'submission_id', key):
            if k not in md: errs.append(f'line {i}: metadata.{k} missing')
        ids.append(md.get(key))
        if task == 'dbt1':
            mt = d.get('mapping_targets')
            if not isinstance(mt, dict): errs.append(f'line {i}: mapping_targets missing'); continue
            if 'ONT_NONE' not in mt:
                for k in ('UMLS_targets', 'RxNorm_targets', 'SNOMED_CT_targets', 'LOINC_targets'):
                    if k not in mt: errs.append(f'line {i}: {k} missing')
            if 'source_variable' not in d: errs.append(f'line {i}: source_variable missing')
        elif task == 'dbt2':
            r = d.get('results')
            if not isinstance(r, list): errs.append(f'line {i}: results must be a list')
            else:
                errs += [f'line {i}: bad study accession {x!r}' for x in r if not PHS.match(str(x))]
                if len(set(r)) != len(r): errs.append(f'line {i}: duplicate studies in results')
        elif task == 'pmt1':
            r = d.get('response')
            if not isinstance(r, list) or not (1 <= len(r) <= 5): errs.append(f'line {i}: response must list 1..5 ids')
            else: errs += [f'line {i}: bad id {x!r}' for x in r if not PMREF.match(str(x))]
        elif task == 'pmt2':
            if not d.get('response_str'): errs.append(f'line {i}: empty response_str')
            refs = {r.get('reference_id') for r in d.get('references', [])}
            for s in d.get('sentences', []):
                for v in s.values():
                    errs += [f'line {i}: citation {c} not in references' for c in v.get('supported_citations', []) if c not in refs]
    if len(ids) != len(set(ids)): errs.append('duplicate ids in output')
    if len(sys.argv) > 3:
        key = 'mapping_id' if task == 'dbt1' else 'info_need_id'
        in_ids = [json.loads(l)['metadata'].get(key) for l in open(sys.argv[3], encoding='utf-8') if l.strip()]
        if in_ids != ids: errs.append(f'output ids/order differ from input ({len(in_ids)} vs {len(ids)})')
    print(json.dumps({'task': task, 'records': n, 'ok': not errs, 'errors': errs[:20]}))
    sys.exit(1 if errs else 0)
if __name__ == '__main__':
    main()
