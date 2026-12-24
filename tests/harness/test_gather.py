import json
from unittest.mock import patch

import pytest
from swebench.harness.constants import FAIL_TO_PASS, PASS_TO_FAIL, PASS_TO_PASS

from swesmith.harness import gather, grading


def _gather(tmp_path, report, **kwargs):
    folder = tmp_path / "example"
    folder.mkdir()
    (folder / "report.json").write_text(json.dumps(report))
    (folder / "patch.diff").write_text("synthetic patch")
    # Stop as soon as the instance is built, before repository operations.
    with patch.object(
        gather.registry, "get_from_inst", side_effect=StopIteration
    ) as lookup:
        try:
            result = gather.process_instance(
                folder.name, tmp_path, False, False, False, **kwargs
            )
        except StopIteration:
            return lookup.call_args.args[0]
        assert result == ([], set(), {"new_tasks": 0, "skipped": 1})
        lookup.assert_not_called()
        return None


def test_gather_accepts_local_validation_report(tmp_path, logs_run_validation):
    report = json.loads((logs_run_validation / "report.json").read_text())
    instance = _gather(tmp_path, report)
    assert instance[FAIL_TO_PASS] == report[FAIL_TO_PASS]
    assert instance[PASS_TO_PASS] == report[PASS_TO_PASS]


def test_baseline_first_gathers_the_same_broken_tests(tmp_path, logs_run_validation):
    expected = json.loads((logs_run_validation / "report.json").read_text())
    report = grading.get_valid_report(
        logs_run_validation / "test_output_pre_gold.txt",
        logs_run_validation / "test_output.txt",
        {"repo": "pandas-dev__pandas.95280573"},
    )
    instance = _gather(tmp_path, report, baseline_first=True)
    assert instance[FAIL_TO_PASS] == expected[FAIL_TO_PASS]
    assert instance[PASS_TO_PASS] == expected[PASS_TO_PASS]


@pytest.mark.parametrize("baseline_first", [False, True])
def test_gather_uses_the_configured_log_order(tmp_path, baseline_first):
    report = {FAIL_TO_PASS: ["a"], PASS_TO_FAIL: ["b"], PASS_TO_PASS: ["c"]}
    instance = _gather(tmp_path, report, baseline_first=baseline_first)
    assert instance[FAIL_TO_PASS] == (["b"] if baseline_first else ["a"])


@pytest.mark.parametrize("baseline_first", [False, True])
def test_gather_ignores_changes_in_the_opposite_direction(tmp_path, baseline_first):
    report = {FAIL_TO_PASS: [], PASS_TO_FAIL: [], PASS_TO_PASS: ["stable"]}
    report[FAIL_TO_PASS if baseline_first else PASS_TO_FAIL] = ["unrelated"]
    assert _gather(tmp_path, report, baseline_first=baseline_first) is None


@pytest.mark.parametrize(
    "report", [{"timed_out": True}, {FAIL_TO_PASS: ["a"], PASS_TO_PASS: []}]
)
def test_gather_skips_incomplete_validation(tmp_path, report):
    assert _gather(tmp_path, report) is None
