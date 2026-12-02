import shutil
import subprocess
import textwrap

import pytest

from rtso.collection.git_changes import find_changed_functions, parse_diff_hunks
from rtso.collection.line_index import LineIndex

SRC = textwrap.dedent(
    """\
    import functools

    def top(x):
        return x + 1

    class K:
        attr = 1

        @functools.cache
        def method(self):
            def inner():
                return 2
            return inner()

    async def coro():
        return 3
    """
)


def test_line_index():
    idx = LineIndex(SRC)
    assert idx.function_for_executed_line(4) == "top"
    assert idx.function_for_executed_line(3) == "<module>"  # def line runs at import
    assert idx.function_for_changed_line(3) == "top"
    assert idx.function_for_changed_line(9) == "K.method"  # decorator belongs to the function for diffs
    assert idx.function_for_executed_line(11) == "K.method"  # inner's def line runs when method runs
    assert idx.function_for_executed_line(12) == "K.method.<locals>.inner"
    assert idx.function_for_executed_line(13) == "K.method"
    assert idx.function_for_executed_line(7) == "<module>"
    assert idx.function_for_executed_line(16) == "coro"


def test_parse_diff():
    diff = textwrap.dedent(
        """\
        diff --git a/m.py b/m.py
        --- a/m.py
        +++ b/m.py
        @@ -3 +3,2 @@ def f():
        @@ -10,2 +11,0 @@
        diff --git a/new.py b/new.py
        --- /dev/null
        +++ b/new.py
        @@ -0,0 +1,4 @@
        """
    )
    d = parse_diff_hunks(diff)
    assert d[("m.py", "m.py")] == [(3, 1, 3, 2), (10, 2, 11, 0)]
    assert d[(None, "new.py")] == [(0, 0, 1, 4)]


@pytest.mark.skipif(shutil.which("git") is None, reason="git not installed")
def test_changed_functions_in_git_repo(tmp_path):
    def git(*a):
        subprocess.run(["git", "-C", str(tmp_path), *a], check=True, capture_output=True)

    git("init", "-q")
    git("config", "user.email", "t@example.com")
    git("config", "user.name", "t")
    (tmp_path / "pkg").mkdir()
    (tmp_path / "pkg" / "m.py").write_text(SRC)
    (tmp_path / "pkg" / "gone.py").write_text("def bye():\n    return 0\n")
    git("add", ".")
    git("commit", "-qm", "init")
    new = SRC.replace("return x + 1", "return x + 2").replace("return 2", "return 22")
    new = new.replace("async def coro():\n    return 3\n", "")  # delete coro
    (tmp_path / "pkg" / "m.py").write_text(new + "\ndef added():\n    pass\n")
    (tmp_path / "pkg" / "gone.py").unlink()
    got = find_changed_functions(tmp_path, "HEAD")
    assert got == [
        "pkg/gone.py::bye",
        "pkg/m.py::K.method.<locals>.inner",
        "pkg/m.py::added",
        "pkg/m.py::coro",
        "pkg/m.py::top",
    ]
    git("add", ".")
    git("commit", "-qm", "change")
    assert find_changed_functions(tmp_path, "HEAD~1", "HEAD") == got
