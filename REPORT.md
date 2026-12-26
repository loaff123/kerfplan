# Two kits on nine bars

Cutting two 350 frames together uses five purchased 3 m lengths and four rack
returns. Filling each order separately uses four 3 m and two 2 m purchases plus
the same four returns. The combined order buys 1 m less stock, but **loses
43.60 mm more** at 3.20 mm kerf. The objective ranks cash first. Keep separate
orders if the extra recoverable lengths are worth more than the 11.10 saving.
The comparison repeats the single-kit optimum twice without recycling tails
between orders. It does not measure a sequential re-planning policy.

| 36 cuts at 3.20 mm | Purchase cents | Bars | Lost mm | Returned mm |
|---|---:|---:|---:|---:|
| Combined | 13,450 | 9 | 324.80 | 1,215.20 |
| Separate | 14,560 | 10 | 281.20 | 2,258.80 |
| Best fit | 15,200 | 12 | 1,341.40 | 1,198.60 |

Each row delivers 16,980 mm. For the combined layout, 18,520 mm of stock
equals finished length plus returned length plus loss. The two 305.80 mm
tails on bars 6 and 7 reach 300.04 mm at 4.16 mm and 299.98 mm at 4.17 mm.
A change of 0.01 mm moves both below the 300 mm return threshold.

## Evidence and scope

The [Unique Prints frame table](https://uniqueprints.shop/shop/frames/voron-2-4-frame-kit-black-350mm/)
lists the five part lengths and counts. Both demand and stock are doubled here.
This is a planning scenario. Prices, stock, kerf, trim and thresholds are illustrative.
Setup time, drilling, extrusion tolerances, damage and resale value are outside the
model. No physical cuts or supplier transactions were made.

[CutList Plus Linear](https://www.cutlistplus.com/Linear) already covers offcuts,
kerf and a choice of cost or waste. The [OR-Tools bin packing example](https://developers.google.com/optimization/pack/bin_packing)
minimizes a count of fixed-capacity bins. KerfPlan addresses a narrower question.
Can a shop audit finite purchases and returned stock over a kerf interval, with
a reproducible explanation of the layout's tolerance? Vendor performance and feature exclusivity were not tested.

## Search and proof

Equal lengths are exchangeable because the input has no label-specific machining
constraints. Collapse those quantities before generating patterns, then restore the
original IDs in order. For each bar type record the maximum attainable piece count,
each individual quantity and the maximum of the sum of part lengths plus one upper
kerf per part. This last measure is additive even for flush ends. Its maximum is
taken over legal patterns, so it includes the flush exception.

For up to 256 paid quantity combinations, try purchase limits in price order,
leaving all zero-price bars available. Every feasible plan occurs under the limits
matching its actual purchases. A plan with a better or equal cash score will occur
before the first strictly more expensive limit, even if some earlier limits were
not fully used. Try all tied prices. Skip limits that cannot cover some part even
using every bar at its maximum capacity for that part. For larger catalogues, solve
once with full stock. Both paths share the same exact recursion.

Each candidate bar spends the difference between its own maximum load and its
actual load. If the difference exceeds the spare load across the entire remaining
inventory, the remaining demand cannot fit. The same argument applies to piece
count. Prefix bitsets filter quantities, counts, supply and 128 coarse load bands.
An exact integer check rejects false positives within the boundary band. No
rounding changes a cut. These bounds reduce search, without making it polynomial.

### An independent purchase bound

In tests/test_batch.py, a separate subset sum computes the greatest attainable
weight per bar. Enumerate stock counts and discard every purchase whose summed
maximum weights cannot reach the order's total weight. This relaxation can reuse
a scarce piece on multiple bars. Weighting by full length plus kerf alone gives
a weak 12,660 cent bound. Two short R2 bars could each claim the same pair of
braces. Deduct 75 mm from each brace's **accounting weight** on both sides, while
checking physical fit at full size. This fixture-specific weight was selected
after testing the weak bound. It yields 13,450 cents, achieved by the saved plan.
The solver does not use these weights.

An optional independent SciPy/HiGHS model enumerates 469 columns directly from
the two-kit JSON. Integer column multiplicities must meet all quantities and
stock limits. Successively fix minimum cents, lost ticks, bars and cuts. Limiting
columns to ceilings of at least 416 ticks remains feasible, 417 is infeasible.
This numerical cross-check agrees with the integer search. It is specific to the
fixed non-flush example and is outside the timing comparison.

## Reproduction and exceptions

Linux x86-64, AMD EPYC 9V74, CPython 3.12.14. Three fresh interpreters per
engine and input, one logical CPU, order rotated, 45 s timeout per child.
Times cover the solver including preprocessing, excluding import, I/O and replay.
Peak RSS includes the interpreter. See [raw observations](evidence/benchmark.json).
The original solver in tests/original.py is the project's own src/solver.py from
2738a06eee813b75ca14f59784d83b88f0212bbd. Both versions use 40,000 patterns,
120,000 states and 3 million steps. Steps meter different internal operations
after indexing. Compare elapsed time, not ratios of steps.

| Input | Original median ms | New median ms | New peak KiB | Best fit ms |
|---|---:|---:|---:|---:|
| 18 parts | 608.95 | 19.79 | 13,696 | 0.064 |
| 36 parts | unknown after 5,269.57 | 392.22 | 19,712 | 0.129 |
| 16 equal lengths | unknown after 106.19 | 0.16 | 13,056 | 0.033 |
| 54 parts | unknown after 5,381.78 | unknown after 4,342.58 | 46,788 | 0.215 |

For 16 distinct IDs of the same length, both successful methods cost 1,900 cents.
For 54 parts, best fit costs 22,800 cents. Neither exact search proved an optimum.
The caps apply well below the input limits. Small, easy jobs can be slower with
the new setup. The three samples characterize this host only.

Review uncovered two regressions in an early version. Short bars that could not
supply the long parts generated many cheap purchase combinations and exhausted
the state budget. The final version excludes unusable bars, checks each part
capacity and limits the number of combinations. Both cases are regression tests.
Further changes can still trade one difficult input for another.

Run from the project root with Python 3.12. Core checks need no third-party modules.
The two optional checks use the versions in dependencies/audit.lock and the browser
check expects Chromium on PATH. Use a fresh destination for screenshots.

```sh
python -B -I verify.py
python -B -I benchmark.py
python -B -I tests/milp_audit.py
python -B tests/browser.py browser-check
```

The browser check serves the explicit static file list under /kerfplan/ on loopback.
It covers Chromium 156 at 1366×900, 390×844 and 320×720, keyboard input, accessible slider names,
Chinese, reset, refresh, downloads, request errors and file parity. Viewports
simulate screen sizes. Hardware phones and assistive technologies remain untested.
Python is PSF licensed. Optional tools include NumPy and SciPy (BSD), HiGHS (MIT),
Playwright (Apache-2.0) and Chromium (BSD and component licenses). No external
packages, vendor media or fonts are bundled. No new distribution license is granted.

The [published layouts](https://loaff123.github.io/kerfplan/) were checked on
2026-12-27 AEDT against the same 11 public files, including both downloadable
CSVs. A separate HTTP client initially failed to connect over IPv6. The live
test now fetches each asset through the same Chromium session as the page.
To compare this checkout with the current deployment, run
`python -B tests/browser.py --live live-check`. A newer deployment can differ
from a historical checkout. The default browser test stays on loopback.
