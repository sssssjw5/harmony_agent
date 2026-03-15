"""Action parser for model output.

Adapted from phone_agent/actions/handler.py parse_action().
Extended with test-specific actions: assert_screen, test_pass, test_fail.
"""

import ast
import re
from typing import Any

# GLM special tokens that may leak into model output
_GLM_SPECIAL_TOKENS = re.compile(r"<\|[a-z_]+\|>")


def parse_action(response: str) -> dict[str, Any]:
    """Parse an action string from the model response into a structured dict.

    Supported formats:
      - do(action="Tap", element=[x, y])
      - do(action="Type", text="hello")
      - do(action="Assert", expected="...")
      - test_pass(message="...")
      - test_fail(reason="...")
      - finish(message="...")

    Also handles GLM-4V quirks:
      - {action="Tap", element=[x,y]} brace format -> normalized to do(...)
      - Trailing </answer> tags or extra content after the action
      - GLM special tokens like <|observation|> -> treated as Wait

    Returns:
        Dict with "_metadata" key indicating action type.

    Raises:
        ValueError: If the response cannot be parsed.
    """
    response = _sanitize_response(response)

    # After sanitization the string may be empty (e.g. only special tokens).
    # Return a noop so the agent loop can re-prompt without wasting a real step.
    if not response:
        return {"_metadata": "noop"}

    if response.startswith("do("):
        return _parse_do_action(response)

    if response.startswith("test_pass("):
        msg = _extract_kwarg(response, "message")
        return {"_metadata": "test_pass", "message": msg}

    if response.startswith("test_fail("):
        reason = _extract_kwarg(response, "reason")
        return {"_metadata": "test_fail", "reason": reason}

    if response.startswith("assert_screen("):
        expected = _extract_kwarg(response, "expected")
        return {"_metadata": "assert_screen", "expected": expected}

    if response.startswith("finish("):
        msg = _extract_kwarg(response, "message")
        return {"_metadata": "finish", "message": msg}

    raise ValueError(f"Cannot parse action: {response}")


def _sanitize_response(response: str) -> str:
    """Clean and normalize the raw action string before parsing."""
    response = response.strip()

    # Remove GLM special tokens: <|observation|>, <|user|>, <|assistant|>, etc.
    response = _GLM_SPECIAL_TOKENS.sub("", response).strip()

    # Strip trailing </answer> tag
    if "</answer>" in response:
        response = response.split("</answer>")[0].strip()

    # Strip leading <answer> tag if model included it
    if response.startswith("<answer>"):
        response = response[len("<answer>"):].strip()

    # Normalize {action=...} brace format -> do(action=...)
    if response.startswith("{") and "action=" in response:
        inner = response[1:]
        if "}" in inner:
            inner = inner.split("}")[0]
        response = f"do({inner})"

    # Cut at next <think> or <answer> block (model outputted multiple steps)
    for tag in ("<think>", "<answer>"):
        if tag in response:
            response = response.split(tag)[0].strip()

    return response


def _parse_do_action(response: str) -> dict[str, Any]:
    """Parse a do(...) call using AST for safety."""
    try:
        sanitized = response.replace('\n', '\\n').replace('\r', '\\r').replace('\t', '\\t')
        
        # Auto-fix common bracket/parenthesis typos from LLM
        if "[" in sanitized and "]" not in sanitized:
            if sanitized.endswith(")"):
                sanitized = sanitized[:-1] + "])"
            else:
                sanitized += "]"
        if sanitized.count("(") > sanitized.count(")"):
            sanitized += ")"
            
        tree = ast.parse(sanitized, mode="eval")
        if not isinstance(tree.body, ast.Call):
            raise ValueError("Expected a function call")

        action: dict[str, Any] = {"_metadata": "do"}
        for keyword in tree.body.keywords:
            action[keyword.arg] = ast.literal_eval(keyword.value)
        return action
    except (SyntaxError, ValueError) as e:
        raise ValueError(f"Failed to parse do() action: {e}")


def _extract_kwarg(call_str: str, key: str) -> str:
    """Extract a keyword argument value from a simple function call string."""
    try:
        after_key = call_str.split(f"{key}=", 1)[1]
        # Find the quote character
        quote = after_key[0]
        if quote in ('"', "'"):
            end_idx = after_key.index(quote, 1)
            return after_key[1:end_idx]
        # Fallback: strip closing paren
        return after_key.rstrip(")")
    except (IndexError, ValueError):
        return call_str
