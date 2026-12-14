"""Credentials and HTTPS transport for administrator-managed providers."""

import base64
import hashlib
import ipaddress
import json
import re
import socket
from urllib.parse import urlsplit

import requests
import urllib3
from cryptography.fernet import Fernet

from ..core.config import WEAK_SECRETS, settings


class ProviderConnectionError(RuntimeError):
    pass


def credential_cipher() -> Fernet:
    secret = settings.LLM_PROVIDER_SECRET or settings.SECRET_KEY
    if len(secret) < 32 or secret in WEAK_SECRETS:
        raise ProviderConnectionError("请在后端配置至少 32 字符的 LLM_PROVIDER_SECRET")
    digest = hashlib.sha256(b"zhixian-llm-provider-v1\0" + secret.encode()).digest()
    return Fernet(base64.urlsafe_b64encode(digest))


def normalize_base_url(value: str) -> str:
    value = value.strip().rstrip("/")
    if not value.startswith("https://") or re.search(r"[\\\s\x00-\x20\x7f?#]", value):
        raise ValueError("请输入公网 HTTPS 接口地址")
    try:
        parsed = urlsplit(value)
        host = parsed.hostname
        port = parsed.port
    except ValueError:
        raise ValueError("接口地址格式有误") from None
    if not host or parsed.username is not None or port not in (443, None):
        raise ValueError("接口地址须使用公网 HTTPS 443 端口")
    try:
        ipaddress.ip_address(host)
    except ValueError:
        pass
    else:
        raise ValueError("接口地址须使用公网域名")
    if not re.fullmatch(r"[a-z0-9](?:[a-z0-9.-]*[a-z0-9])?\.[a-z]{2,63}", host):
        raise ValueError("接口地址须使用公网域名")
    path = parsed.path.rstrip("/")
    for suffix in ("/chat/completions", "/images/generations", "/models"):
        if path.endswith(suffix):
            path = path.removesuffix(suffix)
            break
    return f"https://{host}{path}"


def resolve_public_addresses(host: str) -> list[str]:
    try:
        addresses = list(dict.fromkeys(record[4][0] for record in
                                       socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)))
    except OSError:
        raise ProviderConnectionError("供应商域名解析失败") from None
    if not addresses:
        raise ProviderConnectionError("供应商域名解析失败")
    for address in addresses:
        ip = ipaddress.ip_address(address)
        if not ip.is_global or ip.is_multicast:
            raise ProviderConnectionError("供应商域名必须解析到公网地址")
    return sorted(addresses, key=lambda address: ipaddress.ip_address(address).version)


def request_json(base_url: str, api_key: str, endpoint: str, timeout: float,
                 body: dict | None = None, *, limit: int = 2_000_000) -> tuple[int, object]:
    parsed = urlsplit(normalize_base_url(base_url))
    status, raw = _request_bytes(parsed.hostname, parsed.path + endpoint, timeout, limit, api_key=api_key,
                                 body=json.dumps(body).encode() if body is not None else None)
    if not 200 <= status < 300:
        return status, None
    try:
        return status, json.loads(raw)
    except ValueError:
        raise ProviderConnectionError("供应商响应不是可读取的 JSON") from None


def fetch_image(url: str, *, timeout: float, limit: int) -> bytes:
    try:
        parsed = urlsplit(url)
        if parsed.scheme != "https" or not parsed.hostname or parsed.username is not None or parsed.fragment:
            raise ValueError
        normalize_base_url(f"https://{parsed.netloc}")
        if re.search(r"[\\\s\x00-\x20\x7f]", url):
            raise ValueError
    except ValueError:
        raise ProviderConnectionError("供应商图片地址不是受支持的公网 HTTPS 地址") from None
    target = parsed.path or "/"
    if parsed.query:
        target += "?" + parsed.query
    status, data = _request_bytes(parsed.hostname, target, timeout, limit)
    if not 200 <= status < 300:
        raise ProviderConnectionError("无法从供应商读取图片")
    return data


def _request_bytes(host: str, target: str, timeout: float, limit: int, *,
                   api_key: str | None = None, body: bytes | None = None) -> tuple[int, bytes]:
    addresses = resolve_public_addresses(host)
    headers = {"Host": host, "Accept": "application/json" if api_key is not None else "image/*"}
    if api_key is not None:
        headers["Authorization"] = "Bearer " + api_key
    if body is not None:
        headers["Content-Type"] = "application/json"
    # Connect to a validated address and authenticate TLS against the original hostname.
    for address in addresses[:2]:
        with urllib3.HTTPSConnectionPool(address, port=443, server_hostname=host, assert_hostname=host,
                                         cert_reqs="CERT_REQUIRED", ca_certs=requests.certs.where()) as pool:
            try:
                response = pool.urlopen(
                    "POST" if body is not None else "GET", target, headers=headers, body=body,
                    timeout=urllib3.Timeout(connect=min(timeout, 3), read=timeout),
                    retries=False, redirect=False, preload_content=False,
                )
            except (urllib3.exceptions.ConnectTimeoutError, urllib3.exceptions.NewConnectionError):
                continue
            except urllib3.exceptions.HTTPError:
                raise ProviderConnectionError("无法连接供应商或验证 HTTPS 证书") from None
            try:
                if not 200 <= response.status < 300:
                    return response.status, b""
                raw = response.read(limit + 1)
                if len(raw) > limit:
                    raise ProviderConnectionError("供应商响应过大")
                return response.status, raw
            except urllib3.exceptions.HTTPError:
                raise ProviderConnectionError("读取供应商响应失败或超时") from None
            finally:
                response.close()
    raise ProviderConnectionError("无法连接供应商")
