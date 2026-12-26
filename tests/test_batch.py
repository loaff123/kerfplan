"""Regressions for limited supply, repeated orders, tied baskets and label recovery."""
from dataclasses import replace
from itertools import islice, product
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess
import sys
import unittest

from audit import check, ceiling
from model import Item, Job, parse, read
from oracle import cases, exhaustive
from plan import build
from solver import solve, baseline


def cash_floor(job, discount=0):
    """Independent relaxation for the small non-flush frame catalogue.

    Compute reachable sums with each piece usable at most once per bar.
    Different bars may reuse the same piece in this relaxation, so it can
    underestimate required spending, never overestimate it.
    """
    if job.end:
        raise ValueError('requires full final separations')
    # A scarce brace can be packed twice on R2. Reduce its *weight* for
    # the certificate while keeping its true size for every fit decision.
    sizes = [(p.length + job.high, discount if p.id == 'brace' else 0)
             for p in job.parts for _ in range(p.qty)]
    bounds = []
    for bar in job.stock:
        limit = bar.length-bar.trim-job.tail
        reachable = {(0, 0)}
        for size, deduction in sizes:
            reachable |= {(x+size, y+size-deduction) for x, y in reachable if x+size <= limit}
        bounds.append(max(weight for _, weight in reachable))
    return min(sum(q*b.price for q, b in zip(qty, job.stock))
               for qty in product(*(range(b.qty+1) for b in job.stock))
               if sum(q*n for q, n in zip(qty, bounds)) >= sum(x-d for x, d in sizes))


class Batch(unittest.TestCase):
    def test_double(self):
        raw = read('examples/frame.json')
        raw['job'] += '-x2'
        for row in raw['parts']+raw['stock']:
            row['qty'] *= 2
        self.assertEqual(raw, read('examples/frame2.json'))
        job = parse(raw)
        result = build(job, solve(job)[0])
        self.assertEqual(check(job, result), (13450, 32480, 9, 36))
        self.assertEqual(ceiling(job, result), (416, 6))
        self.assertEqual(cash_floor(job), 12660)  # unweighted bound is insufficient
        self.assertEqual(cash_floor(job, 7500), result['cents'])
        self.assertEqual(result, read('evidence/frame2/plan.json'))
        greedy = build(job, baseline(job))
        self.assertEqual(greedy, read('evidence/frame2/best-fit.json'))
        self.assertEqual(check(job, greedy), (15200, 134140, 12, 36))
        once = read('results/frame/plan.json')
        twice = dict(job=job.name, bars=once['bars']*2, cents=2*once['cents'],
                     cuts=36, lost_mm='281.20')
        self.assertEqual(check(job, twice), (14560, 28120, 10, 36))

    def test_batch_cli_export(self):
        with TemporaryDirectory() as tmp:
            dest = Path(tmp)/'two'
            for args in (['solve', 'examples/frame2.json', '--out', dest],
                         ['check', 'examples/frame2.json', dest/'plan.json']):
                subprocess.run([sys.executable, '-B', '-I', 'kerfplan.py', *args],
                               timeout=45, check=True, capture_output=True)
            for name in ('plan.json', 'pieces.csv', 'sheet.svg'):
                self.assertEqual((dest/name).read_bytes(), (Path('evidence/frame2')/name).read_bytes())

    def test_labels_and_corruption(self):
        job = parse(read('examples/labels.json'))
        layout, stats = solve(job)
        self.assertEqual(stats['patterns'], 16)
        plan = build(job, layout)
        self.assertEqual(check(job, plan), (1900, 5120, 1, 16))
        row = plan['bars'][0]['pieces']
        self.assertEqual(row, [p.id for p in job.parts])
        row[0] = row[1]  # identical lengths. Geometry alone cannot catch this.
        with self.assertRaisesRegex(ValueError, 'extra or unknown part'):
            check(job, plan)

    def test_tied_prices(self):
        job = parse(read('examples/labels.json'))
        # Equally priced stock can differ in trim, loss and tolerance.
        job = replace(job, stock=(Item('A', 220000, 1, 100, 80),
                                  Item('B', 200000, 1, 0, 80)))
        self.assertEqual(solve(job)[0][0][0], 1)

    def test_unusable_stock(self):
        extra = tuple(Item(f'x{i}', 4000-i*100, 1, 0, 1) for i in range(11))
        stock = (Item('free', 10000, 49), Item('paid', 10000, 1, 0, 5000))
        job = Job('spare', 0, 0, 0, 10000, False, stock+extra,
                  (Item('large', 5100, 50), Item('small', 4200, 46)))
        layout, stats = solve(job)
        self.assertEqual(check(job, build(job, layout)), (5000, 51800, 50, 96))
        self.assertLess(stats['states'], 3000)

    def test_cheap_bars_cannot_fit_long_parts(self):
        stock = (Item('free', 10000, 12), Item('paid', 10000, 1, 0, 5000))
        for kinds in (7, 11):  # purchase enumeration and fallback
            short = tuple(Item(f'x{i}', 5000-i*50, 1, 0, 1) for i in range(kinds))
            job = Job('spare', 0, 0, 0, 10000, False, stock+short,
                      (Item('large', 5100, 13), Item('small', 4200, 9)))
            self.assertEqual(check(job, build(job, solve(job)[0])), (5000, 25900, 13, 22))

    def test_large_catalogue(self):
        job = parse(read('examples/labels.json'))
        job = replace(job, stock=(Item('A', 200000, 100, 0, 50),
                                  Item('B', 220000, 100, 0, 65)))
        self.assertEqual(check(job, build(job, solve(job)[0])), (50, 5120, 1, 16))

    def test_more_oracles(self):
        for job in islice(cases(1600), 400, None):
            layout, _ = solve(job)
            score = None
            if layout is not None:
                plan = build(job, layout)
                score = (*check(job, plan), -ceiling(job, plan)[0])
            self.assertEqual(score, exhaustive(job), job)

    def test_cli_unknown(self):
        # Distinct lengths prevent label grouping. All subsets fit, >40k patterns.
        import json
        data = read('examples/labels.json')
        for n, p in enumerate(data['parts']):
            p['mm'] += n
        with TemporaryDirectory() as tmp:
            path = Path(tmp)/'many.json'
            path.write_text(json.dumps(data), encoding='utf8')
            out = Path(tmp)/'out'
            process = subprocess.run([sys.executable, '-B', '-I', 'kerfplan.py', 'solve',
                                      path, '--out', out], capture_output=True, text=True,
                                     timeout=45)
            self.assertEqual(process.returncode, 4)
            self.assertIn('UNKNOWN | patterns limit', process.stderr)
            self.assertNotIn('Optimal', process.stdout)
            self.assertFalse(out.exists())
