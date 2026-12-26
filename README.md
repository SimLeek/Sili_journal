# Sili journal

A results-first web page for the energy-curiosity RL work: one card per experiment or milestone,
with the date, a one-line result, interactive charts (hover, zoom; one 3D view) and a link to the
full write-up. It reads the write-ups of every repo in [repos.toml](repos.toml):
sili_quartz, sili_peridot, sili__new, EnergyWrapper and robot_network.

**The page:** [docs/index.html](docs/index.html). Charts load plotly.js from its CDN, so open it online.
To serve it from GitHub Pages: Settings > Pages > Deploy from a branch > `main` / `docs`.

## Refresh it

```bash
pip install -e .
python journal/build.py --sync            # pull the newest write-ups, rebuild docs/index.html
python journal/build.py --repos ~/src     # also read your own clones first (unpushed write-ups)
python journal/build.py --craftax-runs ~/results_data/craftax/abl   # add the Craftax learning curves
```

- Repos are shallow-cloned into `.cache/repos/` on first use. A repo can list several refs; a file is
  taken from the first ref that has it, so a research branch listed after `main` shows its write-ups
  before it merges. Drop the branch from `repos.toml` once it has merged.
- A sili_quartz write-up with no card yet is listed under its chapter's "Also in this stretch".
- To give one a card, add an `@entry` in [journal/entries.py](journal/entries.py): date, title,
  one-line result, and a build function that reads the write-up's table.
- A chart that fails to build shows in the red bar at the top of the page, and the build exits 1.
- "Raw data not on GitHub" lists every run folder the write-ups name on your machines.

## Layout

```
repos.toml           repos and refs the journal reads
journal/build.py     builds docs/index.html
journal/entries.py   the cards: one function per experiment or milestone
journal/sources.py   clones repos.toml's repos, finds a file across refs
journal/tables.py    reads markdown tables, with the heading each sits under
journal/charts.py    plotly helpers and the palette
journal/template.html
tests/               pytest (the full-build test runs once the repos are cloned)
```
