"""Bounded pattern enumeration, then exact covering DP on demand and supply."""
from collections import Counter
from functools import lru_cache
from itertools import accumulate, product
from dataclasses import replace
from math import prod
from operator import or_


class Budget(Exception):
    pass


def price(job, bar, length, n):
    room = bar.length - bar.trim - length
    if job.end and room == (n-1)*job.high:
        cuts, left = n-1, 0
    else:
        cuts, left = n, room - n*job.high
        if left < job.tail:
            return None
    loss = bar.trim + cuts*job.high + (left if left < job.keep else 0)
    # Lower scores win. A smaller negative ceiling means more kerf tolerance.
    floor = max(job.tail, max(1, job.keep) if left >= job.keep and left else 0)
    ceiling = job.high if job.end else (room-floor)//cuts
    return bar.price, loss, 1, cuts, -ceiling


def baseline(job):
    """Best fit decreasing with cheapest feasible opening."""
    opened = []
    avail = [b.qty for b in job.stock]
    for i, p in enumerate(job.parts):
        for _ in range(p.qty):
            candidates = []
            for j, (s, pieces, used) in enumerate(opened):
                b = job.stock[s]
                val = price(job, b, used+p.length, len(pieces)+1)
                if val is not None:
                    candidates.append((b.length-b.trim-used-p.length-val[3]*job.high, j))
            if candidates:
                _, j = min(candidates)
                opened[j][1].append(i)
                opened[j][2] += p.length
                continue
            for s, b in enumerate(job.stock):
                val = price(job, b, p.length, 1)
                if avail[s] and val is not None:
                    candidates.append((b.price, b.length-b.trim-p.length-val[3]*job.high, s))
            if not candidates:
                return None
            s = min(candidates)[2]
            avail[s] -= 1
            opened.append([s, [i], p.length])
    return [(s, tuple(ids)) for s, ids, _ in opened]


