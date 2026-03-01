"""Visual assertion verifier using GLM-4V.

Sends the current screenshot along with expected result description
to the vision model and parses the PASS/FAIL verdict.
"""

from dataclasses import dataclass

from my_agent.config.prompts import ASSERT_PROMPT_TEMPLATE
from my_agent.model.glm_client import GLMClient, MessageBuilder


@dataclass
class AssertionResult:
    passed: bool
    reason: str


class Asserter:
    """Uses GLM-4V to verify whether a screenshot matches an expected description."""

    def __init__(self, client: GLMClient):
        self.client = client

    def verify(self, screenshot_base64: str, expected: str) -> AssertionResult:
        """Verify if the screenshot matches the expected description.

        Args:
            screenshot_base64: Base64-encoded PNG screenshot.
            expected: Natural language description of what should be visible.

        Returns:
            AssertionResult with passed flag and reasoning.
        """
        prompt = ASSERT_PROMPT_TEMPLATE.format(expected=expected)

        messages = [
            MessageBuilder.create_system_message(
                "你是一个严谨的软件测试验证专家。请根据屏幕截图判断测试结果。"
            ),
            MessageBuilder.create_user_message(
                text=prompt,
                image_base64=screenshot_base64,
            ),
        ]

        response_text = self.client.request_assert(messages)
        return self._parse_verdict(response_text)

    @staticmethod
    def _parse_verdict(response: str) -> AssertionResult:
        """Parse PASS/FAIL verdict from model response."""
        lines = response.strip().splitlines()
        if not lines:
            return AssertionResult(passed=False, reason="Empty response from model")

        first_line = lines[0].strip().upper()
        reason = "\n".join(lines[1:]).strip() if len(lines) > 1 else ""

        if "PASS" in first_line:
            return AssertionResult(passed=True, reason=reason)
        return AssertionResult(passed=False, reason=reason)
