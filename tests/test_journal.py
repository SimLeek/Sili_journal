"""The table reader, cell numbers, and (with the repos cloned) every journal entry building."""

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "journal"))

import build  # noqa: E402
import entries  # noqa: E402
from charts import number, numbers  # noqa: E402
from sources import Repos  # noqa: E402
from tables import read_tables  # noqa: E402

CACHE = ROOT / ".cache" / "repos"


def test_table_reader_keeps_headings_and_cells():
    text = "# A\n\n| x | y |\n|---|---|\n| 1 | **2.5%** |\n\n## B\n\n| z |\n|---|\n| 3 |\n"
    first, second = read_tables(text=text)
    assert (first.heading, first.header, first.rows) == ("A", ["x", "y"], [["1", "**2.5%**"]])
    assert first.column("y") == ["**2.5%**"]
    assert second.heading == "B" and second.rows == [["3"]]


def test_cell_numbers():
    assert numbers("16.9 ± 3.1") == [16.9, 3.1]
    assert numbers("3.58→3.70") == [3.58, 3.70]
    assert number(".75") == 0.75
    assert number("1,529.1") == 1529.1
    assert number("–") is None
    assert number("92 ms, 45 MiB", 1) == 45


@pytest.mark.skipif(not CACHE.exists(), reason="run journal/build.py once to clone the repos")
def test_every_entry_builds(tmp_path):
    """Builds the whole page from the cloned repos (no network: the clones are reused)."""
    repos = Repos(ROOT / "repos.toml", CACHE)
    errors = build.build(tmp_path / "index.html", repos)
    assert not errors, "\n".join(f"{e['where']}: {e['message']}" for e in errors)
    assert len(entries.ENTRIES) == (tmp_path / "index.html").read_text().count('class="card" id=')
