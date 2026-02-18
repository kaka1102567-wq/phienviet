import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

from app.config import settings
from app.services.transcriber import load_model
from app.queue.task_manager import TaskManager
from app.queue.worker import worker_loop
from app.routes.transcription import router as transcription_router
from app.routes.upload import router as upload_router
from app.routes.export import router as export_router

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings.ensure_dirs()

    app.state.task_manager = TaskManager()
    app.state.whisper_model = None
    app.state.model_loading = True

    async def load_model_background():
        try:
            logger.info("Đang tải model Whisper...")
            model = await asyncio.to_thread(load_model)
            app.state.whisper_model = model
            app.state.model_loading = False
            logger.info("Model Whisper đã sẵn sàng!")
            app.state.worker_task = asyncio.create_task(
                worker_loop(app.state.task_manager, app.state.whisper_model)
            )
        except Exception as e:
            logger.error(f"Lỗi tải model: {e}")
            app.state.model_loading = False

    asyncio.create_task(load_model_background())

    yield

    if hasattr(app.state, "worker_task") and app.state.worker_task:
        app.state.worker_task.cancel()
        try:
            await app.state.worker_task
        except asyncio.CancelledError:
            pass


app = FastAPI(title="Phiên Việt", version="1.0.0", lifespan=lifespan)

app.include_router(transcription_router, prefix="/api")
app.include_router(upload_router, prefix="/api")
app.include_router(export_router, prefix="/api")

app.mount("/static", StaticFiles(directory="app/static"), name="static")


@app.get("/")
async def index():
    return FileResponse("app/static/index.html")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
