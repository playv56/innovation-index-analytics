# Innovation Index Analytics

A dashboard that compares editions of the Global Innovation Index for Saudi Arabia: the overall rank, every pillar and indicator, the GCC and G20 benchmarks, and an executive report in Arabic. When two results cannot be compared, the app says why and shows no change.

![GII Report Analysis: stored editions, comparison and verdict counts](docs/screenshots/reports.png)

**All figures are demo data.** The countries and the pillar and indicator names are real. Every score, rank, value, population and source is invented by a script with a fixed seed, so nothing here says anything about a real country. This project is not affiliated with WIPO, which publishes the index, and contains none of its data.

## Run it

You need Python 3.10 or newer.

Windows (PowerShell):

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m innovation_index
```

macOS and Linux:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m innovation_index
```

Open <http://127.0.0.1:8061>. The first start builds the demo data, which takes 20 to 40 seconds. Later starts take about a second. No key, account or internet connection is needed after the install.

Options: `--port 8080`, `--data-dir path`, `--threshold 3` (places an economy must move before a change counts) and `--reset` (bring the demo data back).

## Why comparing editions is hard

An index like this looks simple to compare: take last year's rank and this year's rank. Four things break that.

- **Numbers move.** Indicator 4.1.1 can be a different indicator next year. A join on the number splices two series together.
- **Methods change.** A source can change how it measures something and keep the name. Many economies then jump at once.
- **Scores are rescaled.** Every edition stretches scores from 0 to 100. In the demo, one score rises by 34 points while the rank stays at 25.
- **Data is reused.** An edition can repeat an old figure when a source has nothing new. Equal results then say nothing about progress.

## What it does

- **Reports.** The stored editions, with upload and delete, and a choice of any two editions to compare. The counts show how many indicators improved, declined or stayed stable, and which are new or discontinued.
- **Overview.** Overall rank and score, the five economies ahead and behind, the G20 average, input and output ranks, and key facts.
- **Indicators.** Seven pillars that open into sub-pillars and indicators, with the change since the baseline. Each opens a dialog with its history and the GCC, G20, top 3 and closest competitors. The info button explains what an indicator measures and has a box for questions.
- **Strategic Analytics.** Balance of inputs and outputs, indicators closest to the top 30, weak indicators that cost the most, suggested levers and a question box. The report prints to PDF through the browser.
- **Data Quality.** Numbers that were reused for another indicator, and rows that could not be matched.
- **Search** finds an indicator by name or number. **Reset** brings the demo editions back.

Answers to questions come from fixed rules over the stored figures. No language model is involved.

| Overview | Indicators |
| --- | --- |
| ![Rank, neighbours and key facts](docs/screenshots/overview.png) | ![Pillars with sub-pillars and indicators](docs/screenshots/indicators.png) |
| **Indicator dialog** | **Strategic Analytics** |
| ![History and benchmarks of one indicator](docs/screenshots/indicator.png) | ![Efficiency balance, quick wins and drags](docs/screenshots/strategic.png) |

![Data Quality: reused numbers and rows without a match](docs/screenshots/quality.png)

## How it works

```mermaid
flowchart LR
    G[Demo data<br/>generator] --> W[Workbook]
    U[Upload] --> W
    W --> V[Check the workbook]
    V --> DB[(SQLite)]
    DB --> I[Give indicators<br/>stable ids]
    C[crosswalk.json] --> I
    I --> B[Test every step<br/>for a break]
    B --> J[Judge two editions]
    J --> P[Dashboard]
    G -. planted events .-> S[Tests]
    J --> S
```

**Stable ids.** Each indicator gets an id that does not depend on its number. The rules run in this order: an entry in the crosswalk, the same name and source, a similar name with the same source, and otherwise a new id without a history. Text similarity alone is risky: "ICT services exports" and "ICT services imports" are 90% alike. So a pair is rejected when each name has a word that the other lacks. Ids are a pure function of the stored names and the crosswalk. The app recomputes them at every start and refuses to run if someone edited one by hand.

**Verdicts from rank.** A gain of two places or more is an improvement, and a loss of two or more is a decline. When the two editions rank a different number of economies, ranks are first turned into percentiles. Rank 100 of 100 and rank 120 of 120 are the same result.

**Refusals.** There is no change in rank or score when a change of method lies anywhere between the two editions, when a result is missing, or when the later edition reuses the data of the earlier one. The dashboard shows such an indicator as stable, marks it and gives the reason in its dialog.

**Finding breaks.** Each step between two editions is tested on all economies: Spearman's rho of the ranks (at least 0.80), the median ratio of the raw values (0.70 to 1.40) and the spread of the log ratios (at most 0.50). For a step outside these limits the app reports no trend until a person decides. The decision goes into the `reviews` list of `crosswalk.json`.

