import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from src.config import settings
from src.constants import Environment
from src.database import engine
from src.items.exceptions import ItemNotFound
from src.routes import register_routes

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # startup: open connections, warm caches, etc.
    yield
    # shutdown: dispose the async engine's connection pool cleanly.
    await engine.dispose()


def create_app() -> FastAPI:
    extra_config: dict = {}
    if settings.ENVIRONMENT == Environment.PRODUCTION and settings.DISABLE_API_DOCS_IN_PROD:
        extra_config["docs_url"] = None
        extra_config["redoc_url"] = None
        extra_config["openapi_url"] = None
        logger.info("Disabled FastAPI documentation (production)")

    app = FastAPI(
        title=settings.APP_NAME,
        version=settings.APP_VERSION,
        root_path=settings.ROOT_PATH,
        lifespan=lifespan,
        **extra_config,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=settings.CORS_CREDENTIALS,
        allow_methods=settings.CORS_METHODS,
        allow_headers=settings.CORS_HEADERS,
    )

    @app.exception_handler(ItemNotFound)
    async def _item_not_found(_request: Request, _exc: ItemNotFound):
        return JSONResponse(status_code=404, content={"detail": "Item not found"})

    register_routes(app)
    return app


app = create_app()

if __name__ == "__main__":
    import uvicorn

    uvicorn.run("src.main:app", host="127.0.0.1", port=8000, reload=True)