def solve(job, *, steps=3_000_000, states=120_000, patterns=40_000):
    """A solution is a list of (stock index, tuple of part indices), or None."""
    # Equal lengths have identical physical constraints. Restore labels only
    # after optimization, in the original order, including repeated IDs.
    groups = {}
    for i, part in enumerate(job.parts):
        groups.setdefault(part.length, []).extend([i] * part.qty)
    labels = tuple(iter(ids) for ids in groups.values())
    job = replace(job, parts=tuple(replace(job.parts[ids[0]], qty=len(ids))
                                   for ids in groups.values()))
    stat = Counter(steps=0, states=0, patterns=0)
    buckets = [[] for _ in job.parts]

    # Upper bounds per physical bar, from patterns that can actually be made.
    capacity = [0] * len(job.stock)
    piece_cap = [0] * len(job.stock)
    item_caps = [[0] * len(job.stock) for _ in job.parts]

    def meter(key, cap):
        stat[key] += 1
        if stat[key] > cap:
            raise Budget(f"{key} limit {cap} exceeded; optimality unknown")

    def generate(s, bar, pos, counts, length, n):
        meter('steps', steps)
        if pos == len(job.parts):
            if not n:
                return
            value = price(job, bar, length, n)
            if value is None:
                return
            meter('patterns', patterns)
            # Buckets are keyed by the longest part present (ties broken by ID).
            first = next(i for i, q in enumerate(counts) if q)
            load = length + n * job.high
            capacity[s] = max(capacity[s], load)
            piece_cap[s] = max(piece_cap[s], n)
            for row, q in zip(item_caps, counts):
                row[s] = max(row[s], q)
            buckets[first].append((s, counts, value, load, n))
            return
        part = job.parts[pos]
        extra = job.high if job.end else -job.tail
        room = bar.length - bar.trim - length - n*job.high + extra
        max_q = min(part.qty, room // (part.length+job.high))
        for q in range(max_q, -1, -1):
            generate(s, bar, pos+1, counts+(q,), length+q*part.length, n+q)

    for s, bar in enumerate(job.stock):
        generate(s, bar, 0, (), 0, 0)
    demand = tuple(p.qty for p in job.parts)
    # Unusable bars must not multiply the number of purchase combinations.
    supply = tuple(b.qty if piece_cap[i] else 0 for i, b in enumerate(job.stock))
    choices = {}

    def baskets():
        # Every plan occurs in the basket matching its paid bars. Free bars
        # remain optional. Large catalogues fall back to one unrestricted DP.
        limits = [range(q+1) if b.price else (q,) for q, b in zip(supply, job.stock)]
        if prod(map(len, limits)) > 256:
            yield 0, supply
            return
        ordered = []
        for have in product(*limits):
            meter('steps', steps)
            # Short bars may cover total length but cannot supply long pieces.
            if any(sum(q*c for q, c in zip(have, row)) < required
                   for row, required in zip(item_caps, demand)):
                continue
            cost = sum(q*b.price for q, b in zip(have, job.stock))
            ordered.append((cost, have))
        yield from sorted(ordered)

    # Each bit refers to a pattern in the original tie-breaking order.
    # Prefix unions answer "at most k" queries without scanning a bucket.
    indexes = []
    width = max(capacity) // 128 + 1
    for bucket in buckets:
        by_qty = [[0] * (q+1) for q in demand]
        by_spare = [0] * (max(piece_cap)+1)
        by_stock = [0] * len(supply)
        # Coarse load index bounds memory even with many distinct lengths.
        # Exact slack is still checked for every survivor in the last bin.
        by_slack = [0] * (max(capacity) // width + 1)
        for ix, (s, counts, _, load, n) in enumerate(bucket):
            meter('steps', steps)
            bit = 1 << ix
            for row, q in zip(by_qty, counts):
                row[q] |= bit
            by_stock[s] |= bit
            by_slack[(capacity[s]-load)//width] |= bit
            by_spare[piece_cap[s]-n] |= bit
        indexes.append(([list(accumulate(row, or_)) for row in by_qty],
                        list(accumulate(by_spare, or_)), by_stock,
                        list(accumulate(by_slack, or_))))

    @lru_cache(maxsize=4096)
    def available(have):
        return (sum(q*c for q, c in zip(have, capacity)),
                sum(q*c for q, c in zip(have, piece_cap)))

    @lru_cache(maxsize=None)
    def best(need, have):
        meter('states', states)
        if not any(need):
            return (0, 0, 0, 0, -10**12)
        space, count = available(have)
        spare = count - sum(need)
        slack = space - sum(q*(p.length+job.high) for q, p in zip(need, job.parts))
        if spare < 0 or slack < 0:
            return None
        first = next(i for i, q in enumerate(need) if q)
        by_qty, by_spare, by_stock, by_slack = indexes[first]
        mask = by_spare[min(spare, len(by_spare)-1)]
        mask &= by_slack[min(slack//width, len(by_slack)-1)]
        for row, q in zip(by_qty, need):
            mask &= row[q]
        for bits, q in zip(by_stock, have):
            if not q:
                mask &= ~bits
        result = None
        while mask:
            meter('steps', steps)
            bit = mask & -mask
            mask -= bit
            s, counts, value, load, _ = buckets[first][bit.bit_length()-1]
            if result is not None and value[0] > result[0]:
                continue
            # Choosing this pattern spends the difference between the bar's
            # maximum possible load and its actual load. Neither bound can go
            # negative, even for flush ends (load counts one kerf per piece).
            if capacity[s] - load > slack:
                continue
            remain = tuple(b-a for a, b in zip(counts, need))
            stock = have[:s] + (have[s]-1,) + have[s+1:]
            sub = best(remain, stock)
            if sub is None:
                continue
            candidate = (value[0]+sub[0], value[1]+sub[1], value[2]+sub[2],
                         value[3]+sub[3], max(value[4], sub[4]))
            if result is None or candidate < result:
                result = candidate
                choices[need, have] = s, counts, remain, stock
        return result

    try:
        opt = None
        for cost, have in baskets():
            if opt is not None and cost > opt[0]:
                break
            score = best(demand, have)
            if score is not None and (opt is None or score < opt):
                opt, selected = score, have
        if opt is None:
            return None, dict(stat)
        supply = selected
        answer = []
        while any(demand):
            s, pattern, demand, supply = choices[demand, supply]
            answer.append((s, tuple(next(labels[i]) for i, q in enumerate(pattern) for _ in range(q))))
        return answer, dict(stat)
    finally:
        available.cache_clear()
        best.cache_clear()
        choices.clear()
