"""교환 디렉터리 감시기 (parser 컨테이너 진입점).

    python -m engine.watch <교환 루트>

backend가 `<루트>/<작업 id>/`에 입력 PDF와 job.json을 두면 engine.job으로 처리하고,
끝나면 같은 디렉터리에 `done`(engine.job 종료 코드)을 쓴다. backend는 `done`을 보고 결과를 가져간다.

- 작업마다 새 프로세스로 돌리고 시간 제한(환경변수 AUDITCONF_JOB_TIMEOUT초, 기본 300)을 넘기면 끊는다.
  끊긴 작업에는 status=failed인 result.json을 대신 쓴다.
- 링크·일반 파일이 아닌 job.json은 건드리지 않는다.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

from . import __version__ as ENGINE_VERSION

TIMEOUT_EXIT = 124


def pending(root: Path) -> list[Path]:
    """job.json은 있고 done은 아직 없는 작업 디렉터리(이름 순)."""
    out = []
    for d in sorted(root.iterdir()):
        job = d / "job.json"
        if d.is_dir() and not d.is_symlink() and job.is_file() and not job.is_symlink() and not (d / "done").exists():
            out.append(d)
    return out


def _timeout_result(d: Path, seconds: int) -> None:
    try:
        job_id = str(json.loads((d / "job.json").read_text(encoding="utf-8")).get("job_id", ""))
    except (OSError, ValueError):
        job_id = ""
    (d / "result.json").write_text(json.dumps({
        "schema_version": "1", "job_id": job_id, "engine_version": ENGINE_VERSION, "status": "failed",
        "error": f"처리 시간 {seconds}초를 넘겨 중단했습니다.", "project": "", "expect": {},
        "counts": {"error": 0, "review": 0, "info": 0}, "documents": [], "issues": [],
    }, ensure_ascii=False), encoding="utf-8")


def run_one(d: Path, timeout: int) -> int:
    try:
        code = subprocess.run([sys.executable, "-m", "engine.job", str(d / "job.json")], timeout=timeout).returncode
    except subprocess.TimeoutExpired:
        _timeout_result(d, timeout)
        code = TIMEOUT_EXIT
    tmp = d / "done.tmp"
    tmp.write_text(str(code), encoding="ascii")
    tmp.replace(d / "done")   # backend가 반쯤 쓴 done을 읽지 않게
    return code


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 1:
        print("사용법: python -m engine.watch <교환 루트>", file=sys.stderr)
        return 2
    root = Path(argv[0])
    timeout = int(os.environ.get("AUDITCONF_JOB_TIMEOUT", "300"))
    print(f"감시 시작: {root} (작업당 {timeout}초)", flush=True)
    while True:
        for d in pending(root):
            code = run_one(d, timeout)
            print(f"{d.name}: 종료 코드 {code}", flush=True)
        time.sleep(0.5)


if __name__ == "__main__":
    sys.exit(main())