**One source of truth.** The list and the indicator dialog take their verdicts from the same function, so they cannot disagree.

### A demo that checks the engine

Most sample data only fills the screens. Here the generator also plants 19 events in the workbooks and remembers where they are. The engine sees only the workbooks and a crosswalk that covers three of the changes. The tests compare its findings with the plan.

| Planted | Expected result |
| --- | --- |
| Method changed without notice, unit changed without notice | Refused and sent to review |
| Method change on record, with a new name | Refused, with the reason from the crosswalk |
| Number given to a new indicator, moved indicators | History follows the indicator and ignores the number |
| Same name from another source, near-identical name with the opposite meaning | Kept apart |
| Two indicators merged into one | New series without a history, with a note |
| Name reworded, new name that needs a crosswalk entry | One series |
| Source skipped a year, no new data, no result | Refused |
| Score jumps while the rank stays | Stable |
| Four economies join the index | Ranks compared as percentiles |

All 19 are found. Three of the 317 steps between editions contain a change of method. The other 314 raise no alarm. The tests repeat the break test on three more generated data sets.

## Use your own data

Choose an `.xlsx` workbook in the Reports section and press Upload & Append. To try it, download an extra 2026 demo edition from <http://127.0.0.1:8061/api/editions/sample>. A workbook needs three sheets:

| Sheet | Columns |
| --- | --- |
| Index Structure | `NUM`, `NAME`, `LEVEL`, and optionally `DESCRIPTION`, `DESCRIPTION_AR`, `SOURCE` |
| Economies | `ISO3`, `ECONOMY_NAME`, and optionally `INCOME`, `REG_UN`, `POP`, `PPPGDP`, `PPPPC` |
| Data | `ISO3`, `NUM`, `DATAYR`, `VALUE_SCREEN`, `SCORE`, `RANK` |

`LEVEL` is Index, SubIndex, Pillar, SubPillar or Indicator, and it has to match the number. `NUM` looks like `4` for a pillar, `4.1` for a sub-pillar and `4.1.1` for an indicator. A prefix such as `IN.4.1.1` is allowed. The rows for inputs and outputs have the numbers `IN` and `OUT`, and the row for the whole index has an empty number.

This follows the layout of the technical annex of the Global Innovation Index. The edition year comes from the file name, for example `index_2026.xlsx`, and the app never guesses it.

A workbook about other economies replaces the demo after a confirmation. Two optional files in `data/` then describe the new index:

- `profile.json`: index name, home economy, peer groups, and weights of components that count more than their siblings.
- `crosswalk.json`: ids for renamed indicators, recorded changes of method, and mergers.

The demo versions of both files, written on the first start, show the format. Restart the app after editing them. If a file is damaged, the start stops and names it.

## Project structure

```
innovation_index/
  workbook.py     read and check a workbook
  store.py        SQLite tables and queries
  identity.py     stable ids
  crosswalk.py    known exceptions and review decisions
  breaks.py       the break test
  comparison.py   the rules for a verdict
  scoring.py      weighted averages, weights and ranks
  library.py      everything that changes stored data
  analysis.py     everything that reads it
  reports.py, detail.py, info.py, quality.py, answers.py
                  the figures and texts of each section
  demo/           generator of the demo data
  api/            Flask endpoints
  web/            interface: plain JavaScript and CSS, no build step
tests/
tools/            script that renders the background images
```

The server listens on 127.0.0.1 only. There is no login, so the server refuses changes that come from other websites.

## Tests

```bash
python -m pip install -r requirements-dev.txt
python -m pytest
python -m ruff check .
python -m ruff format --check .
```

Run these with the Python of the virtual environment. The suite takes about a minute on a desktop PC, most of it for building the demo from workbooks. One test works out the expected verdict of every indicator, economy and pair of editions from the generated figures, with its own code and exact fractions, and compares it with the engine. CI runs on Windows, macOS and Linux.

## Limitations

- The limits of the break test were chosen by judgement and checked on generated data. Real indicators can be noisier, so expect to tune them in `breaks.py`.
- The break test needs 30 economies in both editions. With fewer it gives no opinion.
- A small change of method that moves few economies will pass unnoticed, unless it is recorded in the crosswalk.
- Similar names are compared by spelling. A complete rename needs a crosswalk entry.
- An id comes from the oldest stored name. Deleting the oldest edition can change ids.
- The question box looks for key words. An unusual question can get the answer to a related one.
- The dashboard texts name Saudi Arabia, the GCC and the G20. Another home economy needs changes in the interface.
- The app is meant for one person on one computer.

## Background

The platform was first built with a colleague. This repository contains no data, names or branding from that work.

## License

[MIT](LICENSE). Bundled files keep their own licences, stored next to them: Chart.js, marked and flag-icons in `innovation_index/web/vendor`, Inter and IBM Plex Sans Arabic in `innovation_index/web/fonts`.
