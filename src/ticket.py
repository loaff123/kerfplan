"""Static, offline cut sheet and a row per piece for spreadsheets."""
import csv
from model import mm, ticks


def grouped(labels):
    line = ''
    for label in labels:
        if line and len(line)+len(label)+5 > 108:
            yield line
            line = ''
        line = line+'   |   '+label if line else label
    yield line


def export(folder, job, plan):
    lengths = {p.id: p.length for p in job.parts}
    stock = {b.id: b for b in job.stock}
    colors = ['#164d56','#236e77','#237c64','#3c5478','#665483','#89513e']
    paint = {p.id: colors[i%len(colors)] for i, p in enumerate(job.parts)}
    body = []

    def rect(x, y, w, h, fill):
        body.append(f'<rect x="{x:.3f}" y="{y}" width="{w:.3f}" height="{h}" fill="{fill}"/>')

    def label(x, y, value, size=15, ink='#183337', weight=400, align='start'):
        body.append(f'<text x="{x:.2f}" y="{y}" font-size="{size}" fill="{ink}" '
                    f'font-weight="{weight}" text-anchor="{align}">{value}</text>')

    rect(0, 0, 1080, 152, '#102f34')
    label(42, 41, 'KERFPLAN     /     LINEAR STOCK     +     MM', 14, '#83dfc4', 700)
    label(42, 94, job.name, min(36, 540/len(job.name)), '#ffffff', 700)
    label(42, 128, f'Kerf {mm(job.low)} to {mm(job.high)}    /    minimum tail {mm(job.tail)}'
          f'    /    keep from {mm(job.keep)}', 15, '#c5ddd9')
    for x, v, title in [(714, plan['cents'], 'COST (CENTS)'), (847, plan['cuts'], 'CUTS'),
                        (1038, plan['lost_mm'], 'LOSS (MM)')]:
        label(x, 58, title, 13, '#83dfc4', 700, 'end')
        label(x, 97, v, 24, '#ffffff', 700, 'end')
    label(42, 187, 'Maximum kerf shown   /   common scale   /   part numbers follow the list below each bar', 15)
    for x, color, title in [(42,'#e7a54b','Trim + kerf'), (218,'#b0e4d2','Keep'), (350,'#d3dadd','Discard')]:
        rect(x, 207, 14, 14, color)
        label(x+22, 220, title, 14)
    label(1038, 220, 'Tail range in mm', 14, '#49676a', 400, 'end')
    scale = 996/max(stock[r['stock']].length for r in plan['bars'])
    y = 244
    with (folder/'pieces.csv').open('w', encoding='utf-8', newline='') as f:
        writer = csv.writer(f, lineterminator='\n')
        writer.writerow(['job','bar','stock','piece_no','part','length_mm','separation',
                         'remaining_min_mm','remaining_max_mm'])
        for idx, row in enumerate(plan['bars'], 1):
            b = stock[row['stock']]
            rect(42, y, 996, 1, '#c8d2d2')
            stock_label = f'{idx:02d}   /   {b.id}    {mm(b.length)} mm'
            label(42, y+31, stock_label, min(19, 470/len(stock_label)), weight=700)
            label(530, y+31, f'Trim {mm(b.trim)}   /   {row["cuts"]} cuts', 15, align='middle')
            status = 'KEEP' if row['keep'] else 'NO RETURN'
            label(1038, y+31, f'{status}   {row["tail_min_mm"]} - {row["tail_max_mm"]}',
                  15, '#186952' if row['keep'] else '#51656b', 700, 'end')
            rect(42, y+48, b.length*scale, 42, '#e7a54b')
            used = b.trim
            labels = []
            for i, key in enumerate(row['pieces'], 1):
                width = lengths[key]*scale
                x = 42 + used*scale
                rect(x, y+48, width, 42, paint[key])
                if width > 36:
                    label(x+width/2, y+75, i, 16, '#ffffff', 700, 'middle')
                saw = i <= row['cuts']
                used += lengths[key] + job.high*saw
                low = b.length-used
                high = low + min(i, row['cuts'])*(job.high-job.low)
                writer.writerow([job.name,idx,b.id,i,key,mm(lengths[key]),'cut' if saw else 'factory',
                                 mm(low),mm(high)])
                dim = mm(lengths[key]).rstrip('0').rstrip('.')
                labels.append(f'{i}. {key} {dim}')
            rect(42+used*scale, y+48, ticks(row['tail_min_mm'])*scale, 42,
                 '#b0e4d2' if row['keep'] else '#d3dadd')
            y += 117
            for line in grouped(labels):
                label(42, y, line, min(14, 990/len(line)))
                y += 22
            y += 12
    rect(0, y, 1080, 60, '#e5eeeb')
    label(42, y+36, 'Planning sheet only. Check actual stock, allowances and machine limits before use.', 15)
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="1080" height="{y+60}" '
           f'viewBox="0 0 1080 {y+60}" font-family="DejaVu Sans,Arial,sans-serif">\n'
           f'<rect width="1080" height="{y+60}" fill="#fafbf8"/>\n'+'\n'.join(body)+'\n</svg>\n')
    (folder/'sheet.svg').write_text(svg, encoding='utf8', newline='\n')
