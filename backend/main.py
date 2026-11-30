from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from routers import chat, shell, search, memory as memory_router, models as models_router, config_router

app = FastAPI(title="mi-saina API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    # localhost et 127.0.0.1 sont deux origines distinctes pour le navigateur.
    allow_origins=[
        "http://localhost:3000",
        "http://localhost:3001",
        "http://127.0.0.1:3000",
        "http://127.0.0.1:3001",
    ],
    allow_origin_regex=r"^http://(localhost|127\.0\.0\.1):\d+$",
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(chat.router, prefix="/chat")
app.include_router(shell.router, prefix="/shell")
app.include_router(search.router, prefix="/search")
app.include_router(memory_router.router, prefix="/memory")
app.include_router(models_router.router, prefix="/models")
app.include_router(config_router.router, prefix="/config")


@app.get("/health")
async def health():
    return {"status": "ok"}
