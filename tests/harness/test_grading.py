import json

from swebench.harness.constants import (
    KEY_INSTANCE_ID,
    KEY_MODEL,
    KEY_PREDICTION,
    TestStatus,
)
from swesmith.harness import grading


def test_read_test_output(logs_run_evaluation):
    instance_id = "pandas-dev__pandas.95280573.pr_53652"
    test_output_path = logs_run_evaluation / instance_id / "test_output.txt"
    test_output, found = grading.read_test_output(test_output_path)
    assert found, "Test output should be found"
    expected = """\n+ pytest --disable-warnings --color=no --tb=no --verbose pandas/tests/indexing/test_datetime.py
[1/1] Generating write_version_file with a custom command
+ /opt/miniconda3/envs/testbed/bin/ninja
============================= test session starts ==============================
platform linux -- Python 3.10.16, pytest-8.3.5, pluggy-1.5.0 -- /opt/miniconda3/envs/testbed/bin/python
cachedir: .pytest_cache
hypothesis profile 'ci' -> deadline=None, suppress_health_check=[HealthCheck.too_slow, HealthCheck.differing_executors], database=DirectoryBasedExampleDatabase(PosixPath('/testbed/.hypothesis/examples'))
rootdir: /testbed
configfile: pyproject.toml
plugins: anyio-4.8.0, xdist-3.6.1, localserver-0.9.0.post0, cython-0.3.1, hypothesis-6.127.7, cov-6.0.0
collecting ... collected 11 items

pandas/tests/indexing/test_datetime.py::TestDatetimeIndex::test_get_loc_naive_dti_aware_str_deprecated PASSED
pandas/tests/indexing/test_datetime.py::TestDatetimeIndex::test_indexing_with_datetime_tz PASSED
pandas/tests/indexing/test_datetime.py::TestDatetimeIndex::test_indexing_fast_xs PASSED
pandas/tests/indexing/test_datetime.py::TestDatetimeIndex::test_consistency_with_tz_aware_scalar PASSED
pandas/tests/indexing/test_datetime.py::TestDatetimeIndex::test_indexing_with_datetimeindex_tz[setitem] PASSED
pandas/tests/indexing/test_datetime.py::TestDatetimeIndex::test_indexing_with_datetimeindex_tz[loc] PASSED
pandas/tests/indexing/test_datetime.py::TestDatetimeIndex::test_nanosecond_getitem_setitem_with_tz PASSED
pandas/tests/indexing/test_datetime.py::TestDatetimeIndex::test_getitem_str_slice_millisecond_resolution[DataFrame] PASSED
pandas/tests/indexing/test_datetime.py::TestDatetimeIndex::test_getitem_str_slice_millisecond_resolution[Series] PASSED
pandas/tests/indexing/test_datetime.py::TestDatetimeIndex::test_getitem_pyarrow_index[DataFrame] PASSED
pandas/tests/indexing/test_datetime.py::TestDatetimeIndex::test_getitem_pyarrow_index[Series] PASSED

------------------ generated xml file: /testbed/test-data.xml ------------------
============================= slowest 30 durations =============================
0.01s call     pandas/tests/indexing/test_datetime.py::TestDatetimeIndex::test_indexing_fast_xs
0.01s call     pandas/tests/indexing/test_datetime.py::TestDatetimeIndex::test_getitem_pyarrow_index[DataFrame]
0.01s call     pandas/tests/indexing/test_datetime.py::TestDatetimeIndex::test_nanosecond_getitem_setitem_with_tz
0.01s call     pandas/tests/indexing/test_datetime.py::TestDatetimeIndex::test_indexing_with_datetimeindex_tz[loc]

(26 durations < 0.005s hidden.  Use -vv to show these durations.)
============================== 11 passed in 0.10s ==============================\n"""
    assert test_output == expected


