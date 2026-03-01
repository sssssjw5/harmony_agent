"""TestRunner — batch executor for test suites.

Iterates over all test cases in a TestSuite, runs each via TestAgent,
and collects results for reporting.
"""

import time
from typing import Callable

from my_agent.core.test_agent import TestAgent, AgentConfig
from my_agent.device.hdc_device import HDCDevice
from my_agent.model.glm_client import GLMClient
from my_agent.testcase.models import TestSuite, TestResult, TestStatus


class TestRunner:
    """Runs all test cases in a suite and returns aggregated results."""

    def __init__(
        self,
        device: HDCDevice,
        model_client: GLMClient,
        agent_config: AgentConfig | None = None,
        on_test_complete: Callable[[TestResult], None] | None = None,
    ):
        self.device = device
        self.model_client = model_client
        self.agent_config = agent_config or AgentConfig()
        self.on_test_complete = on_test_complete

    def run_suite(self, suite: TestSuite) -> list[TestResult]:
        """Execute every test case in the suite sequentially."""
        results: list[TestResult] = []
        total = len(suite.test_cases)

        print(f"\n{'#'*60}")
        print(f"  测试套件: {suite.app_name}")
        print(f"  用例数量: {total}")
        print(f"{'#'*60}\n")

        for idx, tc in enumerate(suite.test_cases, 1):
            print(f"\n[{idx}/{total}] 开始执行: {tc.id} - {tc.name}")
            print("-" * 50)

            agent = TestAgent(
                device=self.device,
                model_client=self.model_client,
                agent_config=self.agent_config,
            )

            # Restart app before each test case to ensure clean state
            self.device.force_stop_app(suite.bundle_name)
            time.sleep(1)
            self.device.launch_app(suite.bundle_name, suite.ability_name)
            time.sleep(2)

            result = agent.run(tc, suite.bundle_name, suite.ability_name)
            results.append(result)

            status_icon = {
                TestStatus.PASSED: "PASS",
                TestStatus.FAILED: "FAIL",
                TestStatus.ERROR: "ERROR",
            }.get(result.status, "???")

            print(f"\n  结果: [{status_icon}] {result.message}")
            print(f"  耗时: {result.duration_seconds:.1f}s  步数: {len(result.steps)}")

            if self.on_test_complete:
                self.on_test_complete(result)

        # Summary
        passed = sum(1 for r in results if r.status == TestStatus.PASSED)
        failed = sum(1 for r in results if r.status == TestStatus.FAILED)
        errors = sum(1 for r in results if r.status == TestStatus.ERROR)

        print(f"\n{'#'*60}")
        print(f"  测试完成: 通过 {passed} / 失败 {failed} / 错误 {errors} / 总计 {total}")
        print(f"{'#'*60}\n")

        return results
