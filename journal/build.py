"""Build the visual research journal: the static site in docs/ (served by GitHub Pages).

    python journal/build.py [--sync] [--repos DIR] [--craftax-runs DIR] [--out docs]

The charts are drawn from the tables in the write-ups of the repos in repos.toml
(cloned into .cache/repos on first use; --sync pulls the newest). --repos is a folder
holding your own clones, searched first, so unpushed write-ups show up too.
--craftax-runs is a folder of Craftax run dirs (NAME_sSEED/log.jsonl) for the learning
curves. A chart that fails to build shows in the red bar on every page, and the build exits 1.
"""

import argparse
import base64
import datetime
import re
import shutil
import sys
import traceback
from pathlib import Path

import jinja2
import plotly.offline

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))

import entries as journal  # noqa: E402
from charts import SERIES  # noqa: E402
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
    """Run every entry: its blocks (html or plotly figures), raw-data paths and covered write-ups."""
    errors, built = [], []
    for item in journal.ENTRIES:
        blocks, figures = [], {}
        before = set(context.covered)
        try:
            for index, block in enumerate(item.build(context) or []):
                if isinstance(block, dict):
                    blocks.append({"html": block["html"]})
                else:
                    block_id = f"figure-{item.id}-{index}"
                    figures[block_id] = block.to_json()
                    blocks.append({"figure": block_id})
        except Exception as error:  # one broken chart must not take the site down
            last = traceback.extract_tb(error.__traceback__)[-1]
            where = f"{Path(last.filename).name}:{last.lineno}"
            errors.append({"where": item.title, "message": f"{type(error).__name__}: {error} ({where})"})
        covered = (set(context.covered) - before) | set(item.docs)
        context.covered.update(item.docs)
        raw = []
        for doc in item.docs:
            try:
                path = context.quartz(doc)
            except FileNotFoundError:
                errors.append({"where": item.title, "message": f"write-up not found: {doc}"})
                continue
            raw += [p for p in raw_paths(path) if p not in raw]
        built.append(
            {
                "id": item.id,
                "date": item.date,
                "chapter": item.chapter,
                "title": item.title,
                "takeaway": item.takeaway,
                "blocks": blocks,
                "figures": figures,
                "preview": blocks[0] if blocks else None,
                "gaps": context.gaps.get(item.id, []),
                "raw": raw,
                "covered": covered,
                "repos": sorted({repo for _, repo, _ in item.sources}),
                "sources": [(label, context.link(repo, path)) for label, repo, path in item.sources],
            }
        )
    return errors, built


def page_figures(blocks, figures):
    return [(block["figure"], figures[block["figure"]]) for block in blocks if block and block.get("figure")]


def build(out_dir, repos, craftax_runs=None):
    """Write the site into out_dir: home, one page per chapter, experiment and repo, plus indexes."""
    out_dir = Path(out_dir)
    context = Context(repos, craftax_runs)
    errors, items = build_entries(context)
    chapters = []
    for index, (key, title, span, summary) in enumerate(journal.CHAPTERS):
        chapters.append(
            {
                "key": key,
                "title": title,
                "range": span,
                "summary": summary,
                "color": SERIES[index % len(SERIES)],
                "entries": sorted((i for i in items if i["chapter"] == key), key=lambda i: i["date"]),
                "also": [],
            }
        )
    by_key = {chapter["key"]: chapter for chapter in chapters}
    ordered = [item for chapter in chapters for item in chapter["entries"]]

    entry_for_doc = {doc: item["id"] for item in items for doc in item["covered"]}
    docs = []
    raw_index = {}
    for relative, (path, ref) in sorted(context.quartz_glob("docs/results/20*.md").items(), reverse=True):
        for raw in raw_paths(path):
            raw_index.setdefault(raw, []).append(path.stem[:10])
        title = path.read_text(encoding="utf-8").splitlines()[0].lstrip("# ").strip()
        title = re.sub(r"\s*\(?2026-\d\d-\d\d[^)]*\)?$", "", title)
        doc = {
            "date": path.name[:10],
            "title": title,
            "link": repos.link(journal.QUARTZ, relative, ref),
            "entry": entry_for_doc.get(relative),
        }
        docs.append(doc)
        if not doc["entry"]:
            by_key[chapter_for(doc["date"])]["also"].insert(0, doc)

    repo_pages = []
    for name, settings in repos.config.items():
        repo_pages.append(
            {
                "name": name,
                "about": settings.get("about", ""),
                "url": settings["url"],
                "refs": settings["refs"],
                "entries": [item for item in ordered if name in item["repos"]],
                "docs": docs if name == journal.QUARTZ else [],
            }
        )

    environment = jinja2.Environment(loader=jinja2.FileSystemLoader(HERE / "templates"), autoescape=True)
    shared = {
        "errors": errors,
        "plotly_url": f"https://cdn.plot.ly/plotly-{plotly.offline.get_plotlyjs_version()}.min.js",
        "description": "Visual research journal of the energy-curiosity RL work across the sili repos.",
    }

    def write(relative, template, title, root, figures=(), **values):
        target = out_dir / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        html = environment.get_template(template).render(
            title=title, root=root, figures=list(figures), **shared, **values
        )
        target.write_text(html, encoding="utf-8")

    for stale in ("chapters", "e", "repos"):
        if (out_dir / stale).exists():
            shutil.rmtree(out_dir / stale)
    (out_dir / "assets").mkdir(parents=True, exist_ok=True)
    for name in ("style.css", "journal.js"):
        shutil.copy(HERE / "static" / name, out_dir / "assets" / name)
    (out_dir / ".nojekyll").write_text("", encoding="utf-8")

    write(
        "index.html",
        "home.html",
        "Sili journal",
        "",
        chapters=chapters,
        repos=repo_pages,
        decisions=[(d, text, context.link(journal.QUARTZ, link)) for d, text, link in journal.DECISIONS],
        entry_count=len(items),
        doc_count=len(docs),
        repo_count=len(repo_pages),
        built=datetime.date.today().isoformat(),
    )
    for index, chapter in enumerate(chapters):
        previews = [item["preview"] for item in chapter["entries"]]
        figures = [f for item in chapter["entries"] for f in page_figures([item["preview"]], item["figures"])]
        write(
            f"chapters/{chapter['key']}.html",
            "chapter.html",
            chapter["title"],
            "../",
            figures,
            chapter=chapter,
            previous=chapters[index - 1] if index else None,
            next=chapters[index + 1] if index + 1 < len(chapters) else None,
            previews=previews,
        )
    for index, item in enumerate(ordered):
        write(
            f"e/{item['id']}.html",
            "entry.html",
            item["title"],
            "../",
            page_figures(item["blocks"], item["figures"]),
            item=item,
            chapter=by_key[item["chapter"]],
            previous=ordered[index - 1] if index else None,
            next=ordered[index + 1] if index + 1 < len(ordered) else None,
        )
    write("repos.html", "repos.html", "Repos", "", repos=repo_pages)
    for repo in repo_pages:
        write(f"repos/{repo['name']}.html", "repo.html", repo["name"], "../", repo=repo)
    write("write-ups.html", "writeups.html", "Write-ups", "", docs=docs)
    write(
        "raw-data.html",
        "raw.html",
        "Raw data",
        "",
        raw_index=sorted((path, sorted(set(dates))) for path, dates in raw_index.items()),
    )
    return errors


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--out", type=Path, default=ROOT / "docs", help="folder the site is written to")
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
