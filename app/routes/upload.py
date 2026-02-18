import json
import uuid
from pathlib import Path

from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile

from app.config import settings
from app.models import TranscriptionOptions

router = APIRouter()

ALLOWED_EXTENSIONS = {
    ".mp3", ".wav", ".m4a", ".ogg", ".flac", ".wma", ".aac",
    ".mp4", ".mkv", ".webm", ".avi", ".mov", ".wmv", ".flv",
}


@router.post("/upload")
async def upload_file(
    request: Request,
    file: UploadFile = File(...),
    options: str = Form("{}"),
):
    ext = Path(file.filename or "").suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            400,
            f"Định dạng không hỗ trợ: {ext}. "
            f"Chấp nhận: {', '.join(sorted(ALLOWED_EXTENSIONS))}",
        )

    try:
        opts = TranscriptionOptions(**json.loads(options))
    except Exception:
        opts = TranscriptionOptions()

    file_id = uuid.uuid4().hex[:12]
    save_name = f"{file_id}{ext}"
    save_path = settings.audio_dir / save_name

    content = await file.read()
    save_path.write_bytes(content)

    task_id = str(uuid.uuid4())
    batch_id = str(uuid.uuid4())

    tm = request.app.state.task_manager
    tm.create_task(
        task_id,
        batch_id,
        source=file.filename or save_name,
        options=opts,
        audio_path=str(save_path),
    )

    return {
        "task_id": task_id,
        "batch_id": batch_id,
        "source": file.filename,
        "status": "queued",
    }