def test_get_eval_report(task_instance_path, logs_run_evaluation):
    instance_id = "pandas-dev__pandas.95280573.pr_53652"
    with open(task_instance_path) as f:
        task_instance = json.load(f)
    with open(logs_run_evaluation / instance_id / "report.json") as f:
        expected = json.load(f)
    del expected[KEY_MODEL]
    mock_prediction = {
        KEY_INSTANCE_ID: instance_id,
        KEY_PREDICTION: "example_patch",
    }
    report_map = grading.get_eval_report(
        mock_prediction,
        task_instance,
        logs_run_evaluation / instance_id / "test_output.txt",
    )
    assert report_map == expected


def test_get_valid_report(logs_run_validation):
    report = grading.get_valid_report(
        logs_run_validation / "test_output.txt",
        logs_run_validation / "test_output_pre_gold.txt",
        {"repo": "pandas-dev__pandas.95280573"},
    )
    with open(logs_run_validation / "report.json") as f:
        expected = json.load(f)
    assert report == expected


def test_get_eval_tests_report_basic():
    # Use the imported TestStatus
    gold_results = {
        "FAIL_TO_PASS": ["test1", "test2"],
        "PASS_TO_PASS": ["test3"],
        "FAIL_TO_FAIL": ["test4"],
        "PASS_TO_FAIL": ["test5"],
    }
    eval_status_map = {
        "test1": TestStatus.PASSED.value,  # should be f2p_success
        "test2": TestStatus.FAILED.value,  # should be f2p_failure
        "test3": TestStatus.PASSED.value,  # should be p2p_success
        "test4": TestStatus.PASSED.value,  # should be f2f_success (if calculate_to_fail)
        "test5": TestStatus.FAILED.value,  # should be p2f_failure (if calculate_to_fail)
    }
    # Test without calculate_to_fail
    report = grading.get_eval_tests_report(eval_status_map, gold_results)
    assert report["FAIL_TO_PASS"]["success"] == ["test1"]
    assert report["FAIL_TO_PASS"]["failure"] == ["test2"]
    assert report["PASS_TO_PASS"]["success"] == ["test3"]
    assert report["PASS_TO_PASS"]["failure"] == []
    # Test with calculate_to_fail
    report = grading.get_eval_tests_report(
        eval_status_map, gold_results, calculate_to_fail=True
    )
    assert report["FAIL_TO_FAIL"]["success"] == ["test4"]
    assert report["FAIL_TO_FAIL"]["failure"] == []
    assert report["PASS_TO_FAIL"]["success"] == []
    assert report["PASS_TO_FAIL"]["failure"] == ["test5"]


def test_eval_tests_report_passed_and_failed():
    sm = {
        "a": TestStatus.PASSED.value,
        "b": TestStatus.XFAIL.value,
        "c": TestStatus.FAILED.value,
        "d": TestStatus.ERROR.value,
    }
    # test_passed
    assert grading.test_passed("a", sm)
    assert grading.test_passed("b", sm)
    assert not grading.test_passed("c", sm)
    assert not grading.test_passed("d", sm)
    assert not grading.test_passed("e", sm)  # not in map
    # test_failed
    assert not grading.test_failed("a", sm)
    assert not grading.test_failed("b", sm)
    assert grading.test_failed("c", sm)
    assert grading.test_failed("d", sm)
    assert grading.test_failed("e", sm)  # not in map


def _write_test_log(path, body: str):
    from swesmith.constants import TEST_OUTPUT_END, TEST_OUTPUT_START

    path.write_text(f"+ : '{TEST_OUTPUT_START}'\n{body}\n+ : '{TEST_OUTPUT_END}'\n")
    return path


