import pytest
from swesmith.constants import ENV_NAME
from unittest.mock import patch, MagicMock, mock_open
from pathlib import Path
from time import process_time

# Mock docker import
with patch("docker.from_env", return_value=MagicMock()):
    from swesmith.profiles.python import PythonProfile, Addict75284f95, AutogradAc044f0d
    from swesmith.profiles import registry


def test_python_profile_defaults():
    """Test PythonProfile default values"""
    profile = PythonProfile()

    assert profile.python_version == "3.10"
    assert profile.install_cmds == ["python -m pip install -e ."]
    assert profile.test_cmd == (
        "source /opt/miniconda3/bin/activate; "
        f"conda activate {ENV_NAME}; "
        "pytest --disable-warnings --color=no --tb=no --verbose"
    )


def test_python_profile_build_image():
    """Test PythonProfile.build_image method"""
    profile = Addict75284f95()

    mock_env_yml_content = "name: test_env\ndependencies:\n  - python=3.10"

    m = mock_open(read_data=mock_env_yml_content)
    with (
        patch("builtins.open", m),
        patch("swesmith.profiles.python.get_dockerfile_env", return_value="FROM test"),
        patch("pathlib.Path.mkdir"),
        patch("subprocess.run") as mock_run,
    ):
        profile.build_image()

        # Verify docker build was called via subprocess
        mock_run.assert_called_once()
        build_cmd = mock_run.call_args.args[0]
        assert "docker build" in build_cmd
        assert profile.image_name in build_cmd

        # Verify that the Dockerfile was written via open()
        m.assert_called()
        written_content = ""
        for c in m().write.call_args_list:
            written_content += c.args[0]


def test_python_profile_log_parser():
    """Test PythonProfile.log_parser method"""
    profile = PythonProfile()

    log = """
test_file1.py PASSED
test_file2.py FAILED
test_file3.py SKIPPED
"""

    result = profile.log_parser(log)

    assert result["test_file1.py"] == "PASSED"
    assert result["test_file2.py"] == "FAILED"
    assert result["test_file3.py"] == "SKIPPED"


def test_python_profile_log_parser_preserves_parameter_ids():
    log = """
test_parse.py::test_value[bad input] FAILED                             [ 33%]
test_parse.py::test_value[input FAILED validation] PASSED               [ 66%]
test_parse.py::test_value[[1, 2]] SKIPPED (unsupported)                 [100%]
test_parse.py::test_value[[x] FAILED [y]] PASSED                        [1/2]
test_parse.py::test_value[[x] SKIPPED (y)] PASSED                       290.2us
test_parse.py::test_value[raw ] XFAIL (] PASSED                          [100%]
FAILED test_parse.py::test_value[bad input] - AssertionError
"""

    assert PythonProfile().log_parser(log) == {
        "test_parse.py::test_value[bad input]": "FAILED",
        "test_parse.py::test_value[input FAILED validation]": "PASSED",
        "test_parse.py::test_value[[1, 2]]": "SKIPPED",
        "test_parse.py::test_value[[x] FAILED [y]]": "PASSED",
        "test_parse.py::test_value[[x] SKIPPED (y)]": "PASSED",
        "test_parse.py::test_value[raw ] XFAIL (]": "PASSED",
    }


def test_python_profile_log_parser_ignores_statuses_in_reasons():
    log = """
test_a.py::test_s[p] SKIPPED (see [123] FAILED on py310) [  9%]
test_a.py::test_x[p] XFAIL (bug [456] PASSED on py311) [ 27%]
test_a.py::test_x[a b] XFAIL (issue [789] ERROR in ci)
test_a.py::test_s[a b] SKIPPED (see [123] SKIPPED (nested)) [4/4]
tests/[1]/test_a.py::test_x XFAIL (see [123] SKIPPED (nested))
test_a.py::test_z[a] SKIPPED (unexpected ] XFAIL (nested))
"""

    assert PythonProfile().log_parser(log) == {
        "test_a.py::test_s[p]": "SKIPPED",
        "test_a.py::test_x[p]": "XFAIL",
        "test_a.py::test_x[a b]": "XFAIL",
        "test_a.py::test_s[a b]": "SKIPPED",
        "tests/[1]/test_a.py::test_x": "XFAIL",
        "test_a.py::test_z[a]": "SKIPPED",
    }


