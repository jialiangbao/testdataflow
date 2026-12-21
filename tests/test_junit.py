from __future__ import annotations

import pytest

from testdataflow.junit import parse_junit


def test_parse_pytest_style_and_nested_suites():
    xml = """<testsuites>
      <testsuite name="suite-a">
        <testsuite name="nested">
          <testcase classname="C" name="test_nested" time="2">
            <system-out>hello</system-out>
          </testcase>
        </testsuite>
        <testcase classname="C" name="test_err" time="0.5">
          <error message="ValueError">trace</error>
        </testcase>
      </testsuite>
    </testsuites>"""
    results = parse_junit(xml)
    assert len(results) == 2
    nested = next(r for r in results if r.name == "test_nested")
    assert nested.suite_name == "nested"
    assert nested.status == "passed"
    assert nested.duration_ms == 2000
    assert nested.system_out == "hello"
    err = next(r for r in results if r.name == "test_err")
    assert err.suite_name == "suite-a"
    assert err.status == "error"
    assert err.message == "ValueError"
    assert err.content == "trace"


def test_parse_invalid_xml():
    with pytest.raises(ValueError):
        parse_junit("not xml")
