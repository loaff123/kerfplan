# KerfPlan verification criteria

Baseline: sort by descending length, use the tightest feasible opened bar first, otherwise
open the lowest price feasible bar, breaking ties by shortest tail. Same conservative rules.
Also compare with solving at the lower kerf alone, then checking it at the upper bound.

Acceptance gates
1. CLI on a real published 18-piece frame list with illustrative finite rack, prices and trims.
   All labels, lengths, counts, inventory and worst-case tails independently replay correctly.
   At least one fixture strictly cheaper than best fit. Report ties and slower runs.
2. Exact lexicographic optimum (purchase cents, lost hundredths of mm at maximum kerf,
   opened bars, cuts) matches independent piece-to-bar enumeration on >=200 seeded small jobs,
   including infeasible and exact-end cases. Never claim optimality on budget exhaustion.
3. Reject at least one intentionally corrupted plan via the actual CLI. Reject a nominal plan
   that fails at upper kerf. Test trim, tiny tails, exact fits, decimal precision, zero kerf,
   identical lengths with different IDs, malformed jobs and unavailable stock.
4. Standard-library-only CPU run. Extract release to a clean directory, repeat validation, compare
   deterministic plan and ticket bytes, inspect the included file list. Keep timings separate.

## Secondary refinement after observing the first frame run

The first optimum left only 0.80 mm beyond the required minimum on a six-cut bar.
Among ties on all four frozen objectives, prefer the largest common kerf ceiling that
preserves both minimum tails and all flagged returns (integer ticks, factory-end mode
excluded). Check this fifth component with the exhaustive oracle and retain the original
frame plan to quantify the difference. The ceiling describes layout tolerance, not a
recommended process setting.

## Repeat orders · upgrade gates fixed before implementation

Run the same job through 2738a06 and the new solver on a single CPU, three runs each,
same default 40,000 patterns / 120,000 states / 3,000,000 steps, 45 seconds per solve.
Report median time including preprocessing, plus peak process RSS separately.
- Preserve the original frame plan, CSV and drawing byte for byte. Reduce its median
  exact solve time. Best fit remains the speed and feasibility baseline.
- Finish two kits (double every part and stock count) and 16 distinct labels of
  100 mm on one untrimmed 2 m bar within caps. Audit all labels and material.
  Report a larger three-kit stress test even if it fails. No time ratio on unknowns.
- Repeat the original oracle and compare all five objectives or infeasibility on
  at least 1,000 further seeded small jobs. Reject altered labels and sums, prove
  the doubled cash floor independently and verify CLI exit 4 on a budget failure.
- Check clean offline extraction, replay both viewports under /kerfplan/, keyboard,
  language, console and downloaded data. No machine or actual purchase claims.
