import os
from dotenv import load_dotenv

load_dotenv()  # Load environment variables BEFORE any other imports

import uvicorn
from fastapi import FastAPI
from database import create_db_and_tables
from contextlib import asynccontextmanager
from routes import api_producer
from internal import api_internal

@asynccontextmanager
async def lifespan(app: FastAPI):
    await create_db_and_tables()
    yield

app = FastAPI(lifespan=lifespan)
app.include_router(api_producer.router)
app.include_router(api_internal.router)

if __name__ == "__main__":
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)