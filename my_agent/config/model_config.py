"""Model configuration for GLM-4V vision model."""

from dataclasses import dataclass, field
from typing import Any


@dataclass
class ModelConfig:
    """Configuration for the GLM-4V model via ZhipuAI OpenAI-compatible API."""

    base_url: str = "https://open.bigmodel.cn/api/paas/v4"
    api_key: str = ""
    model_name: str = "glm-4.6v"
    max_tokens: int = 2048
    temperature: float = 0.0
    top_p: float = 0.7
    extra_body: dict[str, Any] = field(default_factory=dict)
