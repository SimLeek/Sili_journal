"""Build the visual research journal: docs/index.html.

    python journal/build.py [--sync] [--repos DIR] [--craftax-runs DIR] [--out docs/index.html]

The charts are drawn from the tables in the write-ups of the repos in repos.toml
(cloned into .cache/repos on first use; --sync pulls the newest). --repos is a folder
holding your own clones, searched first, so unpushed write-ups show up too.
--craftax-runs is a folder of Craftax run dirs (NAME_sSEED/log.jsonl) for the learning
curves. A chart that fails to build shows in the page's red bar, and the build exits 1.
"""

import argparse
import base64
import datetime
import re
import sys
import traceback
from pathlib import Path

import jinja2
import plotly.offline

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))

import entries as journal  # noqa: E402
from sources import Repos  # noqa: E402

RAW_PATH = re.compile(r"`(~/[^`\s]+)`|\b(runs/[\w./*{}-]+)")


class Context:
    def __init__(self, repos, craftax_runs=None):
        self.repos = repos
        self.craftax_runs = craftax_runs
        self.covered = set()
        self.gaps = {}

    def quartz(self, path):
        """A sili_quartz write-up, from the first ref that has it."""
        return self.repos.find(journal.QUARTZ, path)[0]

    def quartz_glob(self, pattern):
        return self.repos.glob(journal.QUARTZ, pattern)

    def link(self, repo, path):
        return self.repos.link(repo, path)

    def read_other(self, repo, path):
        return self.repos.find(repo, path)[0].read_text(encoding="utf-8")

    def image_uri(self, repo, path):
        """An image from a repo, inlined so the page works offline and as an artifact."""
        data = base64.b64encode(self.repos.find(repo, path)[0].read_bytes()).decode("ascii")
        return f"data:image/png;base64,{data}"

    def gap(self, entry_id, text):
        self.gaps.setdefault(entry_id, []).append(text)


def raw_paths(path):
    """Paths the write-up names as data kept off GitHub (~/... on a machine, or ignored runs/)."""
    found = []
    for match in RAW_PATH.finditer(path.read_text(encoding="utf-8")):
        value = (match.group(1) or match.group(2)).rstrip(".,;:)")
        if value.endswith((".py", ".sh", ".log")):  # scripts and logs, not result data
            continue
        if value not in found:
            found.append(value)
    return found


def chapter_for(date):
    key = journal.CHAPTER_BY_DATE[0][1]
    for start, chapter in journal.CHAPTER_BY_DATE:
        if date >= start:
            key = chapter
    return key


def build_entries(context):
    errors, figures, chapters = [], [], {key: [] for key, _, _ in journal.CHAPTERS}
    for item in journal.ENTRIES:
        blocks = []
        try:
            for index, block in enumerate(item.build(context) or []):
                if isinstance(block, dict):
                    blocks.append({"html": block["html"]})
                else:
                    block_id = f"figure-{item.id}-{index}"
                    figures.append((block_id, block.to_json()))
                    blocks.append({"figure": block_id})
        except Exception as error:  # one broken chart must not take the page down
            last = traceback.extract_tb(error.__traceback__)[-1]
            where = f"{Path(last.filename).name}:{last.lineno}"
            errors.append({"where": item.title, "message": f"{type(error).__name__}: {error} ({where})"})
        context.covered.update(item.docs)
        raw = []
        for doc in item.docs:
            try:
                path = context.quartz(doc)
            except FileNotFoundError:
                errors.append({"where": item.title, "message": f"write-up not found: {doc}"})
                continue
            raw += [p for p in raw_paths(path) if p not in raw]
        chapters[item.chapter].append(
            {
                "id": item.id,
                "date": item.date,
                "title": item.title,
                "takeaway": item.takeaway,
                "blocks": blocks,
                "gaps": context.gaps.get(item.id, []),
                "raw": raw,
                "sources": [(label, context.link(repo, path)) for label, repo, path in item.sources],
            }
        )
    return errors, figures, chapters


def build(out, repos, craftax_runs=None):
    context = Context(repos, craftax_runs)
    errors, figures, chapters = build_entries(context)

    docs = context.quartz_glob("docs/results/20*.md")
    also = {key: [] for key in chapters}
    raw_index = {}
    for relative, (path, ref) in sorted(docs.items()):
        for raw in raw_paths(path):
            raw_index.setdefault(raw, []).append(path.stem[:10])
        if relative in context.covered:
            continue
        title = path.read_text(encoding="utf-8").splitlines()[0].lstrip("# ").strip()
        title = re.sub(r"\s*\(?2026-\d\d-\d\d[^)]*\)?$", "", title)
        date = path.name[:10]
        also[chapter_for(date)].append((date, title, repos.link(journal.QUARTZ, relative, ref)))

    environment = jinja2.Environment(loader=jinja2.FileSystemLoader(HERE), autoescape=True)
    html = environment.get_template("template.html").render(
        errors=errors,
        figures=figures,
        chapters=[
            {
                "key": key,
                "title": title,
                "range": span,
                "entries": sorted(chapters[key], key=lambda e: e["date"]),
                "also": also[key],
            }
            for key, title, span in journal.CHAPTERS
        ],
        decisions=[
            (date, text, context.link(journal.QUARTZ, link)) for date, text, link in journal.DECISIONS
        ],
        raw_index=sorted((path, sorted(set(dates))) for path, dates in raw_index.items()),
        repos=[(name, repos.url(name)) for name in repos.config],
        entry_count=len(journal.ENTRIES),
        doc_count=len(docs),
        built=datetime.date.today().isoformat(),
        plotly_url=f"https://cdn.plot.ly/plotly-{plotly.offline.get_plotlyjs_version()}.min.js",
    )
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html, encoding="utf-8")
    return errors


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--out", type=Path, default=ROOT / "docs/index.html")
    parser.add_argument("--config", type=Path, default=ROOT / "repos.toml")
    parser.add_argument("--cache", type=Path, default=ROOT / ".cache/repos")
    parser.add_argument("--sync", action="store_true", help="pull the newest commit of every repo ref first")
    parser.add_argument(
        "--repos", type=Path, default=None, help="folder with your own clones, searched first"
    )
    parser.add_argument("--craftax-runs", type=Path, default=None, help="folder of Craftax run dirs")
    args = parser.parse_args()
    repos = Repos(args.config, args.cache, args.repos, args.sync)
    errors = build(args.out, repos, args.craftax_runs)
    print(f"wrote {args.out}" + (f" with {len(errors)} error(s):" if errors else ""))
    for error in errors:
        print(f"  {error['where']}: {error['message']}")
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
