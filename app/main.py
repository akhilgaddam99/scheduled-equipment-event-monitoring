
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.routers import event_codes
from app.routers import tasks
from app.routers import events

from app import models
from app.models import simulator as simulator_models
from app.database import engine, Base
from app.simulator.service import simulator
from app.routers import simulator as simulator_router


@asynccontextmanager
async def lifespan(app: FastAPI):

    # Create database tables
    Base.metadata.create_all(bind=engine)

    # Start machine event generator
    simulator.start()

    yield

    # Stop generator during shutdown
    simulator.stop()


app = FastAPI(
    title="Equipment Event Monitoring API",
    description="Scheduled equipment event monitoring system",
    version="1.0.0",
    lifespan=lifespan
)


# Register simulator endpoints
app.include_router(simulator_router.router)

# Register event code endpoints
app.include_router(event_codes.router)

# Register task scheduling endpoints
app.include_router(tasks.router)

# Register events endpoints
app.include_router(events.router)


@app.get("/")
def home():

    return {
        "message": "Equipment Event Monitoring API is running"
    }


@app.get("/health")
def health_check():

    return {
        "status": "healthy"
    }
