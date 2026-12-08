import os
import shutil
import subprocess
from pathlib import Path

import pytest

GIT_BASH = Path(r"C:\Program Files\Git\bin\bash.exe")
BASH = str(GIT_BASH) if GIT_BASH.is_file() else shutil.which("bash")
ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.skipif(BASH is None, reason="Bash is not installed")
@pytest.mark.parametrize("command", ["load", "load-bg"])
def test_load_arguments_reach_compose(command):
    script = (ROOT / "scripts" / "lab.sh").as_posix()
    if os.name == "nt":
        script = f"/{script[0].lower()}{script[2:]}"
    driver = r"""
docker() {
  if [[ $1 == inspect ]]; then return 1; fi
  if [[ $1 == compose && $2 != version ]]; then
    env | grep -E '^LOAD_(DURATION|RPS)='
  fi
  return 0
}
uv() { return 0; }
export -f docker uv
unset LOAD_DURATION LOAD_RPS
bash "$LAB_SCRIPT" "$LAB_COMMAND" 40m 35
"""
    env = dict(os.environ, LAB_SCRIPT=script, LAB_COMMAND=command)
    result = subprocess.run([BASH, "-c", driver], env=env, text=True, capture_output=True, check=True)
    assert "LOAD_DURATION=40m" in result.stdout
    assert "LOAD_RPS=35" in result.stdout
