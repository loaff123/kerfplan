"""Build the serialized dispatch plan."""
from model import mm
from solver import price


def build(job, layout):
    bars = []
    cost = loss = cuts = 0
    for s, ids in layout:
        bar = job.stock[s]
        parts = [job.parts[i] for i in ids]
        used = sum(p.length for p in parts)
        c, w, _, k, _ = price(job, bar, used, len(parts))
        cost += c
        loss += w
        cuts += k
        room = bar.length-bar.trim-used
        left = room-k*job.high
        bars.append(dict(stock=bar.id, pieces=[p.id for p in parts], cuts=k,
                         tail_min_mm=mm(left), tail_max_mm=mm(room-k*job.low),
                         keep=bool(left and left >= job.keep)))
    return dict(job=job.name, bars=bars, cents=cost, lost_mm=mm(loss), cuts=cuts)
