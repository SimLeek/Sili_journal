"""Where the journal's write-ups come from: the repos listed in repos.toml.

Each (repo, ref) is a shallow clone under the cache folder, made on first use and
refreshed with --sync. A local clone under --repos DIR (folder name = repo name)
is searched before the cached refs, so unpushed write-ups show up too.
"""

import subprocess
import tomllib
from pathlib import Path


class Repos:
    def __init__(self, config_path, cache_dir, local_dir=None, sync=False):
        self.config = tomllib.loads(Path(config_path).read_text(encoding="utf-8"))["repos"]
        self.cache_dir = Path(cache_dir)
        self.local_dir = Path(local_dir) if local_dir else None
        self.sync = sync
        self.ready = {}

    def url(self, name):
        return self.config[name]["url"]

    def checkouts(self, name):
        """(label, folder) pairs to search, in order: the local clone, then each ref."""
        found = []
        if self.local_dir:
            for folder in self.local_dir.iterdir():
                if folder.name.lower() == name.lower() and folder.is_dir():
                    found.append(("local", folder))
        for ref in self.config[name]["refs"]:
            found.append((ref, self.checkout(name, ref)))
        return found

    def checkout(self, name, ref):
        key = (name, ref)
        if key in self.ready:
            return self.ready[key]
        folder = self.cache_dir / name / ref.replace("/", "__")
        if not (folder / ".git").exists():
            folder.parent.mkdir(parents=True, exist_ok=True)
            git("clone", "--quiet", "--depth", "1", "--branch", ref, self.url(name), str(folder))
        elif self.sync:
            git("-C", str(folder), "fetch", "--quiet", "--depth", "1", "origin", ref)
            git("-C", str(folder), "reset", "--quiet", "--hard", "FETCH_HEAD")
        self.ready[key] = folder
        return folder

    def find(self, name, path):
        """(file, ref) for the first checkout holding path."""
        for ref, folder in self.checkouts(name):
            if (folder / path).exists():
                return folder / path, ref
        raise FileNotFoundError(f"{name}: {path} is in none of {[ref for ref, _ in self.checkouts(name)]}")

    def glob(self, name, pattern):
        """{relative path: (file, ref)} over every checkout; the first checkout holding a path wins."""
        found = {}
        for ref, folder in self.checkouts(name):
            for path in sorted(folder.glob(pattern)):
                found.setdefault(str(path.relative_to(folder)), (path, ref))
        return found

    def link(self, name, path, ref=None):
        """GitHub link to path at the ref that holds it (main for a local-only file)."""
        if ref is None:
            try:
                ref = self.find(name, path)[1]
            except FileNotFoundError:
                ref = "main"
        if ref == "local":
            ref = "main"
        return f"{self.url(name)}/blob/{ref}/{path}"


def git(*args):
    result = subprocess.run(["git", *args], capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)}: {result.stderr.strip()}")
