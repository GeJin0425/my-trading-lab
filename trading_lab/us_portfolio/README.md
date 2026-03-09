# US Portfolio Trading Lab

A persistent, autonomous paper-trading side project.

## Objective
Build a non-stateless investment process that:
- tracks portfolio NAV daily after the US close
- researches the market and current holdings
- decides whether to rebalance or open/close positions
- executes paper trades at the closing price
- preserves memory, reasoning, and lessons over time

## Current Mandate
- Initial capital: 1,000,000 USD
- Investor profile: 25 years old, aggressive, return-seeking
- Initial allocation:
  - 40% S&P 500 exposure
  - 40% Nasdaq-100 exposure
  - 20% Gold exposure
- Default proxies:
  - S&P 500 -> SPY
  - Nasdaq-100 -> QQQ
  - Gold -> GLD

## Folder Layout
- `config/mandate.md` — investment mandate and risk rules
- `config/universe.md` — allowed instruments and current preferences
- `state/portfolio.json` — current holdings, cash, cost basis, NAV snapshot
- `state/trade_log.csv` — all paper trades
- `state/nav_history.csv` — daily NAV / PnL history
- `journal/` — daily and weekly reviews
- `reports/` — generated market reports and portfolio reports
- `memory/lessons.md` — durable investing memory / meta-learning

## Autonomy Rules
The system is allowed to:
- update prices and NAV automatically
- generate daily market and portfolio reviews
- suggest and execute paper rebalances automatically
- update its own investment memory and lessons

The system is NOT allowed to:
- place real-money trades
- message external parties beyond the configured delivery target
- silently erase prior decision history

## Operating Cadence
- Daily after US market close: research, NAV update, decision, paper rebalance
- Weekly: meta-review of decisions, mistakes, edge, regime, and playbook updates
