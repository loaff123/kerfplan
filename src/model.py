"""Input contract. Lengths are integer hundredths of a millimetre throughout."""
import json
import re
from dataclasses import dataclass
from pathlib import Path


def require(ok, message):
    if not ok:
        raise ValueError(message)


def unique(pairs):
    result = {}
    for k, v in pairs:
        require(k not in result, f"duplicate JSON field {k!r}")
        result[k] = v
    return result


def read(path):
    with Path(path).open('rb') as f:
        raw = f.read(1_000_001)
    require(len(raw) <= 1_000_000, "input exceeds 1 MB")
    return json.loads(raw.decode('utf-8-sig'), object_pairs_hook=unique)


def fields(obj, keys):
    require(type(obj) is dict and set(obj) == set(keys.split()), "expected fields: " + keys)


def ident(x):
    require(type(x) is str and re.fullmatch('[A-Za-z0-9][A-Za-z0-9_-]{0,19}', x),
            'IDs must be 1-20 ASCII letters/digits/_/-, starting with letter or digit')
    return x


def count(x, lo=1, hi=200):
    require(type(x) is int and lo <= x <= hi, f'expected integer {lo}..{hi}')
    return x


def ticks(x, positive=False):
    s = str(x)
    require(type(x) in (int, str) and re.fullmatch(r'[0-9]{1,7}(?:\.[0-9]{1,2})?', s),
            "use integer mm or quoted decimal mm with up to two places")
    unit, _, frac = s.partition('.')
    v = int(unit)*100 + int(frac.ljust(2, '0'))
    require(not positive or v > 0, "zero length")
    return v


def mm(n):
    return f'{n//100}.{n%100:02d}'


@dataclass(frozen=True)
class Item:
    id: str
    length: int
    qty: int
    trim: int = 0
    price: int = 0


@dataclass(frozen=True)
class Job:
    name: str
    low: int
    high: int
    tail: int
    keep: int
    end: bool
    stock: tuple
    parts: tuple


def parse(data):
    fields(data, 'job kerf_mm min_tail_mm keep_mm allow_factory_end stock parts')
    k = data['kerf_mm']
    require(type(k) is list and len(k) == 2, 'kerf_mm must be [min,max]')
    lo, hi = map(ticks, k)
    require(lo <= hi, "kerf bounds reversed")
    end = data['allow_factory_end']
    tail = ticks(data['min_tail_mm'])
    require(type(end) is bool and (not end or (lo == hi and tail == 0)),
            "factory end requires fixed kerf and zero min_tail_mm")

    def rows(key):
        raw = data[key]
        require(type(raw) is list and 1 <= len(raw) <= 16, f'need 1..16 {key} types')
        items = []
        for r in raw:
            stock = key == 'stock'
            fields(r, 'id mm qty trim_mm cents' if stock else 'id mm qty')
            x = Item(ident(r['id']), ticks(r['mm'], True), count(r['qty']),
                     ticks(r['trim_mm']) if stock else 0,
                     count(r['cents'], 0, 10**10) if stock else 0)
            require(x.trim < x.length, "trim must be less than stock length")
            require(all(t.id != x.id for t in items), f'duplicate {key} ID')
            items.append(x)
        return tuple(sorted(items, key=lambda x: (-x.length, x.id)))

    parts = rows('parts')
    require(sum(p.qty for p in parts) <= 200, "more than 200 pieces")
    return Job(ident(data['job']), lo, hi, tail, ticks(data['keep_mm']), end, rows('stock'), parts)