def test_get_eval_report_f2p_only_non_pytest_profile_and_no_mutation(
    tmp_path, monkeypatch
):
    import copy

    class _FakeGoProfile:
        def __init__(self):
            self._files = {
                "TestBug": ["pkg/foo_test.go"],
                "TestSameFile": ["pkg/foo_test.go"],
                "TestOtherFile": ["pkg/other_test.go"],
            }

        def get_test_files(self, instance: dict):
            f2p = sorted(
                {f for t in instance["FAIL_TO_PASS"] for f in self._files.get(t, [])}
            )
            p2p = sorted(
                {f for t in instance["PASS_TO_PASS"] for f in self._files.get(t, [])}
            )
            return f2p, p2p

        def log_parser(self, log: str):
            sm = {}
            for line in log.splitlines():
                parts = line.split()
                if len(parts) == 2 and parts[0] in ("PASS", "FAIL"):
                    sm[parts[1]] = (
                        TestStatus.PASSED.value
                        if parts[0] == "PASS"
                        else TestStatus.FAILED.value
                    )
            return sm

    monkeypatch.setattr(
        grading.registry, "get_from_inst", lambda _inst: _FakeGoProfile()
    )
    pred = {
        KEY_INSTANCE_ID: "org__repo.deadbeef.1",
        KEY_PREDICTION: "diff --git a/x b/x",
    }
    inst = {
        KEY_INSTANCE_ID: "org__repo.deadbeef.1",
        "repo": "org__repo.deadbeef",
        "FAIL_TO_PASS": ["TestBug"],
        "PASS_TO_PASS": ["TestSameFile", "TestOtherFile"],
    }
    orig = copy.deepcopy(inst)

    # Failing F2P test must fail grading (not get wiped to [] -> resolved=True).
    fail_log = _write_test_log(
        tmp_path / "fail.txt", "FAIL TestBug\nPASS TestSameFile\n"
    )
    rep_fail = grading.get_eval_report(pred, inst, fail_log, f2p_only=True)
    assert rep_fail["resolved"] is False
    assert rep_fail["tests_status"]["FAIL_TO_PASS"]["failure"] == ["TestBug"]
    assert inst == orig

    # Passing F2P + same-file P2P succeeds while unrun other-file P2P is filtered out.
    pass_log = _write_test_log(
        tmp_path / "pass.txt", "PASS TestBug\nPASS TestSameFile\n"
    )
    rep_pass = grading.get_eval_report(pred, inst, pass_log, f2p_only=True)
    assert rep_pass["resolved"] is True
    assert rep_pass["tests_status"]["PASS_TO_PASS"]["success"] == ["TestSameFile"]
    assert rep_pass["tests_status"]["PASS_TO_PASS"]["failure"] == []
    assert inst == orig

    # Unrelated other-file P2P failing in the log must still be excluded when f2p_only=True.
    other_fail_log = _write_test_log(
        tmp_path / "other_fail.txt",
        "PASS TestBug\nPASS TestSameFile\nFAIL TestOtherFile\n",
    )
    rep_other = grading.get_eval_report(pred, inst, other_fail_log, f2p_only=True)
    assert rep_other["resolved"] is True
    assert rep_other["tests_status"]["PASS_TO_PASS"]["success"] == ["TestSameFile"]
    assert rep_other["tests_status"]["PASS_TO_PASS"]["failure"] == []
    assert inst == orig

    # Same-file P2P missing from test output (e.g., deleted/skipped test) fails grading.
    missing_p2p_log = _write_test_log(tmp_path / "missing_p2p.txt", "PASS TestBug\n")
    rep_missing = grading.get_eval_report(pred, inst, missing_p2p_log, f2p_only=True)
    assert rep_missing["resolved"] is False
    assert rep_missing["tests_status"]["PASS_TO_PASS"]["failure"] == ["TestSameFile"]

    # Empty test output (compile/syntax failure) fails grading.
    empty_log = _write_test_log(tmp_path / "empty.txt", "")
    rep_empty = grading.get_eval_report(pred, inst, empty_log, f2p_only=True)
    assert rep_empty["resolved"] is False
    assert rep_empty["tests_status"]["FAIL_TO_PASS"]["failure"] == ["TestBug"]


