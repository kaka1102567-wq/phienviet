import asyncio
import datetime
from dataclasses import dataclass, field
from typing import Optional

from app.models import TaskStatus, TranscriptionOptions, TranscriptionResult


@dataclass
class Task:
    task_id: str
    batch_id: str
    source: str
    options: TranscriptionOptions
    status: TaskStatus = TaskStatus.QUEUED
    progress: float = 0.0
    status_message: str = "Đang chờ..."
    error: Optional[str] = None
    result: Optional[TranscriptionResult] = None
    audio_path: Optional[str] = None
    created_at: datetime.datetime = field(
        default_factory=lambda: datetime.datetime.now(datetime.timezone.utc)
    )


class TaskManager:
    def __init__(self):
        self._tasks: dict[str, Task] = {}
        self._queue: asyncio.Queue[str] = asyncio.Queue()
        self._batches: dict[str, list[str]] = {}

    def create_task(
        self,
        task_id: str,
        batch_id: str,
        source: str,
        options: TranscriptionOptions,
        audio_path: Optional[str] = None,
    ) -> Task:
        task = Task(
            task_id=task_id,
            batch_id=batch_id,
            source=source,
            options=options,
            audio_path=audio_path,
        )
        self._tasks[task_id] = task
        self._batches.setdefault(batch_id, []).append(task_id)
        self._queue.put_nowait(task_id)
        return task

    def update_task(self, task_id: str, **kwargs):
        task = self._tasks.get(task_id)
        if not task:
            return
        for k, v in kwargs.items():
            setattr(task, k, v)

    def get_task(self, task_id: str) -> Optional[Task]:
        return self._tasks.get(task_id)

    def get_batch(self, batch_id: str) -> list[Task]:
        task_ids = self._batches.get(batch_id, [])
        return [self._tasks[tid] for tid in task_ids if tid in self._tasks]

    async def dequeue(self) -> str:
        return await self._queue.get()

    def cancel_task(self, task_id: str) -> bool:
        task = self._tasks.get(task_id)
        if not task:
            return False
        if task.status in (TaskStatus.QUEUED,):
            task.status = TaskStatus.FAILED
            task.error = "Đã hủy bởi người dùng"
            return True
        return False
