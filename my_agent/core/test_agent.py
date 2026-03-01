"""TestAgent — core agent loop for executing a single test case.

Adapted from phone_agent/agent.py. The loop is:
  screenshot -> build prompt -> call GLM-4V -> parse action -> execute action
  -> (if assertion) verify with Asserter -> repeat until done.
"""

import json
import time
import traceback
from dataclasses import dataclass
from typing import Any

from my_agent.actions.handler import ActionHandler
from my_agent.actions.parser import parse_action
from my_agent.config.prompts import SYSTEM_PROMPT
from my_agent.device.hdc_device import HDCDevice
from my_agent.device.screenshot import save_screenshot
from my_agent.model.glm_client import GLMClient, MessageBuilder
from my_agent.testcase.models import TestCase, TestResult, TestStatus, StepRecord
from my_agent.verify.asserter import Asserter


@dataclass
class AgentConfig:
    max_steps: int = 50
    screenshot_dir: str = "output/screenshots"
    verbose: bool = True


class TestAgent:
    """Executes a single test case on the device via the GLM-4V agent loop."""

    def __init__(
        self,
        device: HDCDevice,
        model_client: GLMClient,
        agent_config: AgentConfig | None = None,
    ):
        self.device = device
        self.model_client = model_client
        self.config = agent_config or AgentConfig()
        self.action_handler = ActionHandler(device)
        self.asserter = Asserter(model_client)

    def run(self, test_case: TestCase, bundle_name: str, ability_name: str) -> TestResult:
        """Execute a test case and return the result."""
        result = TestResult(test_case=test_case, status=TestStatus.RUNNING)
        start_time = time.time()

        context: list[dict[str, Any]] = []
        step_count = 0
        noop_count = 0
        max_noop = 3
        prev_screenshot_b64: str | None = None
        prev_failed_action: str | None = None
        consecutive_unchanged = 0
        max_consecutive_unchanged = 3
        effective_actions: list[str] = []

        try:
            task_prompt = self._build_task_prompt(test_case, bundle_name, ability_name)

            context.append(MessageBuilder.create_system_message(SYSTEM_PROMPT))

            screenshot = self.device.get_screenshot()
            prev_screenshot_b64 = screenshot.base64_data
            current_app = self.device.get_current_app()
            screen_info = MessageBuilder.build_screen_info(current_app)

            # Extract UI elements and add to screen info to ground coordinates
            ui_elements = self.device.get_ui_elements(screenshot.width, screenshot.height)
            if ui_elements:
                ui_text_list = "\n".join([f"- '{t}' [{x}, {y}]" for t, x, y in ui_elements])
                screen_info += f"\n\n当前屏幕可识别元素及参考坐标 (0-999):\n{ui_text_list}"

            # Initialize instruction
            instruction = (
                "请仔细阅读上述测试用例和步骤。这是测试的第 1 步，请观察当前屏幕截图，"
                "输出你为了完成该测试所要执行的**第一条**操作指令。\n"
                "格式：<think>分析</think>\n<answer>操作</answer>"
            )
            text_content = f"{task_prompt}\n\n{screen_info}\n\n{instruction}"

            context.append(
                MessageBuilder.create_user_message(
                    text=text_content,
                    image_base64=screenshot.base64_data,
                )
            )

            while step_count < self.config.max_steps:
                step_count += 1

                if self.config.verbose:
                    print(f"\n{'='*50}")
                    print(f"  步骤 {step_count}")
                    print(f"{'='*50}")
                    # Print the last user prompt being sent to the AI
                    last_msg = context[-1]
                    if last_msg["role"] == "user":
                        text_parts = [c["text"] for c in last_msg["content"] if c.get("type") == "text"]
                        if text_parts:
                            print(f"\n[发送给 AI 的提示词]:\n{text_parts[0]}\n[提示词结束]\n")

                # Call model
                try:
                    response = self.model_client.request(context)
                except Exception as e:
                    if self.config.verbose:
                        traceback.print_exc()
                    result.status = TestStatus.ERROR
                    result.message = f"模型调用失败: {e}"
                    break

                if self.config.verbose:
                    print(f"  思考: {response.thinking[:200]}...")
                    print(f"  动作: {response.action}")

                # Parse action
                try:
                    action = parse_action(response.action)
                except ValueError:
                    if self.config.verbose:
                        traceback.print_exc()
                    action = {"_metadata": "test_fail", "reason": f"无法解析动作: {response.action}"}

                # Handle noop (model output was just GLM special tokens, not a real action)
                if action.get("_metadata") == "noop":
                    noop_count += 1
                    if self.config.verbose:
                        print(f"  ⚠ 模型输出无效（特殊token），不计为有效操作（第 {noop_count} 次）")
                    if noop_count >= max_noop:
                        result.status = TestStatus.FAILED
                        result.message = f"模型连续 {noop_count} 次未输出有效操作指令"
                        break
                    context.append(
                        MessageBuilder.create_assistant_message(
                            response.raw_content
                        )
                    )
                    context.append(
                        MessageBuilder.create_user_message(
                            text=(
                                "你的上一次回复没有包含有效的操作指令。"
                                "请仔细观察当前屏幕截图，输出一条有效的操作指令。\n"
                                "格式：<think>分析</think><answer>操作指令</answer>"
                            ),
                            image_base64=screenshot.base64_data,
                        )
                    )
                    step_count -= 1  # noop doesn't count as a real step
                    continue

                noop_count = 0  # reset on valid action

                # Save screenshot for the report
                ss_path = save_screenshot(screenshot, self.config.screenshot_dir, prefix=f"{test_case.id}_step{step_count}")

                # Remove images from previous message to save context
                if len(context) >= 2:
                    context[-1] = MessageBuilder.remove_images_from_message(context[-1])

                # Execute action
                action_result = self.action_handler.execute(
                    action, screenshot.width, screenshot.height
                )

                # Record step
                step_record = StepRecord(
                    step_index=step_count,
                    action=action,
                    thinking=response.thinking,
                    screenshot_path=ss_path,
                    success=action_result.success,
                    message=action_result.message,
                )
                result.steps.append(step_record)

                # Handle assertion action
                if action_result.is_assertion and action_result.message:
                    assertion = self.asserter.verify(screenshot.base64_data, action_result.message)
                    if self.config.verbose:
                        status_str = "PASS" if assertion.passed else "FAIL"
                        print(f"  断言结果: {status_str} - {assertion.reason}")

                    if assertion.passed:
                        result.status = TestStatus.PASSED
                        result.message = assertion.reason
                    else:
                        result.status = TestStatus.FAILED
                        result.message = assertion.reason
                    break

                # Check test_pass / test_fail / finish
                meta = action.get("_metadata")
                if meta == "test_pass":
                    result.status = TestStatus.PASSED
                    result.message = action.get("message", "测试通过")
                    break
                if meta == "test_fail":
                    result.status = TestStatus.FAILED
                    result.message = action.get("reason", "测试失败")
                    break
                if action_result.should_finish:
                    if result.status == TestStatus.RUNNING:
                        result.status = TestStatus.PASSED
                        result.message = action_result.message or "任务完成"
                    break

                # Add assistant response to context
                context.append(
                    MessageBuilder.create_assistant_message(
                        response.raw_content
                    )
                )

                # Capture new screenshot for next iteration
                time.sleep(0.5)
                screenshot = self.device.get_screenshot()
                current_app = self.device.get_current_app()
                screen_info = MessageBuilder.build_screen_info(current_app)

                # Extract UI elements for new screen
                ui_elements = self.device.get_ui_elements(screenshot.width, screenshot.height)
                if ui_elements:
                    ui_text_list = "\n".join([f"- '{t}' [{x}, {y}]" for t, x, y in ui_elements])
                    screen_info += f"\n\n当前屏幕可识别元素及参考坐标 (0-999):\n{ui_text_list}"

                # Detect unchanged screen and notify agent with escalation
                screen_unchanged = (
                    prev_screenshot_b64 is not None
                    and screenshot.base64_data == prev_screenshot_b64
                )
                prev_screenshot_b64 = screenshot.base64_data

                hint = ""
                if screen_unchanged:
                    consecutive_unchanged += 1
                    failed_action_desc = f"「{prev_failed_action}」" if prev_failed_action else "上一个操作"
                    if self.config.verbose:
                        print(f"  ⚠ 屏幕无变化（连续第 {consecutive_unchanged} 次），失败动作: {prev_failed_action}")

                    if consecutive_unchanged >= max_consecutive_unchanged:
                        result.status = TestStatus.FAILED
                        result.message = (
                            f"连续 {consecutive_unchanged} 次操作后屏幕均无变化，"
                            "判定为操作无效，跳过当前用例"
                        )
                        if self.config.verbose:
                            print(f"  ✘ {result.message}")
                        break

                    if consecutive_unchanged == 1:
                        hint = (
                            f"\n\n⚠️ 注意：你刚才执行的 {failed_action_desc} 未生效，屏幕没有任何变化。"
                            "请不要重复相同的操作！请仔细分析原因：\n"
                            "- 点击坐标是否准确？目标元素的实际位置可能与你预估的不同\n"
                            "- 元素是否可点击？可能需要先滑动页面才能看到或点击目标\n"
                            "- 是否需要等待页面加载？\n"
                            "请换一种完全不同的方式（如调整坐标、滑动页面、使用其他操作）来完成该步骤。"
                        )
                    else:
                        hint = (
                            f"\n\n🚨 严重警告：连续 {consecutive_unchanged} 次操作后屏幕均无变化！"
                            f"你刚才执行的 {failed_action_desc} 同样未生效。"
                            "你之前尝试的方法全部无效，你必须采取完全不同的策略：\n"
                            "- 大幅调整点击坐标（而不是微调）\n"
                            "- 使用 Swipe 滑动页面，可能目标元素不在当前可视区域\n"
                            "- 使用 Back 返回后重新进入\n"
                            "- 如果确实无法完成该步骤，使用 test_fail 报告失败\n"
                            f"再失败 {max_consecutive_unchanged - consecutive_unchanged} 次将自动跳过此用例。"
                        )
                else:
                    consecutive_unchanged = 0
                    if action.get("_metadata") == "do":
                        # Record the successful action in the history
                        effective_actions.append(response.action.strip())

                prev_failed_action = response.action if screen_unchanged else None

                # Build history string
                history_str = "无" if not effective_actions else "\n".join([f"{i+1}. {act}" for i, act in enumerate(effective_actions)])

                # Add explicit instruction for current state
                explicit_instruction = (
                    "\n\n【当前任务状态与要求】\n"
                    f"你在本次测试用例中，已经成功执行过的历史操作如下：\n{history_str}\n\n"
                    "请仔细观察上面最新的屏幕截图，结合上述历史操作记录，判断当前界面处于测试步骤的哪个阶段，"
                    "然后严格按照测试步骤的顺序，输出你**下一步**要执行的一条操作指令！\n"
                    "绝不要重复刚才已经成功执行过的操作。"
                )

                context.append(
                    MessageBuilder.create_user_message(
                        text=f"** Screen Info **\n\n{screen_info}{hint}{explicit_instruction}",
                        image_base64=screenshot.base64_data,
                    )
                )

            else:
                result.status = TestStatus.ERROR
                result.message = f"达到最大步数限制 ({self.config.max_steps})"

        except Exception as e:
            if self.config.verbose:
                traceback.print_exc()
            result.status = TestStatus.ERROR
            result.message = f"执行异常: {e}"

        result.duration_seconds = time.time() - start_time
        return result

    @staticmethod
    def _build_task_prompt(tc: TestCase, bundle_name: str, ability_name: str) -> str:
        """Build the user prompt from a test case."""
        lines = [
            f"## 测试用例: {tc.name} ({tc.id})",
            "",
        ]
        if tc.precondition:
            lines.append(f"前置条件: {tc.precondition}")
            lines.append("")

        lines.append(f"目标应用包名: {bundle_name}")
        lines.append(f"目标应用 Ability: {ability_name}")
        lines.append("")

        lines.append("测试步骤:")
        for i, step in enumerate(tc.steps, 1):
            lines.append(f"  {i}. {step}")
        lines.append("")

        lines.append(f"预期结果: {tc.expected}")
        lines.append("")
        lines.append(
            "请按照上述测试步骤逐步执行操作。所有步骤完成后，"
            "使用 Assert 动作验证预期结果，然后根据验证结果使用 test_pass 或 test_fail 结束测试。"
        )
        return "\n".join(lines)
