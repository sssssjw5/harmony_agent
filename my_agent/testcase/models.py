"""Data models for test cases and test results."""

from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class TestStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    PASSED = "passed"
    FAILED = "failed"
    ERROR = "error"


@dataclass
class TestCase:
    """A single test case parsed from the YAML file."""

    id: str
    name: str
    steps: list[str]
    expected: str
    precondition: str = ""
    tags: list[str] = field(default_factory=list)


@dataclass
class TestSuite:
    """Collection of test cases for a single app."""

    app_name: str
    bundle_name: str
    ability_name: str
    test_cases: list[TestCase]


@dataclass
class StepRecord:
    """Record of a single execution step within a test case."""

    step_index: int
    action: dict[str, Any] | None
    thinking: str
    screenshot_path: str | None = None
    success: bool = True
    message: str | None = None


@dataclass
class TestResult:
    """Result of a single test case execution."""

    test_case: TestCase
    status: TestStatus = TestStatus.PENDING
    message: str = ""
    steps: list[StepRecord] = field(default_factory=list)
    duration_seconds: float = 0.0

    @property
    def passed(self) -> bool:
        return self.status == TestStatus.PASSED
