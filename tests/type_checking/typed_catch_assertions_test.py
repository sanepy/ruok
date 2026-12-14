"""Runs basedpyright on typed_catch_assertions.py as a pytest test.

The yml cases only exercise mypy. The multi-type union
(`@catch(ValueError, KeyError)` -> `Res[T, ValueError | KeyError]`) is a
basedpyright-only behavior, while mypy joins to `Exception`.
"""

import shutil
import subprocess
from pathlib import Path

import pytest


def test_typed_catch_assertions() -> None:
  basedpyright = shutil.which("basedpyright")
  if basedpyright is None:
    pytest.skip("basedpyright not on PATH")
  result = subprocess.run(  # noqa: S603
    [basedpyright, str(Path(__file__).parent / "typed_catch_assertions.py")],
    check=False,
    capture_output=True,
    text=True,
  )
  assert result.returncode == 0, result.stdout + result.stderr
