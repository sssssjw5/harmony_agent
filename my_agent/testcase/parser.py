"""Test case parser — reads YAML files into TestSuite / TestCase objects."""

from pathlib import Path
from typing import Any

import yaml

from my_agent.testcase.models import TestCase, TestSuite


def parse_yaml(filepath: str | Path) -> TestSuite:
    """Parse a YAML test case file into a TestSuite.

    Expected YAML structure:
        app_name: "记账App"
        bundle_name: "com.example.accounting"
        ability_name: "EntryAbility"
        test_cases:
          - id: TC001
            name: "添加支出"
            precondition: "App已启动"
            steps:
              - "点击添加按钮"
              - "输入金额"
            expected: "页面显示新记录"
    """
    filepath = Path(filepath)
    with open(filepath, "r", encoding="utf-8") as f:
        data: dict[str, Any] = yaml.safe_load(f)

    cases: list[TestCase] = []
    for tc in data.get("test_cases", []):
        cases.append(TestCase(
            id=tc["id"],
            name=tc["name"],
            steps=tc.get("steps", []),
            expected=tc.get("expected", ""),
            precondition=tc.get("precondition", ""),
            tags=tc.get("tags", []),
        ))

    return TestSuite(
        app_name=data.get("app_name", ""),
        bundle_name=data.get("bundle_name", ""),
        ability_name=data.get("ability_name", "EntryAbility"),
        test_cases=cases,
    )