def test_python_profile_log_parser_wrapped_reasons():
    log = """
test_a.py::test_skip SKIPPED (this platform does not support the
required feature)                                                       [ 50%]
test_a.py::test_x[two words] XFAIL (waiting for an upstream fix
before trying again)                                                    [100%]
test_a.py::test_y[raw ] XFAIL (] SKIPPED (see [123] XFAIL (nested)
on this platform)
"""

    assert PythonProfile().log_parser(log) == {
        "test_a.py::test_skip": "SKIPPED",
        "test_a.py::test_x[two words]": "XFAIL",
        "test_a.py::test_y[raw ] XFAIL (]": "SKIPPED",
    }


def test_python_profile_log_parser_reasons_in_parameter_ids():
    log = """
test_a.py::test_x[input [x] XFAIL (case)] SKIPPED (not supported) [100%]
test_a.py::test_y[a SKIPPED (b)] XFAIL (known issue)
test_a.py::test_z[a] XFAIL (b)] SKIPPED (see [123] XFAIL (nested))
test_a.py::test_u[raw ] XFAIL (] SKIPPED (not supported)
"""

    assert PythonProfile().log_parser(log) == {
        "test_a.py::test_x[input [x] XFAIL (case)]": "SKIPPED",
        "test_a.py::test_y[a SKIPPED (b)]": "XFAIL",
        "test_a.py::test_z[a] XFAIL (b)]": "SKIPPED",
        "test_a.py::test_u[raw ] XFAIL (]": "SKIPPED",
    }


def test_python_profile_log_parser_setup_and_teardown_errors():
    log = """
test_a.py::test_setup[a b] ERROR [ 50%]
test_a.py::test_teardown[c d] PASSED [100%]
test_a.py::test_teardown[c d] ERROR [100%]
"""

    assert PythonProfile().log_parser(log) == {
        "test_a.py::test_setup[a b]": "ERROR",
        "test_a.py::test_teardown[c d]": "ERROR",
    }


def test_python_profile_log_parser_long_bracketed_output():
    log = "result=" + str([[i] for i in range(20_000)]).replace(" ", "") + " mismatch"
    log += "\ntest_a.py::test_b" + "[x]" * 20_000 + " notastatus"
    node = "test_a.py::test_c[" + "[x] XFAIL (case) " * 20_000 + "]"
    log += f"\n{node} SKIPPED (unsupported)"
    start = process_time()
    assert PythonProfile().log_parser(log) == {node: "SKIPPED"}
    # A generous CPU limit catches quadratic backtracking without timing CI load.
    assert process_time() - start < 1


def test_python_profile_log_parser_no_matches():
    """Test PythonProfile.log_parser with no matching lines"""
    profile = PythonProfile()

    log = """
Some random text
No test results here
data[0] processing [retry] ERROR occurred
self.items[idx] = arr[j] FAILED validation
worker[0] [status] PASSED check
test_a.py::test_x[input [x] XFAIL (case)]
PASSED test_a.py::test_value[bad input] [ 50%]
SKIPPED [1] test_a.py:10: reason
[gw0] PASSED test_a.py::test_value
"""

    result = profile.log_parser(log)
    assert result == {}


def test_python_profile_env_yml_property():
    """Test PythonProfile._env_yml property"""
    profile = Addict75284f95()

    expected_path = Path(
        f"logs/build_images/env/{profile.repo_name}/sweenv_{profile.repo_name}.yml"
    )
    assert profile._env_yml == expected_path


