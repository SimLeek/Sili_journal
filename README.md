# Sili journal

A results-first web page for the energy-curiosity RL work: one card per experiment or milestone,
with the date, a one-line result, interactive charts (hover, zoom; one 3D view) and a link to the
full write-up. It reads the write-ups of every repo in [repos.toml](repos.toml):
sili_quartz, sili_peridot, sili__new, EnergyWrapper and robot_network.

**The site:** a static site in [docs/](docs/), served by GitHub Pages with no Actions workflow.
Home lists the current defaults and the chapters; each chapter shows its experiments with a preview
chart; each experiment has its own page with every chart, sources and raw-data paths. There are also
pages per repo, a list of every write-up, and the raw data that isn't on GitHub. Charts load plotly.js
from its CDN, so view it online.

Pages setting: Settings > Pages > Deploy from a branch > `main` / `/docs`. (With the branch root as the
source, `index.html` at the root redirects to `docs/`.)

## Refresh it

```bash
pip install -e .
python journal/build.py --sync            # pull the newest write-ups, rebuild docs/
python journal/build.py --repos ~/src     # also read your own clones first (unpushed write-ups)
python journal/build.py --craftax-runs ~/results_data/craftax/abl   # add the Craftax learning curves
```

- Repos are shallow-cloned into `.cache/repos/` on first use. A repo can list several refs; a file is
  taken from the first ref that has it, so a research branch listed after `main` shows its write-ups
  before it merges. Drop the branch from `repos.toml` once it has merged.
- A sili_quartz write-up with no card yet is listed under its chapter's "Also in this stretch".
- To give one a card, add an `@entry` in [journal/entries.py](journal/entries.py): date, title,
  one-line result, and a build function that reads the write-up's table.
- A chart that fails to build shows in the red bar at the top of every page, and the build exits 1.
- Commit `docs/` after a rebuild: Pages serves what is committed.
- "Raw data not on GitHub" lists every run folder the write-ups name on your machines.

## Layout

```
repos.toml           repos and refs the journal reads
journal/build.py     builds the site into docs/
journal/entries.py   the cards: one function per experiment or milestone
journal/sources.py   clones repos.toml's repos, finds a file across refs
journal/tables.py    reads markdown tables, with the heading each sits under
journal/charts.py    plotly helpers and the palette
journal/templates/   page templates (home, chapter, experiment, repo, lists)
journal/static/      the site's stylesheet and chart script
tests/               pytest (the full-build test runs once the repos are cloned)
```
