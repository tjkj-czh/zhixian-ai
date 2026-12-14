import base64
from io import BytesIO

import pytest
from PIL import Image

from app.gateways import image_gateway
from app.gateways.provider_connection import ProviderConnectionError, normalize_base_url


def png_bytes():
    image = Image.new("RGB", (512, 512), "#cd6750")
    output = BytesIO()
    image.save(output, "PNG")
    return output.getvalue()


def test_generate_image_normalizes_openai_compatible_responses(monkeypatch):
    request = {}
    raw = png_bytes()

    def respond(base, key, endpoint, timeout, body, *, limit):
        request.update(base=base, key=key, endpoint=endpoint, timeout=timeout, body=body, limit=limit)
        return 200, {"data": [{"b64_json": base64.b64encode(raw).decode()}]}

    monkeypatch.setattr(image_gateway, "request_json", respond)
    artwork = image_gateway.generate_image("https://supplier.example", "protected-key", "gpt-image-2.5", "a cover")
    with Image.open(BytesIO(artwork)) as result:
        assert result.format == "WEBP" and result.size == (512, 512)
    assert request["endpoint"] == "/v1/images/generations"
    assert request["body"] == {"model": "gpt-image-2.5", "prompt": "a cover", "size": "1024x1024", "n": 1}

    request.clear()
    image_gateway.generate_image("https://supplier.example/v1", "protected-key", "gpt-image-2.5", "a cover")
    assert request["endpoint"] == "/images/generations"


def test_image_errors_are_actionable_and_invalid_images_are_rejected(monkeypatch):
    monkeypatch.setattr(image_gateway, "request_json", lambda *args, **kwargs: (503, None))
    with pytest.raises(image_gateway.ImageProviderError, match="检查模型可用渠道"):
        image_gateway.generate_image("https://supplier.example/v1", "key", "gpt-image-2.5", "cover")

    monkeypatch.setattr(image_gateway, "request_json", lambda *args, **kwargs: (200, {"data": [{"b64_json": "%%%"}]}))
    with pytest.raises(ProviderConnectionError, match="图片编码不正确"):
        image_gateway.generate_image("https://supplier.example/v1", "key", "gpt-image-2.5", "cover")

    wrong = base64.b64encode(png_bytes()[:40]).decode()
    monkeypatch.setattr(image_gateway, "request_json", lambda *args, **kwargs: (200, {"data": [{"b64_json": wrong}]}))
    with pytest.raises(ProviderConnectionError, match="无效或不受支持"):
        image_gateway.generate_image("https://supplier.example/v1", "key", "gpt-image-2.5", "cover")


def test_image_base_url_suffix_normalization():
    assert normalize_base_url("https://supplier.example/v1/images/generations") == "https://supplier.example/v1"
