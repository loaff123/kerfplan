"""Physical replay. No solver, serializer or pattern generator imports."""
from collections import Counter
from model import fields, require, mm, ident, count


def check(job, plan):
    fields(plan, 'job bars cents lost_mm cuts')
    require(plan['job'] == job.name, 'job ID mismatch')
    stock = {b.id: b for b in job.stock}
    avail = Counter({b.id: b.qty for b in job.stock})
    lengths = {p.id: p.length for p in job.parts}
    orders = Counter({p.id: p.qty for p in job.parts})
    bars = plan['bars']
    require(type(bars) is list and 1 <= len(bars) <= 200, 'invalid number of bars')
    cost = cuts = loss = 0
    for number, row in enumerate(bars, 1):
        prefix = f'bar {number}: '
        fields(row, 'stock pieces cuts tail_min_mm tail_max_mm keep')
        key = ident(row['stock'])
        require(avail[key] > 0, prefix+'unavailable stock')
        avail[key] -= 1
        b = stock[key]
        cost += b.price
        pieces = row['pieces']
        require(type(pieces) is list and 1 <= len(pieces) <= 200, prefix+'invalid piece list')
        k = count(row['cuts'], 0)
        factory = k == len(pieces)-1
        require(k == len(pieces) or (factory and job.end), prefix+'invalid cut count')
        for part in pieces:
            require(orders[ident(part)] > 0, prefix+'extra or unknown part')
            orders[part] -= 1
        ends = []
        for width in (job.high, job.low):
            left = b.length-b.trim
            for pos, part in enumerate(pieces):
                left -= lengths[part]
                if pos < k:
                    left -= width
                require(left >= 0, prefix+'stock overrun at '+mm(width)+' mm kerf')
            require(not factory or left == 0, prefix+'uncut end not flush')
            require(left >= job.tail, prefix+'residual below minimum at '+mm(width)+' mm kerf')
            ends.append(left)
        require([row['tail_min_mm'], row['tail_max_mm']] == list(map(mm, ends)),
                prefix+'incorrect tail interval')
        keep = bool(ends[0] and ends[0] >= job.keep)
        require(row['keep'] is keep, prefix+'incorrect recovery flag')
        loss += b.length-sum(lengths[p] for p in pieces)-(ends[0] if keep else 0)
        cuts += k
    require(not any(orders.values()), 'missing requested parts')
    require(type(plan['cents']) is int and plan['cents'] == cost, 'incorrect price')
    require(type(plan['cuts']) is int and plan['cuts'] == cuts, 'incorrect cut total')
    require(plan['lost_mm'] == mm(loss), 'incorrect material loss')
    return cost, loss, len(bars), cuts


def ceiling(job, plan):
    """Call on a checked plan. Return a limiting kerf in ticks and a 1-based bar."""
    if job.end:
        return job.high, None
    from model import ticks
    limits = []
    for i, row in enumerate(plan['bars'], 1):
        floor = max(job.tail, max(1, job.keep) if row['keep'] else 0)
        margin = ticks(row['tail_min_mm']) - floor
        limits.append((job.high + margin // row['cuts'], i))
    return min(limits)
