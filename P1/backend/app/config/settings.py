from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=PROJECT_ROOT / ".env", env_file_encoding="utf-8", extra="ignore")
    environment: str = "development"
    log_level: str = "INFO"
    model_path: Path = Path("models/production/model.joblib")
    model_version: str = "v1"
    update_threshold: float = 0.10
    drift_threshold: float = 0.20
    forced_update_interval: int = 3600
    window_5s: int = 5
    window_30s: int = 30
    window_1m: int = 60
    window_5m: int = 300
    ledger_retention: int = 10000
    confidence_threshold: float = 0.55
    max_position: float = 10000.0
    max_exposure: float = 50000.0
    max_volatility: float = 0.08
    max_drawdown: float = 0.20
    buy_threshold: float = 0.18
    sell_threshold: float = -0.18
    exit_threshold: float = 0.08
    decision_cooldown_events: int = 3
    short_horizon_weight: float = 0.25
    long_horizon_weight: float = 0.25
    model_weight: float = 0.35
    momentum_weight: float = 0.10
    sentiment_weight: float = 0.05
    high_volatility_limit: float = 0.04
    extreme_volatility_limit: float = 0.08
    simulator_seed: int = 42
    simulator_assets: str = "AAPL,MSFT,NVDA,SPY"
    simulator_interval_ms: int = 250
    llm_api_key: str | None = None
    llm_base_url: str | None = None
    market_api_key: str | None = None
    news_api_key: str | None = None

    @property
    def assets(self) -> list[str]:
        return [item.strip().upper() for item in self.simulator_assets.split(",") if item.strip()]


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
