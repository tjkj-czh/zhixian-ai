"""Generate and validate album artwork using OpenAI-compatible image suppliers."""

import base64
import binascii
from io import BytesIO
from urllib.parse import urlsplit

from PIL import Image

from .provider_connection import ProviderConnectionError, fetch_image, request_json

MAX_IMAGE_BYTES = 10_000_000
GENERATION_TIMEOUT = 120


class ImageProviderError(ProviderConnectionError):
    def __init__(self, status: int):
        message = {
            400: "生图接口拒绝了请求，请确认该模型支持 Images Generations 接口及 1024×1024 尺寸",
            401: "供应商拒绝了 API Key，请检查凭证",
            403: "供应商拒绝了生图请求，请检查模型权限",
            404: "供应商未找到生图接口或模型，请核对 Base URL 和模型 ID",
            429: "生图供应商限流或额度不足，请查看供应商控制台",
            503: "生图供应商当前无法提供服务，请在供应商控制台检查模型可用渠道后重试",
        }.get(status, "生图供应商请求失败")
        super().__init__(f"{message}（HTTP {status}）")


def generate_image(base_url: str, key: str, model: str, prompt: str) -> bytes:
    # A host-only Base URL uses the standard /v1 API. Explicit prefixes are preserved.
    endpoint = "/images/generations" if urlsplit(base_url).path else "/v1/images/generations"
    status, result = request_json(
        base_url, key, endpoint, GENERATION_TIMEOUT,
        {"model": model, "prompt": prompt, "size": "1024x1024", "n": 1}, limit=14_000_000,
    )
    if not 200 <= status < 300:
        raise ImageProviderError(status)
    items = result.get("data") if isinstance(result, dict) else None
    if not isinstance(items, list) or not items or not isinstance(items[0], dict):
        raise ProviderConnectionError("生图供应商未返回有效图片")
    item = items[0]
    encoded, url = item.get("b64_json"), item.get("url")
    if isinstance(encoded, str) and encoded:
        try:
            raw = base64.b64decode(encoded, validate=True)
        except (ValueError, binascii.Error):
            raise ProviderConnectionError("供应商图片编码不正确") from None
    elif isinstance(url, str) and len(url) <= 8192:
        raw = fetch_image(url, timeout=10, limit=MAX_IMAGE_BYTES)
    else:
        raise ProviderConnectionError("生图供应商未返回可读取的图片")
    if not raw or len(raw) > MAX_IMAGE_BYTES:
        raise ProviderConnectionError("供应商图片大小超出范围")
    try:
        with Image.open(BytesIO(raw), formats=["PNG", "JPEG", "WEBP"]) as source:
            if source.width * source.height > 4_194_304 or source.width < 256 or source.height < 256:
                raise ValueError
            source.thumbnail((1024, 1024))
            result = BytesIO()
            source.convert("RGB").save(result, "WEBP", quality=88)
            return result.getvalue()
    except (OSError, ValueError, Image.DecompressionBombError):
        raise ProviderConnectionError("供应商返回了无效或不受支持的图片") from None
