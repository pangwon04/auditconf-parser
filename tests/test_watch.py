"""engine.watch: 교환 디렉터리의 작업을 처리하고 done을 쓴다."""
import json
import sys
from pathlib import Path

from engine import watch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "examples"))
import make_demo  # noqa: E402

DEPOSITS = [("기업자유예금", "11122233344455", "(KRW)1,234,567,890 ()", "0.1", "20251220", "00000000")]


def _job_dir(root: Path, name: str) -> Path:
    d = root / name
    (d / "in").mkdir(parents=True)
    make_demo.bank_pdf(d / "in" / "1.pdf", "가상은행", DEPOSITS)
    (d / "job.json").write_text(json.dumps({
        "schema_version": "1", "job_id": name,
        "inputs": [{"file_id": "f1", "path": "in/1.pdf", "name": "가상은행_회신.pdf"}],
        "output": {"result_json": "result.json", "result_xlsx": "result.xlsx"},
    }), encoding="utf-8")
    return d


def test_pending_skips_done_and_incomplete(tmp_path):
    a = _job_dir(tmp_path, "a")
    (tmp_path / "b").mkdir()                       # job.json이 아직 없음
    c = _job_dir(tmp_path, "c")
    (c / "done").write_text("0")
    assert watch.pending(tmp_path) == [a]


def test_run_one_writes_result_and_done(tmp_path):
    d = _job_dir(tmp_path, "job-1")
    assert watch.run_one(d, timeout=120) == 0
    assert (d / "done").read_text() == "0"
    r = json.loads((d / "result.json").read_text(encoding="utf-8"))
    assert (r["job_id"], r["status"]) == ("job-1", "ok")
    assert (d / "result.xlsx").read_bytes()[:2] == b"PK"


def test_timeout_writes_failed_result(tmp_path):
    d = _job_dir(tmp_path, "slow")
    assert watch.run_one(d, timeout=0) == watch.TIMEOUT_EXIT
    r = json.loads((d / "result.json").read_text(encoding="utf-8"))
    assert (r["job_id"], r["status"]) == ("slow", "failed")
    assert (d / "done").read_text() == str(watch.TIMEOUT_EXIT)
