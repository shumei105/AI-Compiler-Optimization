"""Run with Python 3.10+ to audit the archived SQLite 3.50.4 device measurements."""
import csv
import hashlib
import json
import math
import random
import statistics as stats
from pathlib import Path

BASE = Path(__file__).resolve().parent
PLANS = ['O2', 'O3', 'C045', 'C048']
STAGES = ['first', 'index', 'group_sort', 'join']


def rows(path):
    with (BASE / path).open(encoding='utf-8-sig', newline='') as handle:
        return list(csv.DictReader(handle))


def load(path):
    return json.loads((BASE / path).read_text(encoding='utf-8-sig'))


def require(test, msg):
    if not test:
        raise ValueError(msg)


def indexed(path):
    table = rows(path)
    require(sorted(row['plan'] for row in table) == sorted(PLANS), path)
    return {row['plan']: row for row in table}


def main():
    env, status, settings = map(load, ['environment.json', 'status.json', 'settings.json'])
    raw = rows('raw.csv')
    summary, libs = indexed('summary.csv'), indexed('libraries.csv')
    require(status['complete'] and status['measurements'] == len(raw) == 128, 'measurement count')
    require(status['completed_rounds'] == len(settings['orders']) == 32, 'rounds')
    require(all(r['status'] == 'PASS' for r in indexed('correctness.csv').values()), 'exact checks')
    require(len(set(r['pid'] for r in raw)) == 128, 'processes')
    for name in ('warmup.csv', 'rewarm.csv'):
        warm = rows(name)
        require([r['plan'] for r in warm] == sum(settings['warmups'], []), name)
        require(all(r['status'] == 'PASS' for r in warm), name)
    partial = rows('original_partial.csv')
    require(len(partial) == 3 and all(int(r['round']) == 18 for r in partial), 'partial round')
    # Reconstruct the interrupted Windows CSV, including its BOM and CRLF.
    import io
    buf = io.StringIO(newline='')
    writer = csv.DictWriter(buf, fieldnames=list(raw[0]), lineterminator='\r\n')
    writer.writeheader()
    writer.writerows(raw[:68] + partial)
    require(hashlib.sha256(buf.getvalue().encode('utf-8-sig')).hexdigest()
            == env['reconstructed_interrupted_raw_sha256'], 'original interrupted file')
    for i, order in enumerate(settings['orders']):
        require(sorted(order) == sorted(PLANS), f'lineup {i+1}')
        for j, plan in enumerate(order):
            r = raw[i * 4 + j]
            require((int(r['round']), int(r['position']), r['plan']) == (i+1, j+1, plan), 'schedule')
            require(r['status'] == 'PASS' and r['variant'] == libs[plan]['variant'], 'status/variant')
            parts = [int(r[k + '_ns']) for k in STAGES]
            require(min(parts) > 0 and sum(parts) == int(r['total_ns']), 'stage sum')
    groups = {p: [r for r in raw if r['plan'] == p] for p in PLANS}
    totals = {p: [int(r['total_ns']) for r in g] for p, g in groups.items()}
    obj = load('objects.json')
    for p, group in groups.items():
        lib, result = libs[p], summary[p]
        require(set(obj[p]) == set(env['units']) and len(obj[p]) == 101, 'units')
        changes = [k for k in obj[p] if obj[p][k] != obj['O2'][k]]
        require(len(changes) == int(lib['changed_objects_vs_O2']), 'object differences')
        require(result['so_bytes'] == lib['bytes'] and result['text_bytes'] == lib['text_bytes'], 'size')
        require(int(result['rounds']) == len(group) == 32, 'samples per plan')
        for k in ['total', *STAGES, 'dlopen']:
            v = sorted(int(r[k + '_ns']) / 1e6 for r in group)
            for suffix, value in [('_ms', stats.median(v)), ('_p95_ms', v[math.ceil(.95*len(v))-1])]:
                require(abs(float(result[k + suffix]) - value) <= 0.000000501, p + ' ' + k + suffix)
        for ref in ('O2', 'O3'):
            a, b = totals[p], totals[ref]
            paired = [100 * (1 - x/y) for x, y in zip(a, b)]
            rng = random.Random(940)
            boot = sorted(stats.median(rng.choices(paired, k=len(a))) for _ in range(5000))
            values = {f'median_reduction_vs_{ref}_pct': 100 * (1 - stats.median(a)/stats.median(b)),
                      f'paired_reduction_vs_{ref}_pct': stats.median(paired),
                      f'wins_vs_{ref}': sum(x > 0 for x in paired),
                      f'paired_vs_{ref}_lo95_pct': boot[124], f'paired_vs_{ref}_hi95_pct': boot[4874]}
            for key, value in values.items():
                require(float(result[key]) == round(value, 4), p + ' ' + key)
        best = sum(t == min(v) for t, v in zip(totals[p], zip(*totals.values())))
        print(p, 'median_ms', result['total_ms'], 'fastest_rounds', best, 'changed_objects', len(changes))
    cfg = load('plans.json')
    csv_file = BASE.parents[3] / 'pass_configs/sqlite_v94_harmonyos.csv'
    actual = []
    for p, mapping in cfg['requested'].items():
        for unit, key in mapping.items():
            for i, (pipeline, flags) in enumerate(cfg['actual_steps'][key], 1):
                actual.append([p, libs[p]['variant'], unit, str(i), ' '.join(flags), pipeline,
                               str(int(obj[p][unit] != obj['O2'][unit]))])
    require([list(r.values()) for r in rows(csv_file)] == actual, 'pass config')
    for label, ids in [('original', range(17)), ('resumed', range(17, 32)),
                       ('exclude rounds 4 and 15', [i for i in range(32) if i not in (3, 14)])]:
        print(label, 'paired reduction vs O2 (%)',
              {p: round(stats.median(100*(1-totals[p][i]/totals['O2'][i]) for i in ids), 4) for p in PLANS})
    print('PASS: 32 rounds / 128 samples, time, size, bootstrap, split, pipeline')


if __name__ == '__main__':
    main()
