"""Offline linear stock optimizer."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent/'src'))
from model import parse, read, mm
from solver import solve, baseline, Budget
from audit import check, ceiling
from plan import build
from ticket import export


def summary(plan):
    n = len(plan['bars'])
    return (f"{plan['cents']} cents | {n} {'bar' if n == 1 else 'bars'} | "
            f"{plan['cuts']} cuts | {plan['lost_mm']} mm lost")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    cmds = parser.add_subparsers(dest='action', required=True)
    run = cmds.add_parser('solve', help='find exact plan and compare best fit')
    run.add_argument('job')
    run.add_argument('--out', type=Path, help='new directory for plan, sheet and CSV')
    audit = cmds.add_parser('check', help='replay an existing plan against a job')
    audit.add_argument('job')
    audit.add_argument('plan')
    args = parser.parse_args()
    job = parse(read(args.job))
    if args.action == 'check':
        check(job, read(args.plan))
        print('PASS | feasible and totals verified (optimality not checked)')
        return 0
    naive = baseline(job)
    if naive:
        ref = build(job, naive)
        check(job, ref)
        print('Best fit | '+summary(ref))
    else:
        print('Best fit | no placement found')
    layout, _ = solve(job)
    if layout is None:
        print('INFEASIBLE | no complete allocation under these constraints')
        return 3
    plan = build(job, layout)
    check(job, plan)
    print('Optimal  | '+summary(plan))
    if naive:
        print(f"Saved    | {ref['cents']-plan['cents']} cents")
    for j, row in enumerate(plan['bars'], 1):
        print(f"{j:02d}  {row['stock']}  {' + '.join(row['pieces'])}  | "
              f"tail {row['tail_min_mm']}..{row['tail_max_mm']} mm"
              + ('  KEEP' if row['keep'] else ''))
    if not job.end:
        limit, bar = ceiling(job, plan)
        print(f'Kerf ceiling preserving tails and returns | {mm(limit)} mm (bar {bar})')
    if args.out:
        args.out.mkdir(parents=True, exist_ok=False)
        export(args.out, job, plan)
        (args.out/'plan.json').write_text(json.dumps(plan, indent=2)+'\n', encoding='utf8', newline='\n')
    return 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except Budget as err:
        print('UNKNOWN |', err, file=sys.stderr)
        sys.exit(4)
    except (OSError, ValueError, RecursionError) as err:
        print('ERROR |', err, file=sys.stderr)
        sys.exit(2)
