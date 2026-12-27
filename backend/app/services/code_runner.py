from __future__ import annotations

import json
import os
import sqlite3
import subprocess
import sys
import tempfile
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from sqlalchemy.orm import Session

from app.models.db_models import OAProblem


MAX_OUTPUT_CHARS = 8192
MAX_SQL_TIME_SECONDS = 2.0


@dataclass
class RunResult:
    stdout: str
    stderr: str
    exit_code: int
    runtime_ms: float
    timed_out: bool = False


class CodeRunner(ABC):
    """Pluggable interface so a sandboxed runner (Piston/Judge0/Docker) can replace the local runner later."""

    @abstractmethod
    def run(self, code: str, stdin: str, timeout: float = 3.0) -> RunResult:
        raise NotImplementedError


class LocalSubprocessPythonRunner(CodeRunner):
    """Local-only Python runner using a clean temp directory, minimal env, output cap, and timeout.

    Note: Python's `resource` memory-limit module does not exist on Windows.
    Never enable ENABLE_CODE_RUNNER=true on an untrusted public server.
    """

    def run(self, code: str, stdin: str, timeout: float = 3.0) -> RunResult:
        start = time.perf_counter()
        with tempfile.TemporaryDirectory(prefix="oa_run_") as tmpdir:
            script_path = Path(tmpdir) / "solution.py"
            script_path.write_text(code, encoding="utf-8")

            # Clean minimal environment — do NOT leak app secrets or JWT_SECRET
            safe_env: dict[str, str] = {"PYTHONIOENCODING": "utf-8", "PYTHONDONTWRITEBYTECODE": "1"}
            for key in ("SYSTEMROOT", "WINDIR", "PATH", "TEMP", "TMP"):
                if key in os.environ:
                    safe_env[key] = os.environ[key]

            try:
                proc = subprocess.run(
                    [sys.executable, "-I", str(script_path)],
                    input=stdin,
                    capture_output=True,
                    text=True,
                    timeout=timeout,
                    cwd=tmpdir,
                    env=safe_env,
                )
                elapsed_ms = (time.perf_counter() - start) * 1000.0
                return RunResult(
                    stdout=(proc.stdout or "")[:MAX_OUTPUT_CHARS],
                    stderr=(proc.stderr or "")[:MAX_OUTPUT_CHARS],
                    exit_code=proc.returncode,
                    runtime_ms=round(elapsed_ms, 2),
                    timed_out=False,
                )
            except subprocess.TimeoutExpired:
                elapsed_ms = (time.perf_counter() - start) * 1000.0
                return RunResult(
                    stdout="",
                    stderr=f"Time Limit Exceeded ({timeout:.1f}s limit).",
                    exit_code=-1,
                    runtime_ms=round(elapsed_ms, 2),
                    timed_out=True,
                )
            except Exception as exc:
                elapsed_ms = (time.perf_counter() - start) * 1000.0
                return RunResult(
                    stdout="",
                    stderr=str(exc)[:MAX_OUTPUT_CHARS],
                    exit_code=-1,
                    runtime_ms=round(elapsed_ms, 2),
                    timed_out=False,
                )


def run_sql_test(query: str, schema_sql: str, seed_sql: str, timeout: float = MAX_SQL_TIME_SECONDS) -> dict[str, Any]:
    """Execute a read-only SQL query against an isolated in-memory SQLite database."""
    stripped = (query or "").strip()
    # Allow comments then SELECT/WITH only
    lines = [ln for ln in stripped.splitlines() if not ln.strip().startswith("--")]
    body = "\n".join(lines).strip()
    if not body:
        return {"rows": [], "error": "Query is empty.", "runtime_ms": 0.0}
    first_word = body.split(None, 1)[0].upper()
    if first_word not in {"SELECT", "WITH"}:
        return {"rows": [], "error": "Only SELECT / WITH read-only queries are allowed.", "runtime_ms": 0.0}

    start = time.perf_counter()
    conn = sqlite3.connect(":memory:")
    try:
        conn.executescript(schema_sql)
        conn.executescript(seed_sql)
        deadline = time.monotonic() + timeout

        def progress_handler() -> int:
            return 1 if time.monotonic() > deadline else 0

        conn.set_progress_handler(progress_handler, 1000)
        cursor = conn.execute(stripped)
        rows = cursor.fetchmany(200)
        elapsed_ms = (time.perf_counter() - start) * 1000.0
        return {"rows": [list(r) for r in rows], "error": None, "runtime_ms": round(elapsed_ms, 2)}
    except sqlite3.OperationalError as exc:
        elapsed_ms = (time.perf_counter() - start) * 1000.0
        msg = "Query timed out." if "interrupted" in str(exc).lower() else str(exc)
        return {"rows": [], "error": msg, "runtime_ms": round(elapsed_ms, 2)}
    except Exception as exc:
        elapsed_ms = (time.perf_counter() - start) * 1000.0
        return {"rows": [], "error": str(exc), "runtime_ms": round(elapsed_ms, 2)}
    finally:
        conn.close()


