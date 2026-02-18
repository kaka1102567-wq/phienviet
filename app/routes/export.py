from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import Response

from app.services.exporter import get_exporter

router = APIRouter()


@router.get("/tasks/{task_id}/export/{fmt}")
async def export_transcription(task_id: str, fmt: str, request: Request):
    if fmt not in ("txt", "srt", "docx", "json"):
        raise HTTPException(400, f"Định dạng không hỗ trợ: {fmt}")

    tm = request.app.state.task_manager
    task = tm.get_task(task_id)
    if not task:
        raise HTTPException(404, "Không tìm thấy tác vụ")
    if not task.result:
        raise HTTPException(400, "Tác vụ chưa hoàn tất")

    exporter = get_exporter(fmt)
    content, media_type, filename = exporter.export(task.result)

    return Response(
        content=content,
        media_type=media_type,
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Content-Type": f"{media_type}",
        },
    )
