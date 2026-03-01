"""Action handler for executing parsed actions on the device.

Adapted from phone_agent/actions/handler.py with test-specific extensions.
"""

import time
from dataclasses import dataclass
from typing import Any, Callable

from my_agent.device.hdc_device import HDCDevice


@dataclass
class ActionResult:
    """Result of an action execution."""

    success: bool
    should_finish: bool
    is_assertion: bool = False
    message: str | None = None


class ActionHandler:
    """Executes actions on the HDC device."""

    def __init__(self, device: HDCDevice):
        self.device = device

    def execute(self, action: dict[str, Any], screen_width: int, screen_height: int) -> ActionResult:
        """Dispatch and execute a parsed action dict."""
        meta = action.get("_metadata")

        if meta == "finish":
            return ActionResult(success=True, should_finish=True, message=action.get("message"))

        if meta == "test_pass":
            return ActionResult(success=True, should_finish=True, message=action.get("message"))

        if meta == "test_fail":
            return ActionResult(success=False, should_finish=True, message=action.get("reason"))

        if meta == "assert_screen":
            return ActionResult(
                success=True,
                should_finish=False,
                is_assertion=True,
                message=action.get("expected"),
            )

        if meta != "do":
            return ActionResult(success=False, should_finish=True, message=f"Unknown metadata: {meta}")

        action_name = action.get("action")
        handler = self._get_handler(action_name)
        if handler is None:
            return ActionResult(success=False, should_finish=False, message=f"Unknown action: {action_name}")

        try:
            return handler(action, screen_width, screen_height)
        except Exception as e:
            return ActionResult(success=False, should_finish=False, message=f"Action failed: {e}")

    def _get_handler(self, action_name: str) -> Callable | None:
        handlers = {
            "Launch": self._handle_launch,
            "Tap": self._handle_tap,
            "Type": self._handle_type,
            "Swipe": self._handle_swipe,
            "Back": self._handle_back,
            "Home": self._handle_home,
            "Double Tap": self._handle_double_tap,
            "Long Press": self._handle_long_press,
            "Wait": self._handle_wait,
            "Assert": self._handle_assert,
        }
        return handlers.get(action_name)

    @staticmethod
    def _to_absolute(element: list[int], width: int, height: int) -> tuple[int, int]:
        """Convert relative coords (0-999) to absolute pixels."""
        x = int(element[0] / 1000 * width)
        y = int(element[1] / 1000 * height)
        return x, y

    def _handle_launch(self, action: dict, w: int, h: int) -> ActionResult:
        bundle = action.get("bundle", "")
        ability = action.get("ability", "EntryAbility")
        if not bundle:
            return ActionResult(False, False, message="No bundle name specified")
        success = self.device.launch_app(bundle, ability)
        return ActionResult(success, False)

    def _handle_tap(self, action: dict, w: int, h: int) -> ActionResult:
        element = action.get("element")
        if not element:
            return ActionResult(False, False, message="No element coordinates")
        x, y = self._to_absolute(element, w, h)
        self.device.tap(x, y)
        return ActionResult(True, False)

    def _handle_type(self, action: dict, w: int, h: int) -> ActionResult:
        text = action.get("text", "")
        element = action.get("element")

        if element:
            x, y = self._to_absolute(element, w, h)
            self.device.input_text_at(x, y, text)
            time.sleep(0.5)
        else:
            self.device.clear_text()
            time.sleep(0.3)
            self.device.type_text(text)
            time.sleep(0.5)
        return ActionResult(True, False)

    def _handle_swipe(self, action: dict, w: int, h: int) -> ActionResult:
        start = action.get("start")
        end = action.get("end")
        if not start or not end:
            return ActionResult(False, False, message="Missing swipe coordinates")
        sx, sy = self._to_absolute(start, w, h)
        ex, ey = self._to_absolute(end, w, h)
        self.device.swipe(sx, sy, ex, ey)
        return ActionResult(True, False)

    def _handle_back(self, action: dict, w: int, h: int) -> ActionResult:
        self.device.back()
        return ActionResult(True, False)

    def _handle_home(self, action: dict, w: int, h: int) -> ActionResult:
        self.device.home()
        return ActionResult(True, False)

    def _handle_double_tap(self, action: dict, w: int, h: int) -> ActionResult:
        element = action.get("element")
        if not element:
            return ActionResult(False, False, message="No element coordinates")
        x, y = self._to_absolute(element, w, h)
        self.device.double_tap(x, y)
        return ActionResult(True, False)

    def _handle_long_press(self, action: dict, w: int, h: int) -> ActionResult:
        element = action.get("element")
        if not element:
            return ActionResult(False, False, message="No element coordinates")
        x, y = self._to_absolute(element, w, h)
        self.device.long_press(x, y)
        return ActionResult(True, False)

    def _handle_wait(self, action: dict, w: int, h: int) -> ActionResult:
        duration_str = action.get("duration", "1 seconds")
        try:
            duration = float(duration_str.replace("seconds", "").strip())
        except ValueError:
            duration = 1.0
        time.sleep(duration)
        return ActionResult(True, False)

    def _handle_assert(self, action: dict, w: int, h: int) -> ActionResult:
        """Assert action: delegates actual verification to the Asserter via the agent loop."""
        expected = action.get("expected", "")
        return ActionResult(
            success=True,
            should_finish=False,
            is_assertion=True,
            message=expected,
        )