def evaluate_problem_tests(
    *,
    language: str,
    code: str,
    tests_json: dict[str, Any],
    include_hidden: bool,
    timeout: float = 3.0,
    runner: CodeRunner | None = None,
) -> dict[str, Any]:
    """Run sample (or sample+hidden) tests for a Python or SQL OA problem."""
    sample_tests = list(tests_json.get("sample") or [])
    hidden_tests = list(tests_json.get("hidden") or []) if include_hidden else []
    selected = [(False, tc) for tc in sample_tests] + [(True, tc) for tc in hidden_tests]

    results: list[dict[str, Any]] = []
    passed = 0
    total_runtime = 0.0

    if language == "sql":
        schema_sql = str(tests_json.get("schema_sql") or "")
        for idx, (is_hidden, tc) in enumerate(selected, start=1):
            out = run_sql_test(code, schema_sql, str(tc.get("seed_sql") or ""), timeout=min(timeout, 2.0))
            expected_rows = tc.get("expected_rows") or []
            actual_rows = out["rows"]
            ok = out["error"] is None and actual_rows == expected_rows
            if ok:
                passed += 1
            total_runtime += out["runtime_ms"]
            results.append(
                {
                    "index": idx,
                    "hidden": is_hidden,
                    "passed": ok,
                    "runtime_ms": out["runtime_ms"],
                    "error": out["error"],
                    "expected": None if is_hidden else json.dumps(expected_rows),
                    "actual": None if is_hidden else json.dumps(actual_rows),
                }
            )
    else:
        py_runner = runner or LocalSubprocessPythonRunner()
        for idx, (is_hidden, tc) in enumerate(selected, start=1):
            res = py_runner.run(code, str(tc.get("input") or ""), timeout=timeout)
            expected = str(tc.get("expected") or "").strip().replace("\r\n", "\n")
            actual = res.stdout.strip().replace("\r\n", "\n")
            ok = (res.exit_code == 0) and (not res.timed_out) and (actual == expected)
            if ok:
                passed += 1
            total_runtime += res.runtime_ms
            results.append(
                {
                    "index": idx,
                    "hidden": is_hidden,
                    "passed": ok,
                    "runtime_ms": res.runtime_ms,
                    "timed_out": res.timed_out,
                    "error": res.stderr.strip() or None if (res.exit_code != 0 or res.timed_out) else None,
                    "expected": None if is_hidden else expected,
                    "actual": None if is_hidden else actual,
                }
            )

    return {
        "passed": passed,
        "total": len(selected),
        "all_passed": passed == len(selected) and len(selected) > 0,
        "runtime_ms": round(total_runtime, 2),
        "results": results,
    }


def seed_oa_problems(db: Session, json_path: Path) -> int:
    """Idempotently load original OA problems from data/oa_problems.json into the DB."""
    if not json_path.exists():
        return 0
    items = json.loads(json_path.read_text(encoding="utf-8"))
    existing = {p.slug: p for p in db.query(OAProblem).all()}
    added = 0
    for item in items:
        slug = item["slug"]
        tests_payload = dict(item["tests"])
        tests_payload["language"] = item.get("language", "python")
        tests_payload["constraints"] = item.get("constraints", "")
        tests_payload["examples"] = item.get("examples", [])
        if slug in existing:
            p = existing[slug]
            p.title = item["title"]
            p.difficulty = item["difficulty"]
            p.topics = item["topics"]
            p.company_tag = item.get("company_tag")
            p.statement = item["statement"]
            p.starter_code = item["starter_code"]
            p.tests_json = tests_payload
        else:
            db.add(
                OAProblem(
                    slug=slug,
                    title=item["title"],
                    difficulty=item["difficulty"],
                    topics=item["topics"],
                    company_tag=item.get("company_tag"),
                    statement=item["statement"],
                    starter_code=item["starter_code"],
                    tests_json=tests_payload,
                )
            )
            added += 1
    db.commit()
    return added


def score_problem_relevance(problem: OAProblem, jd_skills_or_topics: list[str]) -> tuple[int, list[str]]:
    if not jd_skills_or_topics:
        return 0, []
    lower_jd = " ".join(jd_skills_or_topics).lower()
    matched: list[str] = []
    score = 0
    for topic in (problem.topics or []):
        tl = topic.lower()
        if tl in lower_jd or (tl == "sql" and any(k in lower_jd for k in ("postgres", "mysql", "data", "analytics", "snowflake", "dbt"))):
            matched.append(topic)
            score += 3 if tl == "sql" else 2
        elif tl in {"arrays", "hash-maps", "strings", "two-pointers", "sorting"} and any(k in lower_jd for k in ("python", "software", "backend", "algorithm", "dsa")):
            matched.append(topic)
            score += 1
    return score, matched
