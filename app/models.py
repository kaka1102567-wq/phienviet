from pydantic import BaseModel
from enum import Enum
from typing import Optional
import datetime


class TaskStatus(str, Enum):
    QUEUED = "queued"
    DOWNLOADING = "downloading"
    TRANSCRIBING = "transcribing"
    POSTPROCESSING = "postprocessing"
    COMPLETED = "completed"
    FAILED = "failed"


class TranscriptionOptions(BaseModel):
    timestamps: bool = True
    speaker_id: bool = False
    translate: Optional[str] = None  # "en", "zh", "ko", "ja" or None
    confidence_marks: bool = False


class TranscribeURLRequest(BaseModel):
    urls: list[str]
    options: TranscriptionOptions = TranscriptionOptions()


class TranscriptionSegment(BaseModel):
    index: int
    start: float
    end: float
    text: str
    speaker: Optional[str] = None
    confidence: Optional[float] = None


class TranscriptionResult(BaseModel):
    task_id: str
    source: str
    segments: list[TranscriptionSegment]
    full_text: str
    language: str
    duration: float
    options: TranscriptionOptions


class TaskResponse(BaseModel):
    task_id: str
    source: str
    status: TaskStatus
    progress: float
    message: str = ""
    error: Optional[str] = None
    result: Optional[TranscriptionResult] = None
    created_at: datetime.datetime


class BatchResponse(BaseModel):
    batch_id: str
    tasks: list[dict]
