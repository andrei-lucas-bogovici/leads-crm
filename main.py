from fastapi import FastAPI
from database import engine, Base
import models
from routers import leads
import os
from contextlib import asynccontextmanager
from arq import create_pool
from arq.connections import RedisSettings

REDIS_HOST = os.getenv("REDIS_HOST", "redis")

@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.redis = await create_pool(RedisSettings(host=REDIS_HOST, port=6379))
    yield
    await app.state.redis.close()


Base.metadata.create_all(bind=engine)

app = FastAPI(
    title = "Leads CRM API",
    description = "Backend modularizt pentru gestiunea lead-urilor",
    version = "1.0.0",
    lifespan = lifespan,
)

app.include_router(leads.router)

@app.get("/")
def root():
    return {"statu": "online", "message": "Lead CRM API is runnig"}