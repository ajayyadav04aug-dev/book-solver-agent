"""Baidu AI Cloud OCR client with page rendering, caching and retries."""
import base64
import hashlib
import time
from pathlib import Path

import requests

TOKEN_URL = "https://aip.baidubce.com/oauth/2.0/token"
OCR_URL = "https://aip.baidubce.com/rest/2.0/ocr/v1/accurate_basic"
IMAGE_TYPES = {".png", ".jpg", ".jpeg", ".bmp"}


class OCRError(RuntimeError):
    pass


class BaiduOCR:
    def __init__(self, api_key, secret_key, cache_dir, language="CHN_ENG",
                 session=None, sleep=time.sleep):
        self.api_key, self.secret_key, self.language = api_key, secret_key, language
        self.cache = Path(cache_dir)
        self.cache.mkdir(parents=True, exist_ok=True)
        self.http = session or requests.Session()
        self.sleep = sleep
        self._token = None

    def token(self):
        if not self._token:
            data = self.http.post(TOKEN_URL, params={
                "grant_type": "client_credentials",
                "client_id": self.api_key,
                "client_secret": self.secret_key}, timeout=30).json()
            if "access_token" not in data:
                raise OCRError(f"Baidu login failed: {data.get('error_description', data)}")
            self._token = data["access_token"]
        return self._token

    def read(self, image: bytes) -> str:
        key = hashlib.sha256(self.language.encode() + image).hexdigest()
        cached = self.cache / f"{key}.txt"
        if cached.exists():
            return cached.read_text(encoding="utf-8")

        payload = {"image": base64.b64encode(image).decode(),
                   "language_type": self.language, "detect_direction": "true"}
        for attempt in range(5):
            data = self.http.post(OCR_URL, params={"access_token": self.token()},
                                  data=payload, timeout=60).json()
            code = data.get("error_code")
            if code is None:
                text = "\n".join(w["words"] for w in data.get("words_result", []))
                cached.write_text(text, encoding="utf-8")
                return text
            if code in (110, 111):      # token invalid or expired
                self._token = None
            elif code in (2, 18, 282000):  # temporary service error or rate limit
                self.sleep(2 ** attempt)
            else:
                raise OCRError(f"Baidu OCR error {code}: {data.get('error_msg')}")
        raise OCRError("Baidu OCR still failing after 5 attempts")


def parse_pages(spec, total):
    """'1-3,7' -> [0, 1, 2, 6]. An empty spec means every page."""
    if not spec:
        return list(range(total))
    pages = set()
    for part in spec.split(","):
        first, _, last = part.strip().partition("-")
        a, b = int(first), int(last or first)
        if a < 1 or b < a or b > total:
            raise ValueError(f"Bad page range '{part}' (book has {total} pages)")
        pages.update(range(a - 1, b))
    return sorted(pages)


def load_pages(path, spec=None):
    """Return [(page_number, jpeg_or_png_bytes)] from a PDF, image or image folder."""
    path = Path(path)
    if path.suffix.lower() == ".pdf":
        import pymupdf
        with pymupdf.open(path) as doc:
            out = []
            for i in parse_pages(spec, len(doc)):
                page = doc[i]
                # about 200 dpi, capped so Baidu and the LLM accept the image
                zoom = min(200 / 72, 2000 / max(page.rect.width, page.rect.height))
                pix = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom))
                out.append((i + 1, pix.tobytes("jpeg")))
            return out
    files = sorted(p for p in path.iterdir() if p.suffix.lower() in IMAGE_TYPES) \
        if path.is_dir() else [path]
    if not files or any(f.suffix.lower() not in IMAGE_TYPES for f in files):
        raise ValueError("Give a PDF, a PNG/JPG/BMP image, or a folder of images")
    return [(i + 1, files[i].read_bytes()) for i in parse_pages(spec, len(files))]
