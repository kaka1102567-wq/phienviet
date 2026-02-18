import shutil
import uuid
from pathlib import Path

import yt_dlp


def _find_ffmpeg() -> str | None:
    path = shutil.which("ffmpeg")
    if path:
        return str(Path(path).parent)
    try:
        import imageio_ffmpeg

        exe = imageio_ffmpeg.get_ffmpeg_exe()
        return str(Path(exe).parent)
    except ImportError:
        return None


def download_audio(url: str, output_dir: Path) -> Path:
    file_id = uuid.uuid4().hex[:12]
    output_template = str(output_dir / f"{file_id}.%(ext)s")

    ffmpeg_dir = _find_ffmpeg()
    has_ffmpeg = ffmpeg_dir and (Path(ffmpeg_dir) / "ffprobe.exe").exists()

    ydl_opts = {
        "format": "bestaudio/best",
        "outtmpl": output_template,
        "quiet": True,
        "no_warnings": True,
        "socket_timeout": 30,
        "retries": 3,
    }

    # Only use FFmpeg postprocessor if full ffmpeg+ffprobe is available
    if has_ffmpeg:
        ydl_opts["ffmpeg_location"] = ffmpeg_dir
        ydl_opts["postprocessors"] = [
            {
                "key": "FFmpegExtractAudio",
                "preferredcodec": "wav",
                "preferredquality": "0",
            }
        ]

    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        ydl.extract_info(url, download=True)

    # Find the downloaded file
    candidates = sorted(output_dir.glob(f"{file_id}.*"), key=lambda p: p.stat().st_size, reverse=True)
    if not candidates:
        raise RuntimeError(f"Tải xuống thất bại: không tìm thấy file cho {url}")
    return candidates[0]
