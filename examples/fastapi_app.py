"""Run with uvicorn examples.fastapi_app:app after installing FastAPI and Uvicorn."""
import asyncio

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

import beutilogs

app = FastAPI()


@app.get("/")
def demo():
    raise ValueError("Example failure")


@app.exception_handler(Exception)
async def handle_error(request: Request, exc: Exception):
    await asyncio.to_thread(beutilogs.log, exc, "beutilogs.jsonl", console=False)
    return JSONResponse({"error": "Internal server error"}, status_code=500)
