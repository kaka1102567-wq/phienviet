import asyncio
import json
import uuid

from fastapi import APIRouter, HTTPException, Request
from sse_starlette.sse import EventSourceResponse

from app.config import settings
from app.models import (
    TaskStatus,
    TranscribeURLRequest,
    TaskResponse,
    BatchResponse,
)

router = APIRouter()


def get_tm(request: Request):
    return request.app.state.task_manager


@router.get("/status")
async def get_status(request: Request):
    model_loading = getattr(request.app.state, "model_loading", True)
    model_ready = request.app.state.whisper_model is not None
    return {
        "model_ready": model_ready,
        "model_loading": model_loading,
    }


@router.post("/transcribe")
async def create_transcription(req: TranscribeURLRequest, request: Request):
    tm = get_tm(request)

    if len(req.urls) > settings.max_batch_size:
        raise HTTPException(
            400, f"Tối đa {settings.max_batch_size} URL mỗi lần"
        )

    if not req.urls:
        raise HTTPException(400, "Cần ít nhất 1 URL")

    batch_id = str(uuid.uuid4())
    tasks = []

    for url in req.urls:
        url = url.strip()
        if not url:
            continue
        task_id = str(uuid.uuid4())
        tm.create_task(task_id, batch_id, source=url, options=req.options)
        tasks.append({"task_id": task_id, "url": url, "status": "queued"})

    return {"batch_id": batch_id, "tasks": tasks}


@router.get("/tasks/{task_id}")
async def get_task(task_id: str, request: Request):
    tm = get_tm(request)
    task = tm.get_task(task_id)
    if not task:
        raise HTTPException(404, "Không tìm thấy tác vụ")

    return TaskResponse(
        task_id=task.task_id,
        source=task.source,
        status=task.status,
        progress=task.progress,
        message=task.status_message,
        error=task.error,
        result=task.result,
        created_at=task.created_at,
    )


@router.get("/tasks/{task_id}/events")
async def task_events(task_id: str, request: Request):
    tm = get_tm(request)

    async def event_generator():
        task = tm.get_task(task_id)
        if not task:
            yield {
                "event": "error",
                "data": json.dumps(
                    {"error": "Không tìm thấy tác vụ"}, ensure_ascii=False
                ),
            }
            return

        last_status = None
        last_progress = -1.0

        while True:
            if await request.is_disconnected():
                break

            task = tm.get_task(task_id)
            if task.status != last_status or task.progress != last_progress:
                last_status = task.status
                last_progress = task.progress
                yield {
                    "event": "progress",
                    "data": json.dumps(
                        {
                            "status": task.status.value,
                            "progress": task.progress,
                            "message": task.status_message,
                        },
                        ensure_ascii=False,
                    ),
                }

            if task.status in (TaskStatus.COMPLETED, TaskStatus.FAILED):
                if task.status == TaskStatus.COMPLETED:
                    yield {
                        "event": "complete",
                        "data": json.dumps({"task_id": task_id}),
                    }
                else:
                    yield {
                        "event": "error",
                        "data": json.dumps(
                            {"error": task.error or "Lỗi không xác định"},
                            ensure_ascii=False,
                        ),
                    }
                break

            await asyncio.sleep(0.5)

    return EventSourceResponse(event_generator())


@router.get("/batch/{batch_id}")
async def get_batch(batch_id: str, request: Request):
    tm = get_tm(request)
    tasks = tm.get_batch(batch_id)
    if not tasks:
        raise HTTPException(404, "Không tìm thấy batch")

    return {
        "batch_id": batch_id,
        "tasks": [
            {
                "task_id": t.task_id,
                "source": t.source,
                "status": t.status.value,
                "progress": t.progress,
                "message": t.status_message,
            }
            for t in tasks
        ],
    }


@router.delete("/tasks/{task_id}")
async def cancel_task(task_id: str, request: Request):
    tm = get_tm(request)
    if tm.cancel_task(task_id):
        return {"ok": True}
    raise HTTPException(400, "Không thể hủy tác vụ này")
