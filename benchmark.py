"""Linux comparison. Each observation gets its own interpreter and 45 s deadline."""
import json
import os
import platform
from pathlib import Path
import resource
import statistics
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / 'src'))


def sample(engine, name):
    from model import parse, read
    from audit import check, ceiling
    if engine == 'original':
        sys.path.insert(0, str(ROOT / 'tests'))
        import original as solver
        sys.modules['solver'] = solver
    else:
        import solver
    from plan import build
    job = parse(read(ROOT / 'examples' / (name + '.json')))
    start = time.perf_counter_ns()
    try:
        if engine == 'best_fit':
            layout, metrics = solver.baseline(job), {}
        else:
            layout, metrics = solver.solve(job)
    except solver.Budget as error:
        data = {'unknown': str(error)}
    else:
        data = {'metrics': metrics}
    data['ms'] = round((time.perf_counter_ns()-start)/1e6, 4)
    data['rss_KiB'] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    if 'unknown' not in data:
        if layout is not None:
            plan = build(job, layout)
            data['score'] = (*check(job, plan), -ceiling(job, plan)[0])
        else:
            data['no_layout'] = True
    print(json.dumps(data))


def main():
    if sys.platform != 'linux':
        raise SystemExit('This optional benchmark uses Linux peak RSS and CPU affinity.')
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    report = dict(python=platform.python_version(), kernel=platform.release(),
                  arch=platform.machine(), base='2738a06eee813b75ca14f59784d83b88f0212bbd',
                  caps=dict(steps=3000000, states=120000, patterns=40000))
    engines = ['original', 'current', 'best_fit']
    for name in ('frame', 'frame2', 'labels', 'frame3'):
        rows = {key: [] for key in engines}
        for offset in range(3):
            for engine in engines[offset:]+engines[:offset]:
                out = subprocess.check_output([sys.executable, '-B', '-I', __file__,
                                               engine, name], timeout=45)
                rows[engine].append(json.loads(out))
        report[name] = {}
        for engine, runs in rows.items():
            times = [r.pop('ms') for r in runs]
            rss = [r.pop('rss_KiB') for r in runs]
            if runs[1:] != runs[:2]:
                raise AssertionError((engine, name, runs))
            report[name][engine] = dict(**runs[0], median_ms=statistics.median(times),
                                        samples_ms=times, peak_KiB=max(rss))
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    if len(sys.argv) == 3:
        sample(*sys.argv[1:])
    else:
        main()
