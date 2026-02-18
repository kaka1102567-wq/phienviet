import asyncio
import logging
import re

import anthropic

from app.config import settings

logger = logging.getLogger(__name__)

_client = None


def _get_client() -> anthropic.Anthropic:
    global _client
    if _client is None:
        _client = anthropic.Anthropic(api_key=settings.anthropic_api_key)
    return _client


LANGUAGE_NAMES = {
    "en": "tiếng Anh",
    "zh": "tiếng Trung",
    "ko": "tiếng Hàn",
    "ja": "tiếng Nhật",
}


async def correct_transcription(segments: list[dict]) -> list[dict]:
    if not segments:
        return segments

    client = _get_client()
    full_text = "\n".join(f"[{i+1}] {s['text']}" for i, s in enumerate(segments))

    try:
        response = await asyncio.to_thread(
            client.messages.create,
            model="claude-haiku-4-5-20251001",
            max_tokens=4096,
            system=(
                "Bạn là chuyên gia chính tả tiếng Việt. "
                "Hãy sửa lỗi chính tả và ngữ pháp trong văn bản được phiên âm từ giọng nói. "
                "CHỈ sửa lỗi, KHÔNG thay đổi nội dung hay tóm tắt. "
                "Giữ nguyên số thứ tự [N] ở đầu mỗi dòng. "
                "Trả về đúng số dòng như đầu vào."
            ),
            messages=[{"role": "user", "content": full_text}],
        )

        corrected = response.content[0].text.strip().split("\n")
        for line in corrected:
            match = re.match(r"\[(\d+)\]\s*(.*)", line.strip())
            if match:
                idx = int(match.group(1)) - 1
                if 0 <= idx < len(segments):
                    segments[idx]["text"] = match.group(2).strip()

    except Exception as e:
        logger.warning(f"Lỗi sửa chính tả: {e}. Giữ nguyên văn bản gốc.")

    return segments


async def translate_to_vietnamese(
    segments: list[dict], source_lang: str
) -> list[dict]:
    if not segments:
        return segments

    lang_name = LANGUAGE_NAMES.get(source_lang, source_lang)
    client = _get_client()
    full_text = "\n".join(f"[{i+1}] {s['text']}" for i, s in enumerate(segments))

    try:
        response = await asyncio.to_thread(
            client.messages.create,
            model="claude-sonnet-4-20250514",
            max_tokens=8192,
            system=(
                f"Dịch văn bản sau từ {lang_name} sang tiếng Việt. "
                "Giữ nguyên số thứ tự [N] ở đầu mỗi dòng. "
                "Dịch SÁT NGHĨA, KHÔNG tóm tắt, KHÔNG bỏ sót. "
                "Trả về đúng số dòng như đầu vào."
            ),
            messages=[{"role": "user", "content": full_text}],
        )

        translated = response.content[0].text.strip().split("\n")
        for line in translated:
            match = re.match(r"\[(\d+)\]\s*(.*)", line.strip())
            if match:
                idx = int(match.group(1)) - 1
                if 0 <= idx < len(segments):
                    segments[idx]["text"] = match.group(2).strip()

    except Exception as e:
        logger.warning(f"Lỗi dịch thuật: {e}. Giữ nguyên văn bản gốc.")

    return segments