def test_get_eval_report_f2p_only_disjoint_p2p_fast_path(tmp_path, monkeypatch):
    class _CountingGoProfile:
        def __init__(self):
            self.calls = 0

        def get_test_files(self, instance: dict):
            self.calls += 1
            f2p = ["pkg/foo_test.go"] if instance["FAIL_TO_PASS"] else []
            p2p = ["pkg/other_test.go"] if instance["PASS_TO_PASS"] else []
            return f2p, p2p

        def log_parser(self, log: str):
            sm = {}
            for line in log.splitlines():
                parts = line.split()
                if len(parts) == 2 and parts[0] in ("PASS", "FAIL"):
                    sm[parts[1]] = (
                        TestStatus.PASSED.value
                        if parts[0] == "PASS"
                        else TestStatus.FAILED.value
                    )
            return sm

    profile = _CountingGoProfile()
    monkeypatch.setattr(grading.registry, "get_from_inst", lambda _inst: profile)
    pred = {
        KEY_INSTANCE_ID: "org__repo.deadbeef.1",
        KEY_PREDICTION: "diff --git a/x b/x",
    }
    inst = {
        KEY_INSTANCE_ID: "org__repo.deadbeef.1",
        "repo": "org__repo.deadbeef",
        "FAIL_TO_PASS": ["TestBug"],
        "PASS_TO_PASS": [f"TestOther{i}" for i in range(200)],
    }
    log_path = _write_test_log(
        tmp_path / "disjoint.txt", "PASS TestBug\nFAIL TestOther0\n"
    )
    rep = grading.get_eval_report(pred, inst, log_path, f2p_only=True)
    assert rep["resolved"] is True
    assert rep["tests_status"]["PASS_TO_PASS"] == {"success": [], "failure": []}
    # Only 1 initial get_test_files(inst) + 1 empty probe; 0 per-test calls over the 200 P2P tests.
    assert profile.calls == 2


def test_get_eval_report_f2p_only_pytest_and_mido_prefix_profiles(
    tmp_path, monkeypatch
):
    from swesmith.profiles.python import MidoA0158ff9, PythonProfile

    pred = {
        KEY_INSTANCE_ID: "mido__mido.a0158ff9.1",
        KEY_PREDICTION: "diff --git a/x b/x",
    }

    # MidoA0158ff9 strips "../dev/" in get_test_files, so test names do not start with f2p_files.
    mido = MidoA0158ff9()
    monkeypatch.setattr(grading.registry, "get_from_inst", lambda _inst: mido)
    mido_inst = {
        KEY_INSTANCE_ID: "mido__mido.a0158ff9.1",
        "repo": mido.repo_name,
        "FAIL_TO_PASS": ["../dev/tests/test_ports.py::test_bug"],
        "PASS_TO_PASS": [
            "../dev/tests/test_ports.py::test_ok",
            "../dev/tests/test_other.py::test_other",
        ],
    }
    mido_log = _write_test_log(
        tmp_path / "mido.txt",
        "../dev/tests/test_ports.py::test_bug FAILED\n"
        "../dev/tests/test_ports.py::test_ok PASSED\n",
    )
    rep_mido = grading.get_eval_report(pred, mido_inst, mido_log, f2p_only=True)
    assert rep_mido["resolved"] is False
    assert rep_mido["tests_status"]["FAIL_TO_PASS"]["failure"] == [
        "../dev/tests/test_ports.py::test_bug"
    ]
    assert rep_mido["tests_status"]["PASS_TO_PASS"]["success"] == [
        "../dev/tests/test_ports.py::test_ok"
    ]

    # Unrelated Mido P2P failing in the log must be excluded under f2p_only=True.
    mido_other_fail_log = _write_test_log(
        tmp_path / "mido_other_fail.txt",
        "../dev/tests/test_ports.py::test_bug PASSED\n"
        "../dev/tests/test_ports.py::test_ok PASSED\n"
        "../dev/tests/test_other.py::test_other FAILED\n",
    )
    rep_mido_pass = grading.get_eval_report(
        pred, mido_inst, mido_other_fail_log, f2p_only=True
    )
    assert rep_mido_pass["resolved"] is True
    assert rep_mido_pass["tests_status"]["PASS_TO_PASS"]["success"] == [
        "../dev/tests/test_ports.py::test_ok"
    ]
    assert rep_mido_pass["tests_status"]["PASS_TO_PASS"]["failure"] == []

    # Standard pytest profile must not collide on path prefixes (test_a.py vs test_a.py_extra.py).
    class _SimplePyProfile(PythonProfile):
        owner: str = "org"
        repo: str = "repo"
        commit: str = "deadbeef"

    monkeypatch.setattr(
        grading.registry, "get_from_inst", lambda _inst: _SimplePyProfile()
    )
    py_inst = {
        KEY_INSTANCE_ID: "org__repo.deadbeef.1",
        "repo": "org__repo.deadbeef",
        "FAIL_TO_PASS": ["tests/test_a.py::test_bug"],
        "PASS_TO_PASS": [
            "tests/test_a.py::test_ok",
            "tests/test_a.py_extra.py::test_unrelated",
        ],
    }
    py_log = _write_test_log(
        tmp_path / "py.txt",
        "tests/test_a.py::test_bug PASSED\n"
        "tests/test_a.py::test_ok PASSED\n"
        "tests/test_a.py_extra.py::test_unrelated FAILED\n",
    )
    rep_py = grading.get_eval_report(pred, py_inst, py_log, f2p_only=True)
    assert rep_py["resolved"] is True
    assert rep_py["tests_status"]["PASS_TO_PASS"]["success"] == [
        "tests/test_a.py::test_ok"
    ]
    assert rep_py["tests_status"]["PASS_TO_PASS"]["failure"] == []


