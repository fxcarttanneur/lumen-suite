# What the six modules change in a composite insurer's close

This page gathers, for an insurer that writes both life and P&C business, the close figures that six Lumen modules document for themselves. The seventh, [Lumen-PAA](https://fx-cart-tanneur.gitbook.io/fx-cart-tanneur-docs/lumen-paa), has no such figures yet. It adds no new figure: every number below is quoted from the module it names, with a link to the page that derives it.

Two kinds of number are kept apart, as in every module:

* **Measured** figures are run times of the code on the synthetic books, taken by each module's own benchmark.
* **Estimates** and **targets** describe a typical manual close and what the approach is designed to change. No real close was observed to produce them. Each module keeps its assumptions in one place, so you can replace them with your own figures and re-run.

## Headline KPIs

| KPI | Today (manual) | With the Lumen modules | Change | Kind | Source |
| :-- | :-- | :-- | :-- | :-- | :-- |
| Life CFO sign-off | WD13 | WD7 | **6 working days earlier (-46%)** | estimate | [Lumen-AoM, chapter 5](https://fx-cart-tanneur.gitbook.io/fx-cart-tanneur-docs/lumen-aom/reference/05-close-acceleration) |
| Analyst hours per quarterly CSM close | 54 h (range 32 to 88) | 7 h | **-47 h per close (-87%)**, 188 h a year, about CHF 22,600 a year per entity | estimate | [Lumen-CSM white paper, section 4.2](https://fx-cart-tanneur.gitbook.io/fx-cart-tanneur-docs/lumen-csm/results-and-paper/white_paper) |
| Life AoM waterfall assembly | 4.5 working days | under 2 hours | **about 4 working days** | estimate | [Lumen-AoM, section 5.2](https://fx-cart-tanneur.gitbook.io/fx-cart-tanneur-docs/lumen-aom/reference/05-close-acceleration) |
| Variance drill-down and audit queries | 2 working days | real time | **2 working days** | estimate | [Lumen-AoM, section 5.2](https://fx-cart-tanneur.gitbook.io/fx-cart-tanneur-docs/lumen-aom/reference/05-close-acceleration) |
| Team time, data preparation : analysis | 80% : 20% | 15% : 85% | **analysis share x4** | estimate | [Lumen-AoM, section 5.2](https://fx-cart-tanneur.gitbook.io/fx-cart-tanneur-docs/lumen-aom/reference/05-close-acceleration) |
| Life sign-off on the statutory and IFRS 17 results together | WD12 | WD8 | **4 working days** | estimate | [Lumen-Life-Bridge, chapter 5](https://fx-cart-tanneur.gitbook.io/fx-cart-tanneur-docs/lumen-life-bridge/reference/05-close-acceleration) |
| P&C gross Combined Ratio walk (Local GAAP to IFRS 17) | 3 to 5 days after the figures are final | produced by the close run; about 3 days for the whole dual-ledger close | **walk no longer rebuilt afterwards** | target | [Lumen-PC-Bridge, chapter 5](https://fx-cart-tanneur.gitbook.io/fx-cart-tanneur-docs/lumen-pc-bridge/reference/05-close-acceleration-dag) |
| P&C ceded (reinsurance) close | 2 to 3 more days after the gross lock | runs in the same pass as the gross close | **2 to 3 days off the critical path** | target | [Lumen-RI, chapter 5](https://fx-cart-tanneur.gitbook.io/fx-cart-tanneur-docs/lumen-ri/reference/05-close-acceleration-dag) |
| Expense attribution (IFRS 17.B65-B66) | monthly, in linked spreadsheets | closed by CI on WD3, reviewed WD3 to WD4 | **review, not rebuild** | target | [Lumen-17, operations](https://github.com/fxcarttanneur/lumen-17-ifrs17-expenses/blob/main/docs/operations.md) |

Read together, for a composite insurer: the life sign-off moves from about WD13 to WD7, and on the P&C side the gross walk and the ceded close, today 3 to 5 and 2 to 3 days of serial work after the figures are final, become part of one close run, towards a 3-day P&C close. The days that remain go to judgement: assumptions, review of the flagged movements, approval of the commentary and sign-off.

## Machine time (measured)

| Module | What runs | Measured time | Source |
| :-- | :-- | :-- | :-- |
| Lumen-17 | a full year of monthly expense closes | about 4 s | [README](https://github.com/fxcarttanneur/lumen-17-ifrs17-expenses#readme) |
| Lumen-CSM | one quarterly close, 27 groups, extracts to locked pack | 0.51 to 0.53 s (year: 2.08 s) | [white paper, section 4.1](https://fx-cart-tanneur.gitbook.io/fx-cart-tanneur-docs/lumen-csm/results-and-paper/white_paper) |
| Lumen-AoM | one quarterly AoM close, 30 groups, Excel included | 253 to 317 ms (year: 1.45 s) | [chapter 5](https://fx-cart-tanneur.gitbook.io/fx-cart-tanneur-docs/lumen-aom/reference/05-close-acceleration) |
| Lumen-Life-Bridge | one quarterly dual-basis close, 17 groups, Excel included | 24 to 27 ms (year: 0.13 s) | [chapter 5](https://fx-cart-tanneur.gitbook.io/fx-cart-tanneur-docs/lumen-life-bridge/reference/05-close-acceleration) |
| Lumen-PC-Bridge | the dual-ledger close and Combined Ratio walk | about 1 s | [overview](https://fx-cart-tanneur.gitbook.io/fx-cart-tanneur-docs/lumen-pc-bridge) |
| Lumen-RI | Q1 to Q4 close, valuation, bridge and 3,020 control checks | a few seconds | [chapter 5](https://fx-cart-tanneur.gitbook.io/fx-cart-tanneur-docs/lumen-ri/reference/05-close-acceleration-dag) |

`lumen run all --verify` runs all installed modules in sequence. The arithmetic, the reconciliations and the first drafts of commentary take seconds, not days; on a real book, reading the source systems' extracts will dominate. Run times at the scale of a real book have not been measured.

## Control evidence, every close

Every module turns its reconciliation into controls that run on every close, so a break blocks the close instead of being found afterwards: twelve controls in Lumen-CSM, ten in Lumen-AoM (including a tie of the CSM and loss component to Lumen-CSM to the cent), ten in Lumen-Life-Bridge (equity and profit bridges with no balancing item), eight control gates each in Lumen-PC-Bridge and Lumen-RI, and the attribution controls of Lumen-17. Each module's seeded incidents are each stopped by a single control.

## Limits

* The data is synthetic in every module.
* The calendar and hour figures are estimates or targets for one reporting entity, not measurements of a real close. The modules do not sum to one number: the life and P&C teams close in parallel, so the saving shows in the elapsed calendar more than in a total of hours.
* Lumen-17 gives a protocol to measure a manual baseline ([operations, section 5.7](https://github.com/fxcarttanneur/lumen-17-ifrs17-expenses/blob/main/docs/operations.md)); logging one real close that way is the step that turns these estimates into measurements.
