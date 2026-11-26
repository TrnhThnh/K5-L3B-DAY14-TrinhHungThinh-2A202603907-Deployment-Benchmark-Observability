from datetime import datetime, timedelta

from fastapi import HTTPException

from .config import settings
from .redis_client import r


PRICE_INPUT_PER_1K = 0.00015
PRICE_OUTPUT_PER_1K = 0.0006


def check_budget(now: datetime) -> None:
    spent = r.get(f"agent:cost:{now.date()}")
    if float(spent or 0) >= settings.daily_budget_usd:
        raise HTTPException(status_code=402, detail="Daily budget exhausted")


def record_cost(input_tokens: int, output_tokens: int, now: datetime) -> float:
    cost = (input_tokens * PRICE_INPUT_PER_1K + output_tokens * PRICE_OUTPUT_PER_1K) / 1000
    key = f"agent:cost:{now.date()}"
    expiry = now.replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=2)
    with r.pipeline() as pipe:
        pipe.incrbyfloat(key, cost)
        pipe.expireat(key, expiry)
        pipe.execute()
    return cost