def test_autograd_log_parser():
    """Test AutogradAc044f0d custom log_parser"""
    profile = AutogradAc044f0d()

    log = """
[gw0] PASSED test_autograd.py
[gw1] FAILED test_gradients.py
[gw2] SKIPPED test_hessian.py
"""

    result = profile.log_parser(log)

    assert result["test_autograd.py"] == "PASSED"
    assert result["test_gradients.py"] == "FAILED"
    assert result["test_hessian.py"] == "SKIPPED"


def test_python_profile_inheritance():
    """Test that Python profiles properly inherit from PythonProfile"""
    # Test a few different profiles
    profiles_to_test = [
        Addict75284f95,
        AutogradAc044f0d,
    ]

    for profile_class in profiles_to_test:
        profile = profile_class()
        assert isinstance(profile, PythonProfile)
        assert hasattr(profile, "python_version")
        assert hasattr(profile, "install_cmds")
        assert hasattr(profile, "test_cmd")
        assert hasattr(profile, "build_image")
        assert hasattr(profile, "log_parser")


def test_python_profile_custom_install_cmds():
    """Test Python profiles with custom install commands"""
    # Test Apispec8b421526 which has custom install_cmds
    from swesmith.profiles.python import Apispec8b421526

    profile = Apispec8b421526()
    assert profile.install_cmds == ["pip install -e .[dev]"]
    assert profile.install_cmds != PythonProfile().install_cmds


def test_python_profile_custom_test_cmd():
    """Test Python profiles with custom test commands"""
    # Test Gpxpy09fc46b3 which has custom test_cmd
    from swesmith.profiles.python import Gpxpy09fc46b3

    profile = Gpxpy09fc46b3()
    assert profile.test_cmd == (
        "source /opt/miniconda3/bin/activate; "
        f"conda activate {ENV_NAME}; "
        "pytest test.py --verbose --color=no --tb=no --disable-warnings"
    )
    assert profile.test_cmd != PythonProfile().test_cmd


def test_python_profile_custom_python_version():
    """Test Python profiles with custom Python versions"""
    # Test Pydicom7d361b3d which has custom python_version
    from swesmith.profiles.python import Pydicom7d361b3d

    profile = Pydicom7d361b3d()
    assert profile.python_version == "3.11"
    assert profile.python_version != PythonProfile().python_version


def test_python_profile_min_testing_flag():
    """Test Python profiles with min_testing flag"""
    # Test Modin8c7799fd which has min_testing=True
    from swesmith.profiles.python import Modin8c7799fd

    profile = Modin8c7799fd()
    assert profile.min_testing is True
    assert profile.min_pregold is True


def test_python_profile_complex_install_cmds():
    """Test Python profiles with complex install commands"""
    # Test FvcoreA491d5b9 which has multiple install commands
    from swesmith.profiles.python import FvcoreA491d5b9

    profile = FvcoreA491d5b9()
    assert len(profile.install_cmds) > 1
    assert any("pip install" in cmd for cmd in profile.install_cmds)


def test_python_profile_registry_integration():
    """Test that Python profiles are properly registered in global registry"""
    # Test that some Python profiles are in the registry
    python_profile_keys = [
        "mewwts__addict.75284f95",  # Addict75284f95
        "HIPS__autograd.ac044f0d",  # AutogradAc044f0d
    ]

    for key in python_profile_keys:
        profile = registry.get(key)
        assert profile is not None
        assert isinstance(profile, PythonProfile)


def test_python_profile_log_parser_edge_cases():
    """Test PythonProfile.log_parser with edge cases"""
    profile = PythonProfile()

    # Test empty log
    result = profile.log_parser("")
    assert result == {}

    # Test log with only whitespace
    result = profile.log_parser("   \n  \t  \n")
    assert result == {}

    # Test log with partial matches
    log = """
test_file.py PASS
test_file.py PASSED
test_file.py FAIL
"""
    result = profile.log_parser(log)
    # Should only match the complete status values
    assert "test_file.py" in result
    assert result["test_file.py"] in ["PASSED", "FAILED"]


