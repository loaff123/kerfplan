import json
import unittest
from dataclasses import replace
from copy import deepcopy

from model import parse, read, ticks, unique, mm, Job, Item
from solver import solve, Budget, baseline
from plan import build
from audit import check, ceiling


def simple(length=1000, size=498, hi=2, tail=0, end=False, trim=0, qty=2):
    return Job('test', hi, hi, tail, 100, end, (Item('s',length,1,trim,9),),
               (Item('p', size, qty),))


def exact(j):
    layout, _ = solve(j)
    if layout is not None:
        return check(j, build(j, layout))


class Physical(unittest.TestCase):
    def test_precise(self):
        self.assertEqual(ticks('0.03'), 3)
        self.assertEqual(mm(3), '0.03')
        for s in ['1.234', 1.2, -1, True, '2e3', ' 3', None]:
            with self.assertRaises(ValueError):
                ticks(s)

    def test_last_cut(self):
        self.assertEqual(exact(simple()), (9,4,1,2))
        self.assertIsNone(exact(simple(length=999)))
        self.assertIsNone(exact(simple(length=998)))
        self.assertEqual(exact(simple(length=998,end=True)), (9,2,1,1))
        self.assertIsNone(exact(simple(length=999,end=True)))
        self.assertEqual(exact(simple(size=1000,qty=1,end=True)), (9,0,1,0))

    def test_trim_and_tail(self):
        self.assertEqual(exact(simple(length=1010,trim=2,tail=8)),(9,14,1,2))
        self.assertIsNone(exact(simple(length=1010,trim=3,tail=8)))
        self.assertEqual(exact(simple(length=1100)), (9,4,1,2))
        self.assertEqual(exact(simple(length=1099)), (9,103,1,2))

    def test_zero_return_threshold(self):
        # With two ticks to spare, one additional tick per cut eliminates the tail.
        j = replace(simple(length=1002),keep=0)
        plan = build(j, solve(j)[0])
        self.assertTrue(plan['bars'][0]['keep'])
        self.assertEqual(ceiling(j,plan),(2,1))

    def test_zero(self):
        self.assertEqual(exact(simple(size=500,hi=0)),(9,0,1,2))
        self.assertEqual(exact(simple(size=500,hi=0,end=True)),(9,0,1,1))

    def test_duplicate_lengths(self):
        j = replace(simple(), parts=(Item('a',498,1),Item('b',498,1)))
        self.assertEqual(exact(j), (9,4,1,2))

    def test_large_quantity(self):
        self.assertEqual(exact(simple(length=2000,size=8,qty=200)),(9,400,1,200))
        self.assertEqual(exact(replace(simple(size=8,qty=200),stock=(Item('z',10,200),))),
                         (0,400,200,200))

    def test_limits(self):
        for cap in ('states', 'steps', 'patterns'):
            with self.assertRaises(Budget):
                solve(simple(), **{cap:0})

    def test_exhausted_stock(self):
        self.assertIsNone(exact(simple(qty=3)))
        self.assertIsNone(baseline(simple(qty=3)))

    def test_bad_input(self):
        raw = read('examples/threshold.json')
        for key, bad in [('allow_factory_end',True),('kerf_mm',[3,1]),('job','<script>'),
                         ('stock',[]), ('parts',raw['parts']*2),('oops',1)]:
            with self.assertRaises(ValueError):
                parse({**raw,key:bad})
        with self.assertRaises(ValueError):
            json.loads('{"x":1,"x":2}', object_pairs_hook=unique)

    def test_tamper(self):
        j = simple()
        plan = build(j, solve(j)[0])
        for key, val in [('keep',1), ('stock','x'),('pieces',['p']),('cuts',1),
                         ('tail_min_mm','x'), ('tail_max_mm','1.00')]:
            altered = deepcopy(plan)
            altered['bars'][0][key] = val
            with self.assertRaises(ValueError):
                check(j, altered)
        for key, val in [('cents',0), ('cuts',True), ('lost_mm','0.00'),
                         ('bars',plan['bars']*2), ('job','new')]:
            with self.assertRaises(ValueError):
                check(j, {**plan,key:val})

    def test_threshold(self):
        j = parse(read('examples/threshold.json'))
        nominal = replace(j,high=j.low)
        self.assertEqual(exact(nominal)[0],0)
        self.assertEqual(exact(j)[0],1250)
        with self.assertRaisesRegex(ValueError,'residual below minimum'):
            check(j,build(nominal,solve(nominal)[0]))

    def test_failed_best_fit(self):
        j = parse(read('examples/trap.json'))
        j = replace(j,stock=(replace(j.stock[0],qty=2),))
        self.assertIsNone(baseline(j))
        self.assertEqual(exact(j)[0],4000)
