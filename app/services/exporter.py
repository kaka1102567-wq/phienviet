import io
import json
from abc import ABC, abstractmethod

from docx import Document
from docx.shared import Pt, RGBColor

from app.models import TranscriptionResult


def fmt_time(seconds: float) -> str:
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = int(seconds % 60)
    if h > 0:
        return f"{h:02d}:{m:02d}:{s:02d}"
    return f"{m:02d}:{s:02d}"


def srt_timecode(seconds: float) -> str:
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = int(seconds % 60)
    ms = min(int((seconds % 1) * 1000), 999)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def fmt_duration(seconds: float) -> str:
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = int(seconds % 60)
    parts = []
    if h > 0:
        parts.append(f"{h} giờ")
    if m > 0:
        parts.append(f"{m} phút")
    parts.append(f"{s} giây")
    return " ".join(parts)


class BaseExporter(ABC):
    @abstractmethod
    def export(self, result: TranscriptionResult) -> tuple[bytes, str, str]:
        pass


class TxtExporter(BaseExporter):
    def export(self, result: TranscriptionResult) -> tuple[bytes, str, str]:
        lines = []
        for seg in result.segments:
            prefix = ""
            if result.options.timestamps:
                prefix += f"[{fmt_time(seg.start)} → {fmt_time(seg.end)}] "
            if result.options.speaker_id and seg.speaker:
                prefix += f"{seg.speaker}: "
            lines.append(prefix + seg.text)

        content = "\n".join(lines).encode("utf-8-sig")
        return content, "text/plain; charset=utf-8", f"phienviet_{result.task_id[:8]}.txt"


class SrtExporter(BaseExporter):
    def export(self, result: TranscriptionResult) -> tuple[bytes, str, str]:
        blocks = []
        for seg in result.segments:
            text = seg.text
            if result.options.speaker_id and seg.speaker:
                text = f"{seg.speaker}: {text}"

            block = (
                f"{seg.index}\n"
                f"{srt_timecode(seg.start)} --> {srt_timecode(seg.end)}\n"
                f"{text}\n"
            )
            blocks.append(block)

        content = "\n".join(blocks).encode("utf-8-sig")
        return content, "application/x-subrip; charset=utf-8", f"phienviet_{result.task_id[:8]}.srt"


class DocxExporter(BaseExporter):
    def export(self, result: TranscriptionResult) -> tuple[bytes, str, str]:
        doc = Document()

        title = doc.add_heading("Phiên Việt — Bản phiên âm", level=1)
        title.runs[0].font.color.rgb = RGBColor(0x1E, 0x40, 0xAF)

        doc.add_paragraph(f"Nguồn: {result.source}")
        doc.add_paragraph(f"Ngôn ngữ: {result.language}")
        doc.add_paragraph(f"Thời lượng: {fmt_duration(result.duration)}")
        doc.add_paragraph("")

        for seg in result.segments:
            p = doc.add_paragraph()
            if result.options.timestamps:
                run = p.add_run(f"[{fmt_time(seg.start)} → {fmt_time(seg.end)}] ")
                run.bold = True
                run.font.size = Pt(9)
                run.font.color.rgb = RGBColor(0x6B, 0x72, 0x80)
            if result.options.speaker_id and seg.speaker:
                run = p.add_run(f"{seg.speaker}: ")
                run.italic = True
                run.font.color.rgb = RGBColor(0x1E, 0x40, 0xAF)
            p.add_run(seg.text)

        buf = io.BytesIO()
        doc.save(buf)
        return (
            buf.getvalue(),
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            f"phienviet_{result.task_id[:8]}.docx",
        )


class JsonExporter(BaseExporter):
    def export(self, result: TranscriptionResult) -> tuple[bytes, str, str]:
        data = result.model_dump()
        content = json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8-sig")
        return content, "application/json; charset=utf-8", f"phienviet_{result.task_id[:8]}.json"


_EXPORTERS = {
    "txt": TxtExporter,
    "srt": SrtExporter,
    "docx": DocxExporter,
    "json": JsonExporter,
}


def get_exporter(fmt: str) -> BaseExporter:
    cls = _EXPORTERS.get(fmt)
    if not cls:
        raise ValueError(f"Unsupported format: {fmt}")
    return cls()
