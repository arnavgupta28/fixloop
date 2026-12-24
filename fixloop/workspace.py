"""A scratch copy of the repo, and the only tools the model can use on it."""
import difflib
import fnmatch
import os
import shlex
import shutil
import subprocess
import tempfile
from pathlib import Path

SKIP = {".git", "__pycache__", "node_modules", ".venv", "venv", ".fixloop"}
SECRET = (".env", ".env.*", "*.pem", "*.key", "id_rsa*", "credentials*")
PROTECTED = ("tests/*", "test/*", "*/tests/*", "test_*", "*/test_*", "*_test.py", "conftest.py", "*/conftest.py",
             ".github/*", ".grok/*", "AGENTS.md")
LIMIT = 20_000


class ToolError(Exception):
    """Returned to the model as text, so it can correct itself."""


def _match(rel, patterns):
    name = rel.rsplit("/", 1)[-1]
    return any(fnmatch.fnmatch(rel, p) or fnmatch.fnmatch(name, p) for p in patterns)


class Workspace:
    def __init__(self, repo, test_cmd, timeout=120):
        self.repo = Path(repo).resolve()
        if not self.repo.is_dir():
            raise ValueError(f"Not a folder: {repo}")
        self.test_cmd = shlex.split(test_cmd) if isinstance(test_cmd, str) else list(test_cmd)
        self.timeout = timeout
        self._tmp = tempfile.TemporaryDirectory(prefix="fixloop-")
        self.root = (Path(self._tmp.name) / "repo").resolve()

        def ignore(_, names):
            return [n for n in names if n in SKIP or any(fnmatch.fnmatch(n, p) for p in SECRET)]

        shutil.copytree(self.repo, self.root, symlinks=True, ignore=ignore)
        self.before = {}  # relative path -> original text of each edited file

    def close(self):
        self._tmp.cleanup()

    def _path(self, rel):
        path = (self.root / rel).resolve()
        if not path.is_relative_to(self.root):
            raise ToolError("Path is outside the repo.")
        if not path.is_file():
            raise ToolError(f"No such file: {rel}")
        return path, path.relative_to(self.root).as_posix()

    def _files(self):
        for folder, dirs, names in os.walk(self.root):
            dirs[:] = sorted(d for d in dirs if d not in SKIP)
            for name in sorted(names):
                yield Path(folder) / name

    # --- tools ---
    def list_files(self):
        return "\n".join(p.relative_to(self.root).as_posix() for p in self._files())[:LIMIT]

    def read_file(self, path):
        full, _ = self._path(path)
        return full.read_text(encoding="utf-8", errors="replace")[:LIMIT]

    def search(self, text):
        hits = []
        for p in self._files():
            if p.is_symlink():
                continue
            for n, line in enumerate(p.read_text(encoding="utf-8", errors="ignore").splitlines(), 1):
                if text in line:
                    hits.append(f"{p.relative_to(self.root).as_posix()}:{n}: {line.strip()}")
        return "\n".join(hits)[:LIMIT] or "No matches."

    def edit_file(self, path, old, new):
        full, rel = self._path(path)
        if _match(rel, PROTECTED):
            raise ToolError(f"{rel} is protected. Fix the code, not the tests or the rules.")
        source = full.read_text(encoding="utf-8")
        if not old or source.count(old) != 1:
            raise ToolError(f"'old' must appear exactly once; found {source.count(old) if old else 0}.")
        self.before.setdefault(rel, source)
        full.write_text(source.replace(old, new), encoding="utf-8")
        return f"Edited {rel}."

    def run_tests(self):
        passed, output = self.test()
        return ("PASSED\n" if passed else "FAILED\n") + output

    # --- used by the harness ---
    def test(self):
        env = {k: v for k, v in os.environ.items() if not any(s in k.upper() for s in ("KEY", "TOKEN", "SECRET", "PASSWORD"))}
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        try:
            run = subprocess.run(self.test_cmd, cwd=self.root, env=env, text=True, timeout=self.timeout,
                                 stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        except subprocess.TimeoutExpired:
            return False, f"Timed out after {self.timeout}s."
        return run.returncode == 0, run.stdout[-LIMIT:]

    def diff(self):
        out = []
        for rel, old in sorted(self.before.items()):
            new = (self.root / rel).read_text(encoding="utf-8")
            out += difflib.unified_diff(old.splitlines(True), new.splitlines(True), f"a/{rel}", f"b/{rel}")
        return "".join(out)

    def apply(self):
        """Copy the edited files to the real repo. Refuses if any changed since the run started."""
        for rel, old in self.before.items():
            if (self.repo / rel).read_text(encoding="utf-8") != old:
                raise RuntimeError(f"{rel} changed in the repo during the run; nothing was applied.")
        for rel in self.before:
            (self.repo / rel).write_text((self.root / rel).read_text(encoding="utf-8"), encoding="utf-8")


def _tool(name, description, **params):
    return {"type": "function", "name": name, "description": description,
            "parameters": {"type": "object", "properties": {k: {"type": "string", "description": v} for k, v in params.items()},
                           "required": list(params), "additionalProperties": False}}


TOOLS = [
    _tool("list_files", "List every file in the repo."),
    _tool("read_file", "Read one file.", path="Path relative to the repo root"),
    _tool("search", "Find lines containing an exact string.", text="Text to find"),
    _tool("run_tests", "Run the repo's test command."),
    _tool("edit_file", "Replace one exact, unique block of text in a file. Test files are protected.",
          path="Path relative to the repo root", old="Exact text to replace", new="Replacement text"),
]