def test_get_eval_report_f2p_only_vitest_file_prefixed_p2p(tmp_path, monkeypatch):
    from swesmith.profiles.javascript import parse_log_vitest

    class _FakeVitestProfile:
        def get_test_files(self, instance: dict):
            exts = (".test.js", ".spec.js", ".test.ts", ".spec.ts")
            f2p = [t for t in instance["FAIL_TO_PASS"] if t.endswith(exts)]
            p2p = [t for t in instance["PASS_TO_PASS"] if t.endswith(exts)]
            return f2p, p2p

        def log_parser(self, log: str):
            return parse_log_vitest(log)

    monkeypatch.setattr(
        grading.registry, "get_from_inst", lambda _inst: _FakeVitestProfile()
    )
    pred = {
        KEY_INSTANCE_ID: "sveltejs__svelte.6c9717a9.1",
        KEY_PREDICTION: "diff --git a/x b/x",
    }
    inst = {
        KEY_INSTANCE_ID: "sveltejs__svelte.6c9717a9.1",
        "repo": "sveltejs__svelte.6c9717a9",
        "FAIL_TO_PASS": ["tests/a.test.js"],
        "PASS_TO_PASS": [
            "tests/a.test.js > suite > stable",
            "tests/a.test.js ❯ suite ❯ stable_v2",
            "tests/a.test.js_extra.js > suite > unrelated",
            "tests/b.test.js > suite > other",
        ],
    }

    # Missing same-file Vitest P2P subtest must fail grading, not be discarded.
    missing_log = _write_test_log(
        tmp_path / "vitest_missing.txt",
        "✓ tests/a.test.js (2 tests)\n✓ tests/a.test.js ❯ suite ❯ stable_v2\n",
    )
    rep_missing = grading.get_eval_report(pred, inst, missing_log, f2p_only=True)
    assert rep_missing["resolved"] is False
    assert rep_missing["tests_status"]["PASS_TO_PASS"]["failure"] == [
        "tests/a.test.js > suite > stable"
    ]
    assert rep_missing["tests_status"]["PASS_TO_PASS"]["success"] == [
        "tests/a.test.js ❯ suite ❯ stable_v2"
    ]

    # Passing same-file Vitest P2P cases resolve cleanly while sibling/other files stay excluded.
    pass_log = _write_test_log(
        tmp_path / "vitest_pass.txt",
        "✓ tests/a.test.js (2 tests)\n"
        "✓ tests/a.test.js > suite > stable\n"
        "✓ tests/a.test.js ❯ suite ❯ stable_v2\n"
        "✗ tests/a.test.js_extra.js > suite > unrelated\n"
        "✗ tests/b.test.js > suite > other\n",
    )
    rep_pass = grading.get_eval_report(pred, inst, pass_log, f2p_only=True)
    assert rep_pass["resolved"] is True
    assert rep_pass["tests_status"]["PASS_TO_PASS"]["success"] == [
        "tests/a.test.js > suite > stable",
        "tests/a.test.js ❯ suite ❯ stable_v2",
    ]
    assert rep_pass["tests_status"]["PASS_TO_PASS"]["failure"] == []
