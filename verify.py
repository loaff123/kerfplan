"""Offline release gate. 'python verify.py' writes only to a temporary folder."""
import csv
import json
from collections import Counter
from dataclasses import asdict, replace
from pathlib import Path
import platform
import statistics
import subprocess
import sys
import tempfile
from time import perf_counter_ns
import unittest
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT/'src'), str(ROOT/'tests')]
from model import parse, read, mm
from solver import solve, baseline
from audit import check, ceiling
from plan import build
from oracle import exhaustive, cases


def ensure(ok, msg):
    if not ok:
        raise AssertionError(msg)


def dump(path, obj):
    path.write_text(json.dumps(obj, indent=2)+'\n', encoding='utf8', newline='\n')


def cli(code, *args):
    proc = subprocess.run([sys.executable, '-B', '-I', 'kerfplan.py', *args],
                          cwd=ROOT, capture_output=True, text=True, timeout=45)
    ensure(proc.returncode == code, (proc.stdout, proc.stderr, proc.returncode))
    return proc.stdout+proc.stderr


def campaign(folder):
    metrics = Counter()
    witness = {}
    for j in cases():
        expected = exhaustive(j)
        result, _ = solve(j)
        score = None
        if result is not None:
            plan = build(j, result)
            score = (*check(j, plan), -ceiling(j, plan)[0])
        ensure(score == expected, (j, score, expected))
        metrics['matched'] += 1
        greedy = baseline(j)
        if score is None:
            ensure(greedy is None, j)
            metrics['infeasible'] += 1
            continue
        metrics['feasible'] += 1
        if greedy is None:
            name = 'greedy_failed'
        else:
            gplan = build(j, greedy)
            ref = (*check(j, gplan), -ceiling(j, gplan)[0])
            ensure(score <= ref, (j, score, ref))
            name = ('lower_cost' if score[0] < ref[0] else
                    'other_gain' if score < ref else 'tie')
        metrics[name] += 1
        if name not in witness:
            witness[name] = dict(job_in_ticks=asdict(j), exact=plan,
                                 greedy=build(j, greedy) if greedy else None)
    ensure(metrics['matched'] >= 200 and 0 < metrics['feasible'] < metrics['matched'], metrics)
    dump(folder/'witnesses.json', witness)
    return dict(metrics)


def benchmark(job, runs, fn):
    durations = []
    for _ in range(runs):
        start = perf_counter_ns()
        result = fn(job)
        durations.append((perf_counter_ns()-start)/1e6)
    return result, round(statistics.median(durations), 4)


def run(out):
    out.mkdir()
    report = {}
    timing = {'python': platform.python_version(), 'unit':'ms', 'aggregation':'median',
              'scope':'solver only; excludes CLI and serialization'}
    for name in ('frame','trap','threshold'):
        path = ROOT/'examples'/(name+'.json')
        job = parse(read(path))
        folder = out/name
        log = cli(0,'solve',path,'--out',folder)
        log += cli(0,'check',path,folder/'plan.json')
        (folder/'run.txt').write_text(log, encoding='utf8', newline='\n')
        plan = read(folder/'plan.json')
        ET.parse(folder/'sheet.svg')
        with (folder/'pieces.csv').open(encoding='utf8',newline='') as f:
            rows = list(csv.DictReader(f))
        ensure(Counter(r['part'] for r in rows) == Counter({p.id:p.qty for p in job.parts}), name)
        for i, row in enumerate(plan['bars'],1):
            cut = [r for r in rows if r['bar']==str(i)]
            ensure([r['part'] for r in cut] == row['pieces'], name)
            ensure(cut[-1]['remaining_min_mm']==row['tail_min_mm'] and
                   cut[-1]['remaining_max_mm']==row['tail_max_mm'], name)
        (layout, stats), t = benchmark(job, 3, solve)
        greedy, gt = benchmark(job, 31, baseline)
        ensure(build(job, layout)==plan, 'unstable CLI result')
        gp = build(job, greedy)
        dump(folder/'best-fit.json', gp)
        a, b = check(job,plan), check(job,gp)
        ensure(a<=b, 'worse than greedy')
        report[name] = dict(exact=a, best_fit=b, kerf_ceiling_mm=mm(ceiling(job,plan)[0]),
                            search=stats)
        timing[name] = dict(exact_3=t,best_fit_31=gt)
        if name=='frame':
            ensure(a==(7280,14060,5,18) and b==(7600,65460,6,18), (a,b))
            first=read('examples/first-tie.json')
            ensure(check(job,first)==a, 'first four objectives changed')
            old = ceiling(job, first)[0]
            new = ceiling(job, plan)[0]
            ensure((old,new)==(333,416), (old,new))
            report[name]['first_ceiling_mm']=mm(old)
            # Validate the bottleneck by perturbing kerf in a fresh physical replay.
            for w in [new, new+1]:
                changed=replace(job,high=w)
                p=build(changed, layout)
                check(changed,p)
                ensure((p['bars'][2]['keep'] is True)==(w==new), w)
            damaged=read(folder/'plan.json')
            damaged['bars'][0]['pieces'][0]='beam'
            dump(out/'corrupted.json',damaged)
            msg=cli(2, 'check', path, out/'corrupted.json')
            ensure('incorrect tail interval' in msg,msg)
            report['tamper']=msg.strip()
            cli(2,'solve',ROOT/'examples/trap.json','--out',folder)
            ensure(read(folder/'plan.json')==plan, 'existing plan overwritten')
        if name=='trap':
            ensure(a[0]==4000 and b[0]==6000, 'packing trap')
            raw=read(path)
            raw['stock'][0]['qty']=1
            dump(out/'infeasible.json',raw)
            report['impossible']=cli(3,'solve',out/'infeasible.json').strip()
        if name=='threshold':
            nominal=replace(job,high=job.low)
            np=build(nominal,solve(nominal)[0])
            ensure(check(nominal,np)[0]==0 and a[0]==1250, 'threshold test')
            dump(out/'nominal-only.json',np)
            msg=cli(2,'check',path,out/'nominal-only.json')
            ensure('residual below minimum' in msg,msg)
            report['nominal_failure']=msg.strip()
    report['oracle']=campaign(out)
    dump(out/'outcomes.json',report)
    dump(out/'timing.json',timing)
    print(json.dumps(report,indent=2))
    print(json.dumps(timing))


def main():
    import os
    os.chdir(ROOT)
    tests = unittest.defaultTestLoader.discover('tests')
    checked = unittest.TextTestRunner(verbosity=2).run(tests)
    ensure(checked.wasSuccessful() and checked.testsRun>=12,'unit tests failed')
    if len(sys.argv)==3 and sys.argv[1]=='--record':
        run(Path(sys.argv[2]))
        return
    ensure(len(sys.argv)==1,'usage: python verify.py [--record NEW_DIR]')
    with tempfile.TemporaryDirectory() as d:
        out = Path(d)/'trial'
        run(out)
        names = {p.relative_to(out) for p in out.rglob('*') if p.is_file()}
        standard = {p.relative_to('results') for p in Path('results').rglob('*') if p.is_file()}
        ensure(names==standard,'missing or unexpected evidence files')
        for name in sorted(names-{Path('timing.json')}):
            ensure((out/name).read_bytes()==(ROOT/'results'/name).read_bytes(),
                   'different result: '+str(name))
        print(f'PASS | {len(names)-1} deterministic files matched; timing excluded')


if __name__=='__main__':
    main()
