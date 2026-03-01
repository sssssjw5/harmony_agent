"""Application configuration for the accounting app under test."""

from dataclasses import dataclass


@dataclass
class AppConfig:
    """Configuration for the app under test."""
    app_name: str
    bundle_name: str
    ability_name: str = "EntryAbility"

# Default app config — update bundle_name to match your actual accounting app
DEFAULT_APP = AppConfig(
    app_name="记账App",
    bundle_name="com.example.accounting",
    ability_name="EntryAbility",
)
