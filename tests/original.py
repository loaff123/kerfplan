"""Bounded pattern enumeration, then exact covering DP on demand and supply."""
from collections import Counter
from functools import lru_cache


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
    stat = Counter(steps=0, states=0, patterns=0)
    buckets = [[] for _ in job.parts]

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
            buckets[first].append((s, counts, value))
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
    supply = tuple(b.qty for b in job.stock)
    choices = {}

    @lru_cache(maxsize=512)
    def feasible(need):
        # Many different supply histories share the same demand vector.
        first = next(i for i, q in enumerate(need) if q)
        mask = 0
        for ix, (_, counts, _) in enumerate(buckets[first]):
            meter('steps', steps)
            if all(a <= b for a, b in zip(counts, need)):
                mask |= 1 << ix
        return first, mask

    @lru_cache(maxsize=None)
    def best(need, have):
        meter('states', states)
        if not any(need):
            return (0, 0, 0, 0, -10**12)
        if sum(q*p.length for q, p in zip(need, job.parts)) > sum(
                q*(b.length-b.trim) for q, b in zip(have, job.stock)):
            return None
        first, mask = feasible(need)
        result = None
        while mask:
            meter('steps', steps)
            bit = mask & -mask
            mask -= bit
            s, counts, value = buckets[first][bit.bit_length()-1]
            if not have[s] or (result is not None and value[0] > result[0]):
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
        opt = best(demand, supply)
        if opt is None:
            return None, dict(stat)
        answer = []
        while any(demand):
            s, pattern, demand, supply = choices[demand, supply]
            answer.append((s, tuple(i for i, q in enumerate(pattern) for _ in range(q))))
        return answer, dict(stat)
    finally:
        feasible.cache_clear()
        best.cache_clear()
        choices.clear()
