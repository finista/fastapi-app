from fastapi import FastAPI
from fastapi.responses import RedirectResponse

from src.items.router import router as items_router

# Register every domain's router here.
all_routers = [items_router]


def register_routes(app: FastAPI):
    for router in all_routers:
        app.include_router(router)

    @app.get("/", include_in_schema=False)
    def _root_redirect():
        return RedirectResponse("/docs", status_code=307)
