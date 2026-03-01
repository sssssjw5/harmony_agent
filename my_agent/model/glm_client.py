"""GLM-4V vision model client using OpenAI-compatible API.

Adapted from phone_agent/model/client.py for the testing agent.
Uses ZhipuAI's OpenAI-compatible endpoint.
"""

import json
import time
from dataclasses import dataclass
from typing import Any

from openai import OpenAI

from my_agent.config.model_config import ModelConfig


@dataclass
class ModelResponse:
    """Parsed response from the model."""

    thinking: str
    action: str
    raw_content: str
    time_to_first_token: float | None = None
    total_time: float | None = None


class GLMClient:
    """Client for GLM-4V vision model via OpenAI-compatible API."""

    def __init__(self, config: ModelConfig | None = None):
        self.config = config or ModelConfig()
        self.client = OpenAI(
            base_url=self.config.base_url,
            api_key=self.config.api_key,
        )

    def request(self, messages: list[dict[str, Any]]) -> ModelResponse:
        """Send a multi-modal request (text + images) and parse the response."""
        start_time = time.time()
        time_to_first_token = None

        stream = self.client.chat.completions.create(
            messages=messages,
            model=self.config.model_name,
            max_tokens=self.config.max_tokens,
            temperature=self.config.temperature,
            top_p=self.config.top_p,
            extra_body=self.config.extra_body,
            stream=True,
        )

        raw_content = ""
        first_token_received = False

        for chunk in stream:
            if len(chunk.choices) == 0:
                continue
            delta = chunk.choices[0].delta
            if delta.content is not None:
                raw_content += delta.content
                if not first_token_received:
                    time_to_first_token = time.time() - start_time
                    first_token_received = True

        total_time = time.time() - start_time
        thinking, action = self._parse_response(raw_content)

        return ModelResponse(
            thinking=thinking,
            action=action,
            raw_content=raw_content,
            time_to_first_token=time_to_first_token,
            total_time=total_time,
        )

    def request_assert(self, messages: list[dict[str, Any]]) -> str:
        """Send a request specifically for assertion evaluation. Returns raw text."""
        response = self.client.chat.completions.create(
            messages=messages,
            model=self.config.model_name,
            max_tokens=self.config.max_tokens,
            temperature=0.0,
            top_p=self.config.top_p,
        )
        return response.choices[0].message.content or ""

    def _parse_response(self, content: str) -> tuple[str, str]:
        """Parse model response into (thinking, action) parts.

        Uses position-based priority: whichever action marker appears FIRST
        in the content is the one extracted. This ensures that when the model
        outputs multiple steps in one response, the earliest action is used.
        """
        # Find the earliest occurring marker by position
        markers = [
            "do(action=",
            "test_pass(message=",
            "test_fail(reason=",
            "finish(message=",
            "assert_screen(expected=",
        ]

        earliest_pos = len(content)
        earliest_marker = None

        for marker in markers:
            pos = content.find(marker)
            if pos != -1 and pos < earliest_pos:
                earliest_pos = pos
                earliest_marker = marker

        if earliest_marker is not None:
            thinking = content[:earliest_pos]
            action_raw = content[earliest_pos:]
            
            # Clean up thinking string for better logging
            thinking = thinking.replace("<think>", "").replace("</think>", "").replace("<answer>", "").strip()
            
            return thinking, self._clean_action(action_raw)

        # XML tag fallback — extract from first <answer> block
        if "<answer>" in content:
            parts = content.split("<answer>", 1)
            thinking = parts[0].replace("<think>", "").replace("</think>", "").strip()
            action = parts[1].split("</answer>")[0].strip()
            action = self._normalize_brace_format(action)
            return thinking, self._clean_action(action)

        return "", content

    @staticmethod
    def _clean_action(action: str) -> str:
        """Remove trailing </answer> tags, subsequent <think> blocks, etc."""
        # Cut at first </answer> if present
        if "</answer>" in action:
            action = action.split("</answer>")[0]
        # Cut at next <think> block (model generated multiple steps)
        if "<think>" in action:
            action = action.split("<think>")[0]
        # Cut at next <answer> block
        if "<answer>" in action:
            action = action.split("<answer>")[0]
        # Strip trailing whitespace and closing paren cleanup
        action = action.strip()
        # Remove trailing </answer that might be partial
        if action.endswith("</answer"):
            action = action[:-len("</answer")]
        return action

    @staticmethod
    def _normalize_brace_format(action: str) -> str:
        """Convert {action="Tap", element=[x,y]} to do(action="Tap", element=[x,y])."""
        s = action.strip()
        if s.startswith("{") and "action=" in s:
            # Strip outer braces and wrap with do(...)
            inner = s[1:]
            if inner.endswith("}"):
                inner = inner[:-1]
            return f"do({inner})"
        return s


class MessageBuilder:
    """Helper class for building conversation messages."""

    @staticmethod
    def create_system_message(content: str) -> dict[str, Any]:
        return {"role": "system", "content": content}

    @staticmethod
    def create_user_message(text: str, image_base64: str | None = None) -> dict[str, Any]:
        content: list[dict[str, Any]] = []
        if image_base64:
            content.append({
                "type": "image_url",
                "image_url": {"url": f"data:image/png;base64,{image_base64}"},
            })
        content.append({"type": "text", "text": text})
        return {"role": "user", "content": content}

    @staticmethod
    def create_assistant_message(content: str) -> dict[str, Any]:
        return {"role": "assistant", "content": content}

    @staticmethod
    def remove_images_from_message(message: dict[str, Any]) -> dict[str, Any]:
        """Remove image content from a message to save context window space."""
        if isinstance(message.get("content"), list):
            message["content"] = [
                item for item in message["content"] if item.get("type") == "text"
            ]
        return message

    @staticmethod
    def build_screen_info(current_app: str, **extra) -> str:
        info = {"current_app": current_app, **extra}
        return json.dumps(info, ensure_ascii=False)
