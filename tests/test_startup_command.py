from __future__ import annotations

import subprocess
import sys
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def test_documented_uvicorn_command_uses_src_app_dir() -> None:
    readme = (PROJECT_ROOT / "README.md").read_text(encoding="utf-8")

    assert "uvicorn --app-dir src local_rapidocr_api.api:app" in readme


def test_uvicorn_app_dir_discovers_api_module_from_source_tree() -> None:
    script = "\n".join(
        [
            "import importlib.util",
            "import sys",
            "sys.path.insert(0, 'src')",
            "assert importlib.util.find_spec('local_rapidocr_api.api') is not None",
        ]
    )

    result = subprocess.run(
        [sys.executable, "-c", script],
        cwd=PROJECT_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 0, result.stderr
