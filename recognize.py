"""Отправляет один скан/PDF в Gemini через Cloudflare Worker."""

import argparse
import base64
import json
import mimetypes
import os
import re
import sys
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen



def load_env_file() -> None:
    """Load basic KEY=value settings from .env using only the standard library."""
    env_path = Path(__file__).with_name(".env")
    if not env_path.exists():
        return
    for line in env_path.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip("\"'")
        if re.fullmatch(r"[A-Z_]+", key):
            os.environ[key] = value


PROMPT = """Распознай входящий бухгалтерский документ на русском языке. Извлеки все строки табличной части и верни только JSON:
{"document_type":string|null,"document_number":string|null,"document_date":string|null,"items":[{"name":string,"article":string|null,"quantity":number|null,"unit":string|null,"unit_price":number|null,"amount":number|null,"vat_rate":string|null,"needs_review":boolean}],"notes":[string]}
Не додумывай нечитаемые значения: используй null и поясни в notes. Десятичный разделитель в числах — точка. Помечай needs_review=true при любой неуверенности. Это черновое распознавание, не делай бухгалтерских выводов."""


def image_parts(path: Path) -> list[dict]:
    mime = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
    if mime == "application/pdf":
        try:
            import fitz
        except ImportError as exc:
            raise RuntimeError("Для PDF установи зависимости командой: pip install -r requirements.txt") from exc
        parts = []
        with fitz.open(path) as pdf:
            if len(pdf) > 20:
                raise ValueError("PDF длиннее 20 страниц. Разделите его на части.")
            for page in pdf:
                pix = page.get_pixmap(matrix=fitz.Matrix(2, 2), alpha=False)
                data, part_mime = pix.tobytes("png"), "image/png"
                parts.append({"inline_data": {"mime_type": part_mime, "data": base64.b64encode(data).decode("ascii")}})
        return parts
    if mime not in {"image/jpeg", "image/png", "image/webp", "image/gif"}:
        raise ValueError("Поддерживаются PDF, JPG, PNG, WEBP и GIF.")
    return [{"inline_data": {"mime_type": mime, "data": base64.b64encode(path.read_bytes()).decode("ascii")}}]


def main() -> int:
    parser = argparse.ArgumentParser(description="Распознать скан/PDF напрямую через Gemini API")
    parser.add_argument("document", type=Path)
    parser.add_argument("-o", "--output", type=Path)
    args = parser.parse_args()
    if not args.document.is_file():
        parser.error(f"Файл не найден: {args.document}")

    load_env_file()
    api_key = os.getenv("GEMINI_API_KEY", "")
    model = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
    if not api_key:
        print("Заполни GEMINI_API_KEY в .env.", file=sys.stderr)
        return 2

    body = {
        "contents": [{"role": "user", "parts": [{"text": PROMPT}, *image_parts(args.document)]}],
        "generationConfig": {"responseMimeType": "application/json", "temperature": 0},
    }
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
    request = Request(url, data=json.dumps(body).encode("utf-8"), headers={
        "Content-Type": "application/json"
    }, method="POST")
    try:
        with urlopen(request, timeout=180) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        details = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"Gemini API вернул HTTP {exc.code}: {details}") from exc
    except URLError as exc:
        raise RuntimeError(f"Не удалось подключиться к Gemini API: {exc.reason}") from exc

    try:
        text = payload["candidates"][0]["content"]["parts"][0]["text"]
        result = json.loads(text)
    except (KeyError, IndexError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"Не удалось прочитать JSON-ответ Gemini: {payload}") from exc

    output = args.output or args.document.with_name(f"{args.document.stem}_recognized.json")
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Результат сохранён: {output}")
    print(f"Распознано строк: {len(result.get('items', []))}. Обязательно проверьте их вручную.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"Ошибка: {exc}", file=sys.stderr)
        raise SystemExit(1)
