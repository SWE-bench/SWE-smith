import pytest

from swesmith.profiles.javascript import Jqueryc28c26ae


def test_jquery_browserless_smoke_tests():
    log = """
Running bundlers tests: Webpack
Bundlers tests passed for: Rollup with ESM + CommonJS
Bundlers tests passed for: Webpack
Node smoke tests passed for regular commonjs "jquery".
Node smoke tests passed for regular module "jquery".
"""
    assert Jqueryc28c26ae().log_parser(log) == {
        "Bundlers: Rollup with ESM + CommonJS": "PASSED",
        "Bundlers: Webpack": "PASSED",
        'Node smoke: regular commonjs "jquery"': "PASSED",
        'Node smoke: regular module "jquery"': "PASSED",
    }


def test_jquery_browserless_bundler_failure():
    log = "Bundlers tests failed for: Webpack"
    assert Jqueryc28c26ae().log_parser(log) == {"Bundlers: Webpack": "FAILED"}


@pytest.mark.parametrize(
    ("summary", "status"),
    [
        ("All tests passed!", "PASSED"),
        ("1 test failed.", "FAILED"),
        ("\x1b[31m2 tests failed.\x1b[39m", "FAILED"),
    ],
)
def test_jquery_browserless_unit_verdict(summary, status):
    log = f"""
Starting test run 319812ab42...
..........
Tests finished in 82ms at /test/ in JSDOM (12ab34cd)...
{summary}
Cleaning up...
"""
    assert Jqueryc28c26ae().log_parser(log) == {"test:unit": status}


def test_jquery_browserless_ignores_noise_and_incomplete_results():
    log = """
All tests passed!
Starting test run 319812ab42...
Test failed on JSDOM (12ab34cd).
1 failed. 10 passed. 0 skipped.
"""
    assert Jqueryc28c26ae().log_parser(log) == {}
