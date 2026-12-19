# Justowling

Private software name: `my_site`

A private, personal-use market-data tracker for one trader. It provides a FastAPI backend and a Next.js interface for viewing crypto, equities, liquidity, pair statistics, narratives and other market context.

**Justowling presents data, not verdicts.** Conclusions remain with the user. The full product direction and explicit non-goals are documented in [North Star](process/context/north-star.md).

## Features

| Area | Description |
|---|---|
| Screener | Watchlisted crypto prices, percentage changes and Wilder RSI across 15-minute to weekly timeframes |
| Pairs | Cointegration screening over a fixed universe with significance and p-value data |
| Regime | Liquidity components and a composite index, shown as data |
| On-chain | Chain-growth observations with explicit data-quality states |
| Equities | London Stock Exchange data with an LSE private-use notice |
| Narratives | User-defined baskets and mindshare observations |
| Direction | Owner-configured, confirmation-based input readings and rule settings |

Some pages and data sources are private or environment-specific. Missing, stale or insufficient data is presented as an explicit unavailable state rather than replaced with zeroes or inferred values.

## Stack

- **API:** Python 3.12+, FastAPI, pandas, DuckDB, Parquet and provider adapters
- **Web:** Next.js, React, TypeScript, Tailwind, Svelte islands and Vite
- **Data:** Local cache and archives, with provider refreshes and scheduled collection
- **Deployment:** Tailscale-only Windows launchers and Linux systemd templates

## Repository layout

| Path | Purpose |
|---|---|
| [`api/`](api) | FastAPI application, data adapters, models and cache pipelines |
| [`web/`](web) | Next.js application and chart islands |
| [`deploy/`](deploy) | Windows Task Scheduler launchers and Linux deployment templates |
| [`process/`](process) | Plans, product context, test protocols and operating documents |
| [`.github/workflows/`](.github/workflows) | Continuous integration and scheduled jobs |

## Quick start

### Requirements

- Python 3.12+
- [`uv`](https://docs.astral.sh/uv/)
- Node.js
- `pnpm`

### 1. Install dependencies

From the repository root:

```bash
uv sync --project api
cd web && pnpm install --frozen-lockfile
cd ..
```

### 2. Configure environment variables

Start from the example file:

```bash
cp .env.example .env
```

The example contains variable names only. The keyless local setup does not require provider secrets for the basic cache bootstrap. Deployment-specific and private credentials are documented in [`.env.example`](.env.example) and [deploy/README.md](deploy/README.md).

Never commit real API keys or credentials.

### 3. Populate local data caches

Follow the ordered five-step bootstrap:

```bash
uv run --project api python -m api.scripts.bootstrap_watchlist
uv run --project api python -m api.scripts.refresh_cache
uv run --project api python -m api.scripts.backfill_primaries
uv run --project api python api/scripts/backfill_pairs_universe.py
uv run --project api python -m api.scripts.compute_pairs
```

See [BOOTSTRAP.md](api/scripts/BOOTSTRAP.md) for prerequisites, cache behavior and recovery details.

### 4. Start the API

```bash
uv run --project api uvicorn api.main:app --reload --host 127.0.0.1 --port 8000
```

### 5. Start the web app

In a second terminal:

```bash
pnpm --filter web dev
```

Open `http://127.0.0.1:3000`.

## Common commands

| Task | Command |
|---|---|
| Backend tests | `uv run --project api pytest api/ -q` |
| Frontend tests | `pnpm --filter web test` |
| Typecheck | `pnpm --filter web exec tsc --noEmit` |
| Build chart islands | `pnpm --filter web build:islands` |
| Full web build | `pnpm --filter web build` |
| E2E tests | `cd web && pnpm test:e2e` |

The complete command reference, risk-tier test policy and branch rules are in [Operating Instructions](process/context/operating-instructions.md).

## Deployment

The application is intended for a private Tailscale-only home-PC deployment. It must not be exposed through Tailscale Funnel, port forwarding or a public cloud endpoint.

Windows launchers and scheduled-task setup are in [deploy/README.md](deploy/README.md). Linux systemd templates are in [`deploy/systemd/`](deploy/systemd).

## Development

The project uses task branches and pull requests, with conventional commit prefixes. The task board is [MASTER-PLAN.md](process/MASTER-PLAN.md), and repository-specific agent and review rules are in [AGENTS.md](AGENTS.md) and [CLAUDE.md](CLAUDE.md).
