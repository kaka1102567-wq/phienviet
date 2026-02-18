from pathlib import Path

from faster_whisper import WhisperModel

from app.config import settings


def load_model() -> WhisperModel:
    return WhisperModel(
        settings.whisper_model,
        device=settings.whisper_device,
        compute_type=settings.whisper_compute_type,
    )


def transcribe_audio(
    model: WhisperModel, audio_path: Path, word_timestamps: bool = True
) -> tuple[list[dict], dict]:
    segments_gen, info = model.transcribe(
        str(audio_path),
        language=None,
        word_timestamps=word_timestamps,
        vad_filter=True,
        vad_parameters=dict(min_silence_duration_ms=500),
    )

    segments = []
    for i, seg in enumerate(segments_gen):
        words = []
        if seg.words:
            for w in seg.words:
                words.append(
                    {
                        "word": w.word,
                        "start": w.start,
                        "end": w.end,
                        "probability": w.probability,
                    }
                )

        segments.append(
            {
                "index": i + 1,
                "start": seg.start,
                "end": seg.end,
                "text": seg.text.strip(),
                "words": words,
                "avg_logprob": seg.avg_logprob,
                "no_speech_prob": seg.no_speech_prob,
            }
        )

    audio_info = {
        "language": info.language,
        "language_probability": info.language_probability,
        "duration": info.duration,
    }

    return segments, audio_info
