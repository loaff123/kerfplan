"""Optional, independent SciPy/HiGHS audit of the fixed two-kit example only."""
from decimal import Decimal
from itertools import product
import json
from pathlib import Path

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp


def verify():
    base = Path(__file__).resolve().parents[1]
    job = json.loads((base/'examples/frame2.json').read_text())
    assert job['allow_factory_end'] is False
    high = int(Decimal(job['kerf_mm'][1])*100)
    tail, keep = 100*job['min_tail_mm'], 100*job['keep_mm']
    items, stock = job['parts'], job['stock']
    target = [p['qty'] for p in items]
    lengths = [100*p['mm'] for p in items]
    avail = [b['qty'] for b in stock]
    columns = []
    for i, b in enumerate(stock):
        usable = (b['mm']-b['trim_mm'])*100
        for counts in product(*(range(q+1) for q in target)):
            n = sum(counts)
            if not n:
                continue
            finished = sum(q*size for q, size in zip(counts, lengths))
            left = usable-finished-high*n
            if left < tail:
                continue
            loss = 100*b['mm']-finished-(left if left >= keep else 0)
            ceiling = (usable-finished-(keep if left >= keep else tail))//n
            use = [int(i == k) for k in range(len(stock))]
            columns.append([*counts, *use, b['cents'], loss, 1, n, ceiling])
    matrix = np.array(columns, dtype=np.int64).T
    constraints = [LinearConstraint(matrix[:-5], target+[0]*len(stock), target+avail)]
    metrics = []

    def optimize(cost, mask):
        result = milp(cost, integrality=1, bounds=Bounds(0, mask),
                      constraints=constraints, options={'mip_rel_gap': 0, 'time_limit': 30})
        if result.status == 2:
            return None
        if not result.success:
            raise RuntimeError(result.message)
        x = np.rint(result.x).astype(np.int64)
        if not (np.all((x >= 0) & (x <= mask)) and all(
                np.all((c.lb <= c.A @ x) & (c.A @ x <= c.ub)) for c in constraints)):
            raise ValueError('failed integer replay')
        return int(cost @ x)

    for objective in matrix[-5:-1]:
        optimum = optimize(objective, max(avail))
        assert optimum is not None
        metrics.append(optimum)
        constraints.append(LinearConstraint(objective, optimum, optimum))
    for threshold in (416, 417):
        mask = (matrix[-1] >= threshold)*max(avail)
        feasible = optimize(matrix[-2], mask) is not None
        assert feasible == (threshold == 416)
    assert metrics == [13450, 32480, 9, 36]
    print(f'PASS | {len(columns)} columns | {metrics} | 416 feasible, 417 infeasible at these totals')


if __name__ == '__main__':
    verify()
