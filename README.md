# KerfPlan • offline linear stock planning

[Compare one kit and two kits](https://loaff123.github.io/kerfplan/) · [在线对比单套与双套排料](https://loaff123.github.io/kerfplan/)

A small fabrication shop or maker with a rack of short returns and a choice of stock
lengths needs a purchase list that still fits when the saw takes a slightly wider cut.
KerfPlan optimizes a **single interchangeable profile**. It gives you one row per piece,
a printable scale drawing and an independently replayable JSON plan. No network, package
installation, GPU, account or machine connection is involved.

## Run in the extracted KerfPlan directory

Use CPython 3.12.14 (tested on Linux). On Windows, replace python with py -3.12 if needed.

```console
python kerfplan.py solve examples/frame.json --out my-cut
python kerfplan.py check examples/frame.json my-cut/plan.json
python -B -I verify.py
```

Use a fresh output directory each time, or omit --out for a read-only terminal run.
Open my-cut/sheet.svg to print at fit-to-page. The common scale lets you compare bars.
Use pieces.csv for exact numbers. It lists the remaining length **after** each separation.
Plan output is for review, never direct machine control. A saved example is in results/frame.

```text
Best fit | 7600 cents | 6 bars | 18 cuts | 654.60 mm lost
Optimal  | 7280 cents | 5 bars | 18 cuts | 140.60 mm lost
Saved    | 320 cents
```

Buy two S3 bars and one S2. Draw one R1 and one R2 from the rack. At 3.20 mm kerf,
three offcuts of at least 305.80, 521.80 and 301.80 mm can return to inventory.
Stock balance in mm: 9,760 = 8,490 finished + 1,129.40 returned + 140.60 lost.
Loss includes trims, kerfs and non-returnable tails. Valuing returns as stock makes
this distinct from simply adding all leftover lengths.

## Should two orders share stock?

Run `python kerfplan.py solve examples/frame2.json` or select **2 kits** in
the [layout explorer](https://loaff123.github.io/kerfplan/). With the same
36 pieces and double the original inventory, combining the cuts costs 13,450
cents. Repeating the optimized single order twice costs 14,560. The cheaper
plan loses 324.80 mm at maximum kerf, 43.60 mm more than separate orders.
Best fit uses 12 bars and costs 15,200 cents.

The original solver reached its step limit here. The new search finished in
392 ms on one test CPU. [Measurements and the purchase bound](REPORT.md)
include the 54-piece counterexample where both versions still stop early.
The [CSV](evidence/frame2/pieces.csv) and [drawing](evidence/frame2/sheet.svg)
are ready to inspect. The browser replays saved plans and recomputes tails.
It does not solve arbitrary inputs.

## Edit a job

Copy examples/frame.json. Use whole mm as JSON integers or decimal strings such as
"2.85". All arithmetic uses integer 0.01 mm ticks. No implicit rounding. Use a
different job ID after revisions. Each ID starts with an ASCII letter or digit and
is 1–20 letters/digits/hyphens/underscores. IDs within each list must be unique.

- stock entries contain nominal mm, total trim_mm at the leading end **including**
  any prep kerf, available qty and incremental cents per whole bar. Use zero for
  owned stock if keeping it has no opportunity cost. Prices are in one currency.
- parts entries specify id, mm and exact qty. Add your own machining allowance
  before planning. The algorithm neither shortens parts nor splices material.
- kerf_mm bounds each separation independently. The minimum residual min_tail_mm
  must survive every cut. keep_mm is the minimum reusable tail. Only positive
  lengths guaranteed at the widest kerf count as returns.
- With allow_factory_end false every part needs a full separation kerf, even if
  the last kerf uses up the tail. With true, only fixed kerf and zero minimum tail
  are accepted. A flush final piece then needs no last cut. A partial kerf outside
  the end is disallowed. Prep cuts are counted in trim only.
- Exit codes are 0 for success, 2 for errors or invalid plans, 3 for proven
  infeasibility and 4 for search budget exhaustion. An unknown result has no
  optimality claim. check certifies feasibility and totals against the supplied
  job, not provenance or optimality. Run solve again for optimization.

## Why the search works

For n pieces on a bar, subtract trim, part lengths and n maximum kerfs. The remaining
length decreases monotonically with every kerf, so two endpoint replays bound all
combinations. The fixed flush exception uses n−1 kerfs. Enumerate feasible per-stock
count vectors once. The state is a pair of remaining part and stock count tuples.
Every cover contains a bar holding the first outstanding part. Move that bar first
and recurse on the reduced state. This omits permutations without losing a cover.
Memoization shares subproblems. Prefix bitsets filter patterns by demand, supply and remaining capacity.
Equal lengths share one count until the final labels are restored. For small
catalogues the solver tries paid quantities in price order. It checks every
tie at the best price. See REPORT.md for the pruning argument.

Minimize purchase cents, then irrecoverable loss at upper kerf, then bar count,
then cuts. Among ties maximize the common kerf ceiling preserving all required tails
and tagged returns. The first four scores add, the ceiling takes the minimum over
bars. Both operations preserve the ordering of suffix solutions. In factory-end mode
the ceiling is disabled. A reported ceiling is a tolerance calculation on this
layout, **not** a recommended setting. Re-solve to change the kerf interval.

## Evidence and limits

The [published 350 frame list](https://uniqueprints.shop/shop/frames/voron-2-4-frame-kit-black-350mm/)
supplies five length/count pairs only (530×4, 470×10, 450×2, 430×1, 340×1 mm).
Labels are local. Stock, price, trim, thresholds and kerfs are illustrative. No
supplier quote, machining, drilling, tapping, assembly or production test is implied.
This is a length-planning trial. Reviewed 2026-12-26. See ACCEPTANCE.md for references
and the baseline specified before implementation. No vendor solver was benchmarked.

| Fixture | Best fit → exact, cents | Observation |
|---|---:|---|
| frame | 7600 → 7280 | 265 patterns, 802 states. First tied layout tolerated 3.33 mm, final 4.16 mm. |
| trap | 6000 → 4000 | Greedy opens a third bar. Two suffice. |
| threshold | 1250 → 1250 | No cash gain. Lower-kerf-only plan costs zero but leaves 9.60 mm against 10 required. |

Frame solver median 19.39 ms over three runs vs 0.0361 ms for 31 best-fit runs,
excluding I/O. These are single-host observations, not a universal speed ratio.
The reference heuristic puts the longest remaining piece into the tightest open
bar and otherwise opens the lowest-price feasible bar. Its speed is valuable.

verify.py runs 22 tests, CLI exports, corrupted and infeasible cases and 1,600 seeded
tiny jobs (seed 739162). A separate oracle enumerates assignments of individual pieces
to physical bars. All five criteria and infeasibility matched. In the original 400 cases, of 206 feasible jobs,
175 tied, 22 improved secondary criteria, eight cost less and one defeated greedy
placement. The remaining 194 were infeasible. These distributions are synthetic.
results/outcomes.json stores scores as [cents, lost ticks, bars, cuts].
results/witnesses.json records representative internal jobs in ticks. To inspect
negative controls, expect exit 2 from each of these commands.

```console
python kerfplan.py check examples/frame.json results/corrupted.json
python kerfplan.py check examples/threshold.json results/nominal-only.json
```

At most 16 part types, 16 stock types, 200 pieces total and 200 bars per type.
Search is exponential. Internal limits are 40,000 patterns, 120,000 states and
3 million metered steps. Limits may be hit well below input caps. No kerf calibration,
stock undersize distribution, machine geometry, defects, bevels, batch cutting, labor
costs or physical safety checks. Large sheets may require zoom. Check actual material
and equipment constraints independently. The original suite passed on Windows with CPython 3.11.9. This update was tested on Linux only.

All project code and diagrams are original. The CLI and core checks use only the Python standard library (PSF
license, not bundled). No third-party code, fonts, credentials or shop records
are packaged. The application reads the named local files and creates new outputs.
Run `python -B release.py` to build the offline archive. For the interactive comparison, serve the project root with `python -m http.server 8000 --bind 127.0.0.1` and open http://127.0.0.1:8000/. It replays saved layouts for one or two kits and recalculates the tails at a chosen kerf. Use the CLI to optimize a new order.

---

# KerfPlan • 离线一维下料规划

适合有短余料、能采购多种长度型材的小车间和创客。输入同一截面、同一材质的订单，
程序会优先降低采购成本，然后减少不可回收损耗、用料根数和切数。四项相同时，优先保留
更大的锯缝变化空间。输出逐件 CSV、可打印的 SVG 比例图和供独立复核的 JSON。

## 快速运行

解压后进入 KerfPlan 目录，使用 Python 3.12。Windows 可将 python 换为 py -3.12。

```console
python kerfplan.py solve examples/frame.json --out my-cut
python kerfplan.py check examples/frame.json my-cut/plan.json
python -B -I verify.py
```

每次指定新的输出目录，省略 --out 可只看终端。打开 sheet.svg 查看排料图，
按 pieces.csv 核对每次切割后剩余长度。check 逐件复核可行性和总数。
要验证最优性需重新运行 solve。全部离线，普通 CPU 可用。

## 两套订单一起切，值得吗？

运行 `python kerfplan.py solve examples/frame2.json`，或在[网页](https://loaff123.github.io/kerfplan/)选择“两套”。
把订单和库存都翻倍，共 36 件。合并排料需 9 根，采购 13,450 分。分开优化两次需 10 根，
采购 14,560 分。合并省下 1,110 分，但在 3.20 毫米锯缝下多损耗 43.60 毫米。
这里假设分开排料时不跨订单调拨新产生的余料。贪心方案需 12 根，采购 15,200 分。

同长零件合并搜索，求解后按原编号还原。小规模库存组合按采购成本从低到高验证，
用每根料最多可容纳的件数和长度排除不可能的组合。原版在双套订单上耗尽步数，
新版在同一台机器上的求解中位数约 392 毫秒。三套共 54 件时两个版本仍超限，
不能断言最优。详见[验证报告](REPORT.md)、[双套清单](evidence/frame2/pieces.csv)及[排料图](evidence/frame2/sheet.svg)。

## 换成自己的订单

复制 examples/frame.json 并修改。整数直接写毫米，小数加双引号，最多两位。
编号用英文字母或数字开头，可含短横线和下划线，最长 20 个字符。修改后换一个订单编号。

- stock 填原料编号 id、总长 mm、含预处理锯缝的总修边量 trim_mm、库存 qty 和每根增量成本 cents。
  若库存余料无需额外付款，可填 0。parts 填零件编号、下料长度及数量，提前计入加工余量。
- kerf_mm 填锯缝上下界。按最大锯缝扣除后，尾料至少要有 min_tail_mm。
  达到 keep_mm 且长度为正的余料才计入回库。不可回收损耗包括修边、锯缝和不能回库的短尾料。
- 默认每件扣一次完整锯缝。只有固定锯缝且最短尾料为 0 时才允许开启 allow_factory_end，
  此时末件正好用到原料端面可以少切一次。锯缝上限用于判断方案余量，不能用作设备设定值。

## 实测与限制

公开框架规格共 18 件。库存、价格、阈值和锯缝均为演示假设。贪心用 6 根、花 7600 分，
精确方案用 5 根、花 7280 分，其中购买 2 根 S3 和 1 根 S2，另用两根库存。
最大锯缝下不可回收损耗由 654.60 降至 140.60 毫米。对比原先四项打平的方案，
保住最短尾料及三段回库余料的锯缝上限从 3.33 升至 4.16 毫米。

单套精确算法用时中位数约 19 毫秒，贪心约 0.04 毫秒。1,600 个随机小订单均与逐件穷举一致，原有 400 例
其中 194 个无解。206 个可行订单中，175 个打平，22 个只改善次要指标，8 个更便宜，
另有 1 个贪心排不出。另测了篡改清单和只按最小锯缝排料的失败案例。

最多各 16 种原料和零件，共 200 件。组合较多时可能提前达到计算上限。退出码 2 是输入或
复核错误，3 是确认无解，4 是预算耗尽、最优性未知。仅支持直切，不含孔位、攻丝、斜切、
夹具几何、材料缺陷及人工成本。原版在 Windows 上用 Python 3.11.9 复核过，本次升级只在 Linux 验证，未上机试切。投产前须自行核实
实物尺寸和设备条件。运行 `python -B release.py` 可生成离线压缩包。在仓库根目录启动 `python -m http.server 8000 --bind 127.0.0.1` 后，打开 http://127.0.0.1:8000/ 可交互对比单套和双套订单的排料。新订单请使用命令行求解。
