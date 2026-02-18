import asyncio
import json
import logging
from pathlib import Path

from faster_whisper import WhisperModel

from app.config import settings
from app.models import (
    TaskStatus,
    TranscriptionOptions,
    TranscriptionResult,
    TranscriptionSegment,
)
from app.queue.task_manager import TaskManager
from app.services.downloader import download_audio
from app.services.transcriber import transcribe_audio
from app.services.postprocessor import correct_transcription, translate_to_vietnamese
from app.services.speaker import assign_speakers

logger = logging.getLogger(__name__)


async def worker_loop(task_manager: TaskManager, whisper_model: WhisperModel):
    while True:
        task_id = await task_manager.dequeue()
        task = task_manager.get_task(task_id)
        if not task or task.status == TaskStatus.FAILED:
            continue
        try:
            await process_task(task_id, task_manager, whisper_model)
        except Exception as e:
            logger.exception(f"Task {task_id} failed: {e}")
            task_manager.update_task(
                task_id,
                status=TaskStatus.FAILED,
                error=str(e),
                status_message=f"Lỗi: {e}",
            )


async def process_task(
    task_id: str, tm: TaskManager, whisper_model: WhisperModel
):
    task = tm.get_task(task_id)

    # Stage 1: Download
    tm.update_task(
        task_id,
        status=TaskStatus.DOWNLOADING,
        progress=0.1,
        status_message="Đang tải xuống...",
    )

    if task.source.startswith(("http://", "https://")):
        audio_path = await asyncio.to_thread(
            download_audio, task.source, settings.audio_dir
        )
        audio_path_str = str(audio_path)
    else:
        audio_path_str = task.audio_path
        audio_path = Path(audio_path_str)

    tm.update_task(task_id, audio_path=audio_path_str, progress=0.25)

    # Stage 2: Transcribe
    tm.update_task(
        task_id,
        status=TaskStatus.TRANSCRIBING,
        progress=0.3,
        status_message="Đang phiên âm...",
    )

    segments, audio_info = await asyncio.to_thread(
        transcribe_audio, whisper_model, audio_path
    )
    tm.update_task(task_id, progress=0.7)

    # Stage 3: Post-process
    tm.update_task(
        task_id,
        status=TaskStatus.POSTPROCESSING,
        progress=0.75,
        status_message="Đang xử lý văn bản...",
    )

    options = task.options

    # Confidence marks
    if options.confidence_marks:
        for seg in segments:
            marked_words = []
            for w in seg.get("words", []):
                if w["probability"] < 0.5:
                    marked_words.append(f"[???]{w['word']}[/???]")
                else:
                    marked_words.append(w["word"])
            if marked_words:
                seg["text"] = "".join(marked_words).strip()

    # Speaker identification
    if options.speaker_id:
        segments = assign_speakers(segments)

    # Translation or error correction via Claude
    if options.translate and audio_info["language"] != "vi":
        segments = await translate_to_vietnamese(segments, options.translate)
    elif audio_info["language"] == "vi":
        segments = await correct_transcription(segments)

    tm.update_task(task_id, progress=0.9)

    # Stage 4: Build result
    result_segments = []
    for seg in segments:
        result_segments.append(
            TranscriptionSegment(
                index=seg["index"],
                start=seg["start"],
                end=seg["end"],
                text=seg["text"],
                speaker=seg.get("speaker"),
                confidence=seg.get("avg_logprob"),
            )
        )

    full_text = "\n".join(s.text for s in result_segments)

    result = TranscriptionResult(
        task_id=task_id,
        source=task.source,
        segments=result_segments,
        full_text=full_text,
        language=audio_info["language"],
        duration=audio_info["duration"],
        options=options,
    )

    # Save to disk
    result_path = settings.results_dir / f"{task_id}.json"
    result_path.write_text(
        json.dumps(result.model_dump(), ensure_ascii=False, indent=2, default=str),
        encoding="utf-8-sig",
    )

    tm.update_task(
        task_id,
        status=TaskStatus.COMPLETED,
        progress=1.0,
        result=result,
        status_message="Hoàn tất!",
    )

    # Cleanup audio
    if task.source.startswith(("http://", "https://")):
        try:
            Path(audio_path_str).unlink(missing_ok=True)
        except OSError:
            pass
