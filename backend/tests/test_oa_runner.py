from __future__ import annotations

import json
from app.core.config import get_settings
from app.services.code_runner import LocalSubprocessPythonRunner, evaluate_problem_tests, run_sql_test


def test_oa_problems_dataset_has_15_original_problems():
    data = json.loads(get_settings().oa_problems_path.read_text(encoding="utf-8"))
    assert len(data) == 15
    sql_count = sum(1 for p in data if p.get("language") == "sql")
    py_count = sum(1 for p in data if p.get("language") == "python")
    assert sql_count == 3
    assert py_count == 12
    assert len({p["slug"] for p in data}) == 15


def test_python_runner_pass_wrong_runtime_and_timeout():
    runner = LocalSubprocessPythonRunner()
    tests = {
        "sample": [{"input": "3 -5 2 4 -1\n", "expected": "-2"}],
        "hidden": [{"input": "4 2 1\n", "expected": "0"}],
    }

    # Passing solution
    ok_code = (
        "import sys\n"
        "nums = [int(x) for x in sys.stdin.read().split()]\n"
        "cur = best = 0\n"
        "for n in nums:\n"
        "    cur += n\n"
        "    best = min(best, cur)\n"
        "print(best)\n"
    )
    ok_res = evaluate_problem_tests(language="python", code=ok_code, tests_json=tests, include_hidden=True, timeout=2.5, runner=runner)
    assert ok_res["all_passed"] is True
    assert ok_res["passed"] == 2

    # Wrong answer
    wrong_res = evaluate_problem_tests(language="python", code="print(999)\n", tests_json=tests, include_hidden=False, timeout=2.5, runner=runner)
    assert wrong_res["all_passed"] is False
    assert wrong_res["passed"] == 0

    # Runtime error
    err_res = evaluate_problem_tests(language="python", code="1/0\n", tests_json=tests, include_hidden=False, timeout=2.5, runner=runner)
    assert err_res["all_passed"] is False
    assert "ZeroDivisionError" in (err_res["results"][0]["error"] or "")

    # Infinite loop stopped by timeout
    loop_res = runner.run("while True:\n    pass\n", "", timeout=1.0)
    assert loop_res.timed_out is True
    assert "Time Limit Exceeded" in loop_res.stderr


def test_sql_runner_valid_invalid_and_blocks_writes():
    schema = "CREATE TABLE employees (id INT, name TEXT, dept TEXT, salary INT);"
    seed = "INSERT INTO employees VALUES (1,'A','Data',90000),(2,'B','Data',60000),(3,'C','Ops',50000);"

    good = run_sql_test(
        "SELECT dept, SUM(salary) AS total_salary FROM employees GROUP BY dept HAVING SUM(salary) > 120000 ORDER BY total_salary DESC;",
        schema,
        seed,
    )
    assert good["error"] is None
    assert good["rows"] == [["Data", 150000]]

    blocked = run_sql_test("DROP TABLE employees;", schema, seed)
    assert blocked["error"] is not None
    assert "read-only" in blocked["error"].lower()
