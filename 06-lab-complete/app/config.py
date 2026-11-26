import os
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Settings:
    port: int = int(os.getenv("PORT", "8000"))
    environment: str = os.getenv("ENVIRONMENT", "development")
    agent_api_key: str = field(default=os.getenv("AGENT_API_KEY", ""), repr=False)
    redis_url: str = field(default=os.getenv("REDIS_URL", "redis://localhost:6379/0"), repr=False)
    rate_limit_per_minute: int = int(os.getenv("RATE_LIMIT_PER_MINUTE", "10"))
    daily_budget_usd: float = float(os.getenv("DAILY_BUDGET_USD", "1.0"))


settings = Settings()