def test_python_profile_build_image_error_handling():
    """Test PythonProfile.build_image error handling"""
    profile = Addict75284f95()

    mock_env_yml_content = "name: test_env\ndependencies:\n  - python=3.10"

    with (
        patch("builtins.open", mock_open(read_data=mock_env_yml_content)),
        patch("swesmith.profiles.python.get_dockerfile_env", return_value="FROM test"),
        patch("pathlib.Path.mkdir"),
        patch("subprocess.run", side_effect=Exception("Build failed")),
    ):
        with pytest.raises(Exception, match="Build failed"):
            profile.build_image()


def test_python_profile_custom_log_parser_inheritance():
    """Test that custom log_parser methods properly override the base method"""
    # Test AutogradAc044f0d which has a custom log_parser
    autograd_profile = AutogradAc044f0d()
    base_profile = PythonProfile()

    # They should have different log_parser methods
    assert autograd_profile.log_parser != base_profile.log_parser

    # Test that they produce different results for the same input
    log = "[gw0] PASSED test_file.py"

    autograd_result = autograd_profile.log_parser(log)
    base_result = base_profile.log_parser(log)

    # Autograd should parse this, base should not
    assert "test_file.py" in autograd_result
    assert "test_file.py" not in base_result


def test_python_profile_log_parser_with_real_pytest_output(test_output_pytest):
    """Test PythonProfile.log_parser method with real pytest output"""
    profile = PythonProfile()

    # Read the actual pytest output file
    log_content = test_output_pytest.read_text()

    # Parse the log using the profile's log_parser method
    result = profile.log_parser(log_content)

    # Verify the result is a dictionary with string keys and values
    assert isinstance(result, dict)
    assert all(
        isinstance(key, str) and isinstance(value, str) for key, value in result.items()
    )

    # Test specific test results that we know should be in the output
    expected_results = [
        ("tests/test_money.py::test_keep_decimal_places[<lambda>3-1]", "FAILED"),
        ("tests/test_models.py::TestDifferentCurrencies::test_sub_default", "FAILED"),
        (
            "tests/contrib/exchange/test_backends.py::TestBackends::test_initial_update_rates[setup0]",
            "PASSED",
        ),
        (
            "tests/test_models.py::TestVanillaMoneyField::test_create_defaults[BaseModel-kwargs4-expected4]",
            "PASSED",
        ),
        ("tests/test_models.py::TestGetOrCreate::test_currency_field_lookup", "PASSED"),
        (
            "tests/test_models.py::test_can_instantiate_money_field_default_as[string with currency]",
            "PASSED",
        ),
        ("tests/test_money.py::test_get_current_locale[sv-se-sv_SE]", "PASSED"),
    ]

    for test_name, expected_status in expected_results:
        assert test_name in result, f"Test {test_name} not found in parsed results"
        assert result[test_name] == expected_status, (
            f"Expected {test_name} to be {expected_status}, got {result[test_name]}"
        )

    # Verify that we have a reasonable number of test results
    # The actual file contains many more tests, so we should have a substantial number
    assert len(result) > 100, f"Expected many test results, got {len(result)}"

    # Verify that all status values are valid
    valid_statuses = {"PASSED", "FAILED", "SKIPPED"}
    for status in result.values():
        assert status in valid_statuses, f"Invalid status: {status}"

    # Verify that we have both passed and failed tests
    status_counts = {}
    for status in result.values():
        status_counts[status] = status_counts.get(status, 0) + 1

    assert "PASSED" in status_counts, "No PASSED tests found"
    assert "FAILED" in status_counts, "No FAILED tests found"
    assert status_counts["PASSED"] == 420, (
        f"Expected many PASSED tests, got {status_counts['PASSED']}"
    )
    assert status_counts["FAILED"] == 9, (
        f"Expected at least 9 FAILED tests, got {status_counts['FAILED']}"
    )
