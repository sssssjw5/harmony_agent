"""HDC device controller for HarmonyOS automation.

Wraps phone_agent.hdc module to provide a unified device control interface
for the testing agent.
"""

import time
import subprocess
from dataclasses import dataclass
from typing import Optional

from phone_agent.hdc.connection import _run_hdc_command, HDCConnection
from phone_agent.hdc.screenshot import get_screenshot as _hdc_get_screenshot, Screenshot
from phone_agent.hdc.input import type_text as _hdc_type_text, clear_text as _hdc_clear_text
from phone_agent.hdc.device import (
    tap as _hdc_tap,
    double_tap as _hdc_double_tap,
    long_press as _hdc_long_press,
    swipe as _hdc_swipe,
    back as _hdc_back,
    home as _hdc_home,
    get_current_app as _hdc_get_current_app,
)


@dataclass
class DeviceConfig:
    device_id: str | None = None
    default_delay: float = 1.0
    screenshot_timeout: int = 10


class HDCDevice:
    """High-level HDC device controller that wraps low-level hdc operations."""

    def __init__(self, config: DeviceConfig | None = None):
        self.config = config or DeviceConfig()
        self._connection = HDCConnection()

    @property
    def device_id(self) -> str | None:
        return self.config.device_id

    def connect(self, address: str) -> tuple[bool, str]:
        return self._connection.connect(address)

    def is_connected(self) -> bool:
        return self._connection.is_connected(self.config.device_id)

    def list_devices(self):
        return self._connection.list_devices()

    def get_screenshot(self) -> Screenshot:
        return _hdc_get_screenshot(
            device_id=self.config.device_id,
            timeout=self.config.screenshot_timeout,
        )

    def get_current_app(self) -> str:
        return _hdc_get_current_app(device_id=self.config.device_id)

    def tap(self, x: int, y: int, delay: float | None = None) -> None:
        _hdc_tap(x, y, device_id=self.config.device_id, delay=delay)

    def double_tap(self, x: int, y: int, delay: float | None = None) -> None:
        _hdc_double_tap(x, y, device_id=self.config.device_id, delay=delay)

    def long_press(self, x: int, y: int, duration_ms: int = 3000, delay: float | None = None) -> None:
        _hdc_long_press(x, y, duration_ms=duration_ms, device_id=self.config.device_id, delay=delay)

    def swipe(
        self,
        start_x: int, start_y: int,
        end_x: int, end_y: int,
        duration_ms: int | None = None,
        delay: float | None = None,
    ) -> None:
        _hdc_swipe(
            start_x, start_y, end_x, end_y,
            duration_ms=duration_ms,
            device_id=self.config.device_id,
            delay=delay,
        )

    def back(self, delay: float | None = None) -> None:
        _hdc_back(device_id=self.config.device_id, delay=delay)

    def home(self, delay: float | None = None) -> None:
        _hdc_home(device_id=self.config.device_id, delay=delay)

    def type_text(self, text: str) -> None:
        _hdc_type_text(text, device_id=self.config.device_id)

    def input_text_at(self, x: int, y: int, text: str) -> None:
        """Type text at a specific coordinate using uitest inputText."""
        hdc_prefix = self._get_hdc_prefix()
        escaped_text = text.replace('"', '\\"').replace("$", "\\$")
        _run_hdc_command(
            hdc_prefix + ["shell", "uitest", "uiInput", "inputText", str(x), str(y), escaped_text],
            capture_output=True,
            text=True,
        )

    def clear_text(self) -> None:
        _hdc_clear_text(device_id=self.config.device_id)

    def launch_app(self, bundle_name: str, ability_name: str = "EntryAbility") -> bool:
        """Launch an app by bundle name and ability name directly."""
        hdc_prefix = self._get_hdc_prefix()
        try:
            _run_hdc_command(
                hdc_prefix + ["shell", "aa", "start", "-b", bundle_name, "-a", ability_name],
                capture_output=True,
            )
            time.sleep(self.config.default_delay * 2)
            return True
        except Exception as e:
            print(f"[HDCDevice] Failed to launch {bundle_name}: {e}")
            return False

    def force_stop_app(self, bundle_name: str) -> None:
        """Force stop an app by bundle name."""
        hdc_prefix = self._get_hdc_prefix()
        try:
            _run_hdc_command(
                hdc_prefix + ["shell", "aa", "force-stop", bundle_name],
                capture_output=True,
            )
            time.sleep(self.config.default_delay)
        except Exception as e:
            print(f"[HDCDevice] Failed to force-stop {bundle_name}: {e}")

    def send_key_event(self, key_code: str) -> None:
        hdc_prefix = self._get_hdc_prefix()
        _run_hdc_command(
            hdc_prefix + ["shell", "uitest", "uiInput", "keyEvent", key_code],
            capture_output=True,
            text=True,
        )

    def get_ui_elements(self, screen_width: int, screen_height: int) -> list[tuple[str, int, int]]:
        """Dump UI layout and extract text/clickable elements with center coordinates (mapped to 0-999)."""
        timestamp = int(time.time() * 1000)
        remote_path = f"/data/local/tmp/layout_{timestamp}.json"
        hdc_prefix = self._get_hdc_prefix()
        
        # Dump layout
        try:
            _run_hdc_command(
                hdc_prefix + ["shell", "uitest", "dumpLayout", "-p", remote_path],
                capture_output=True,
                timeout=5
            )
        except Exception as e:
            print(f"[HDCDevice] Failed to dump layout: {e}")
            return []

        # Read layout JSON
        try:
            res = _run_hdc_command(
                hdc_prefix + ["shell", "cat", remote_path],
                capture_output=True,
                text=True,
                encoding="utf-8"
            )
            raw_json = res.stdout
        except Exception as e:
            print(f"[HDCDevice] Failed to read layout: {e}")
            return []
        finally:
            # Cleanup
            _run_hdc_command(hdc_prefix + ["shell", "rm", remote_path], capture_output=True)

        if not raw_json:
            return []

        import json
        try:
            data = json.loads(raw_json)
        except json.JSONDecodeError:
            return []

        elements = []
        
        def parse_tree(node):
            attr = node.get("attributes", {})
            # Look for meaningful text
            text = attr.get("text", "") or attr.get("description", "") or attr.get("hint", "")
            bounds = attr.get("bounds", "")
            clickable = attr.get("clickable", "false") == "true"
            type_name = attr.get("type", "")
            
            # If it has text or is an actionable empty element (like an icon)
            if bounds and bounds != "[0,0][0,0]":
                try:
                    b1, b2 = bounds.split("][")
                    x1, y1 = map(int, b1[1:].split(","))
                    x2, y2 = map(int, b2[:-1].split(","))
                    
                    # Calculate center point mapped to 0-999 relative coords
                    cx = int((x1 + x2) / 2 / screen_width * 1000)
                    cy = int((y1 + y2) / 2 / screen_height * 1000)
                    
                    if text:
                        elements.append((text, cx, cy))
                    elif clickable and type_name in ("Image", "Button", "Column", "Row"):
                        # Provide a generic name for clickable icons/areas without text
                        elements.append((f"[可点击区域:{type_name}]", cx, cy))
                except Exception:
                    pass

            for child in node.get("children", []):
                parse_tree(child)

        parse_tree(data)

        # Deduplicate and filter noise
        seen = set()
        unique_elements = []
        for text, x, y in elements:
            # Filter out overly long text blocks that aren't typical UI buttons
            if len(text) > 20: 
                continue
            key = (text, x, y)
            if key not in seen:
                seen.add(key)
                unique_elements.append((text, x, y))

        return unique_elements

    def _get_hdc_prefix(self) -> list[str]:
        if self.config.device_id:
            return ["hdc", "-t", self.config.device_id]
        return ["hdc"]
