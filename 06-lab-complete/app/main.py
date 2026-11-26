import json
import logging
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from redis import RedisError

from utils.mock_llm import ask as llm_ask

from .auth import verify_api_key
from .config import settings
from .cost_guard import check_budget, record_cost
from .rate_limiter import check_rate_limit
from .redis_client import r, redis_healthy


logging.basicConfig(level=logging.INFO, format="%(message)s")
logger = logging.getLogger(__name__)


def log(event: str, **fields) -> None:
    logger.info(json.dumps({
        "ts": datetime.now(timezone.utc).isoformat(), "event": event, **fields
    }))


@asynccontextmanager
async def lifespan(app: FastAPI):
    log("startup", environment=settings.environment)
    try:
        yield
    finally:
        r.close()
        log("shutdown")


app = FastAPI(title="Production AI Agent", lifespan=lifespan)
ui_directory = Path(__file__).with_name("ui")
app.mount("/ui", StaticFiles(directory=ui_directory), name="ui")


class AskRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=2000)


@app.middleware("http")
async def log_request(request: Request, call_next):
    start = perf_counter()
    response = await call_next(request)
    log("request", method=request.method, path=request.url.path,
        status=response.status_code, ms=round((perf_counter() - start) * 1000, 2))
    return response


@app.exception_handler(RedisError)
async def redis_unavailable(request: Request, exc: RedisError):
    return JSONResponse(status_code=503, content={"detail": "Redis unavailable"})


@app.get("/", include_in_schema=False)
def index():
    return FileResponse(ui_directory / "index.html")


@app.get("/health")
def health():
    return {"status": "ok", "environment": settings.environment}


@app.get("/ready")
def ready():
    if not redis_healthy():
        raise HTTPException(status_code=503, detail="Redis unavailable")
    return {"ready": True}


@app.post("/ask")
def ask(body: AskRequest, key: str = Depends(verify_api_key)):
    check_rate_limit(key)
    now = datetime.now(timezone.utc)
    check_budget(now)
    answer = llm_ask(body.question)
    cost = record_cost(len(body.question.split()), len(answer.split()), now)
    return {"question": body.question, "answer": answer, "cost_usd": cost}
