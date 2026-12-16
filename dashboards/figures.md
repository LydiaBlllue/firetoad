# Today's figures

> Built by `rebuild.py` from `findata/`, with the dashboard. Never edit it: the next
> rebuild overwrites it, and T1 says when it is not what the data builds. How each figure
> is worked out is in `FINANCE.md`.

| key | Figure | Value | Source |
|---|---|---|---|
| plan_base | Planning spend | $2,950 /mo | `plan.json` `planBase`, set by the user in Settings |
| fire_target | FIRE target | $885,000 | planning spend × 12 × 25 (FINANCE.md §1) |
| net_worth | Net worth | $103,923 | `INVEST.netWorth` + `FOREIGN.inHome`, all currencies |
| portfolio | Portfolio | $90,001 | `INVEST.portfolio` — the number FIRE is measured on |
| progress | Progress | 10.2% | portfolio ÷ target |
| gap | Gap | $794,999 | target − portfolio |
| invest_monthly | Monthly contribution | $2,300 | `funds.json` flows: `saving` to the broker |
| everyday | Everyday | $1,500 | `funds.json` flows: `everyday` |
| dry_powder | Dry powder | 16.6% | `INVEST.dryPct` |
