"""Independent tiny-job oracle. Assign individual pieces to physical bars in all ways."""
from itertools import product
from random import Random
from model import Item, Job


def exhaustive(j):
    bars = [bar for bar in j.stock for _ in range(bar.qty)]
    pieces = [p.length for p in j.parts for _ in range(p.qty)]
    best = None
    for assign in product(range(len(bars)), repeat=len(pieces)):
        used = [0]*len(bars)
        counts = [0]*len(bars)
        for ix, size in zip(assign, pieces):
            used[ix] += size
            counts[ix] += 1
        tolerance = 10**12
        money = loss = opened = cuts = 0
        for b, n, total in zip(bars, counts, used):
            if not n:
                continue
            rem = b.length - b.trim - total - (n-1)*j.high
            if rem == 0 and j.end:
                cuts += n-1
            elif rem >= j.high + j.tail:
                rem -= j.high
                cuts += n
            else:
                break
            floor = max(j.tail, max(1, j.keep) if rem and rem >= j.keep else 0)
            tolerance = min(tolerance, j.high if j.end else j.high+(rem-floor)//n)
            money += b.price
            loss += b.length-total
            if rem >= j.keep:
                loss -= rem
            opened += 1
        else:
            score = money, loss, opened, cuts, -tolerance
            if best is None or score < best:
                best = score
    return best


def cases(n=400):
    rng = Random(739162)
    for i in range(n):
        fixed = i % 3 == 0
        hi = rng.randint(0, 3)*100
        lo = hi if fixed else rng.randint(0, hi)
        tail = 0 if fixed else rng.randint(0, 3)*100
        stock = tuple(Item(f's{k}', rng.randint(7, 23)*100, rng.randint(1, 2),
                           rng.randint(0, 2)*100, rng.randint(0, 6)*100)
                      for k in range(rng.randint(1, 2)))
        parts = tuple(sorted((Item(f'p{k}', rng.randint(1, 13)*100, rng.randint(1, 2))
                              for k in range(rng.randint(1, 3))), key=lambda v:-v.length))
        yield Job(f'tiny{i}', lo, hi, tail, rng.randint(0, 10)*100, fixed, stock, parts)
