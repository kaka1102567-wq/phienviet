def assign_speakers(segments: list[dict], gap_threshold: float = 2.0) -> list[dict]:
    if not segments:
        return segments

    speakers = ["Người nói A", "Người nói B", "Người nói C", "Người nói D"]
    speaker_idx = 0
    current_speaker = speakers[0]

    for i, seg in enumerate(segments):
        if i > 0:
            gap = seg["start"] - segments[i - 1]["end"]
            if gap > gap_threshold:
                speaker_idx = (speaker_idx + 1) % len(speakers)
                current_speaker = speakers[speaker_idx]
        seg["speaker"] = current_speaker

    return segments
