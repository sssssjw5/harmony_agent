"""Screenshot management utilities.

Re-exports the Screenshot dataclass and provides helpers for
saving screenshots to disk (used by the report module).
"""

import os
import base64
from datetime import datetime
from pathlib import Path

from phone_agent.hdc.screenshot import Screenshot


def save_screenshot(screenshot: Screenshot, output_dir: str, prefix: str = "step") -> str:
    """Save a screenshot to disk and return the file path."""
    Path(output_dir).mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    filename = f"{prefix}_{timestamp}.png"
    filepath = os.path.join(output_dir, filename)

    img_data = base64.b64decode(screenshot.base64_data)
    with open(filepath, "wb") as f:
        f.write(img_data)

    return filepath
