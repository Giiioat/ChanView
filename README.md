# ChanView

A local-first A-share charting and Chan Theory analysis workspace.

## Project status

The project is in its initial foundation phase. The first milestone is a single-stock daily-chart workflow with reproducible, explainable Chan structures.

## Planned stack

- Backend: Python 3.11+, FastAPI, Pydantic
- Market data: AkShare (historical data adapter)
- Storage: SQLite for the first release
- Frontend: React, TypeScript, Vite, Lightweight Charts
- Tests: pytest

## Development principles

1. Preserve raw market data; normalization creates derived records.
2. Version every algorithm rule set.
3. Track a structure's chart position separately from its confirmation time.
4. Make every detected structure explainable through evidence.
5. Keep the analysis engine independent from the UI.
6. Avoid look-ahead bias in replay and backtesting.

## Planned milestones

- V0.1: data models, inclusion normalization, fractals, strokes, single-stock chart.
- V0.2: segments and feature sequences.
- V0.3: centers and trend structures.
- V0.4: divergence and buy/sell-point candidates.
- V1.0: multi-timeframe analysis, replay, scanning and backtesting.

See [`specs/`](specs/) for the initial rule contracts and [`docs/DEVELOPMENT.md`](docs/DEVELOPMENT.md) for the implementation plan.
