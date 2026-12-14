"""Manage and verify OpenAI-compatible model suppliers."""

import json
import re
from typing import Annotated, Any, Literal

from cryptography.fernet import InvalidToken
from fastapi import APIRouter, Body, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field, SecretStr, ValidationError
from sqlalchemy import select, text, update
from sqlalchemy.orm import Session

from ...core.auth import AuthContext, require_admin, require_permission, write_audit
from ...core.database import get_db
from ...domain.models import LLMProviderConfig, uid
from ...gateways.image_gateway import generate_image
from ...gateways.llm_gateway import LLMError, Provider, llm_gateway
from ...gateways.provider_connection import (
    ProviderConnectionError, credential_cipher, normalize_base_url, request_json,
)

router = APIRouter(prefix="/admin/providers", tags=["模型供应商"], dependencies=[Depends(require_admin)])
manage_providers = require_permission("admin:model:toggle")
MODEL_ID = r"^[A-Za-z0-9][A-Za-z0-9._:/@-]{0,149}$"
Payload = Annotated[Any, Body()]


class Connection(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    base_url: str = Field(min_length=1, max_length=300)
    api_key: SecretStr | None = Field(default=None, max_length=4096)
    id: str | None = Field(default=None, max_length=32)


class Settings(Connection):
    name: str = Field(min_length=1, max_length=80)
    model: str = Field(pattern=MODEL_ID)
    json_output: bool = True
    capability: Literal["chat", "image"] | None = None

    def get_capability(self):
        if re.match(r"^(gpt-image|dall-e)(-|$)", self.model, re.I):
            return "image"
        return self.capability or "chat"


def parse(data, schema):
    try:
        return schema.model_validate(data)
    except ValidationError:
        raise HTTPException(422, "请检查供应商名称、接口地址、API Key 和模型 ID 的格式") from None


def find(db: Session, record_id: str, *, lock=False) -> LLMProviderConfig:
    row = db.get(LLMProviderConfig, record_id, with_for_update=lock)
    if row is None:
        raise HTTPException(404, "供应商不存在")
    return row


def public(row: LLMProviderConfig) -> dict:
    return {key: getattr(row, key) for key in
            ("id", "name", "base_url", "model", "capability", "json_output", "enabled", "preferred")}


def credentials(data: Connection, existing: LLMProviderConfig | None) -> tuple[str, str]:
    try:
        base_url = normalize_base_url(data.base_url)
    except ValueError as error:
        raise HTTPException(422, str(error)) from None
    key = data.api_key.get_secret_value().strip() if data.api_key else ""
    if key:
        if not re.fullmatch(r"[!-~]+", key):
            raise HTTPException(422, "API Key 格式不正确")
        return base_url, key
    if existing is None or base_url != existing.base_url:
        raise HTTPException(422, "请填写该供应商的 API Key")
    try:
        return base_url, credential_cipher().decrypt(existing.encrypted_key.encode()).decode()
    except (InvalidToken, ProviderConnectionError):
        raise HTTPException(422, "原 API Key 无法读取，请重新输入") from None


@router.get("")
def list_providers(db: Session = Depends(get_db)):
    rows = db.scalars(select(LLMProviderConfig).order_by(
        LLMProviderConfig.preferred.desc(), LLMProviderConfig.enabled.desc(), LLMProviderConfig.name,
    ))
    return {"providers": [public(row) for row in rows]}


def save(db, ctx, data, row=None):
    base_url, key = credentials(data, row)
    capability = data.get_capability()
    json_output = capability == "chat" and data.json_output
    try:
        encrypted_key = (credential_cipher().encrypt(key.encode()).decode()
                         if row is None or data.api_key else row.encrypted_key)
    except ProviderConnectionError as error:
        raise HTTPException(503, str(error)) from None
    if row is None:
        row = LLMProviderConfig(id=uid())
        db.add(row)
    if (row.base_url and (row.model != data.model or row.base_url != base_url
                         or row.json_output != json_output or row.capability != capability or data.api_key)):
        row.revision = uid()
    if row.capability != capability:
        row.preferred = False
    row.name, row.base_url, row.encrypted_key = data.name, base_url, encrypted_key
    row.model, row.capability, row.json_output = data.model, capability, json_output
    db.flush()
    write_audit(db, tenant_id=ctx.tenant_id, actor_id=ctx.user_id, action="admin.provider_save", target=row.id)
    db.commit()
    return public(row)


@router.post("", status_code=201)
def create_provider(body: Payload, ctx: AuthContext = Depends(manage_providers), db: Session = Depends(get_db)):
    return save(db, ctx, parse(body, Settings))


@router.put("/{record_id}")
def edit_provider(record_id: str, body: Payload, ctx: AuthContext = Depends(manage_providers),
                  db: Session = Depends(get_db)):
    row = find(db, record_id, lock=True)
    data = parse(body, Settings)
    if data.capability is None:
        data.capability = row.capability
    return save(db, ctx, data, row)


def upstream_error(code: int) -> HTTPException:
    if code in (401, 403):
        return HTTPException(502, "供应商拒绝了请求，请检查 API Key 和模型权限")
    if code == 404:
        return HTTPException(502, "供应商未找到接口或模型，请核对 Base URL 和模型 ID")
    if code == 429:
        return HTTPException(502, "供应商限流或额度不足，请查看供应商控制台")
    return HTTPException(502, f"供应商返回 HTTP {code}")


@router.post("/discover")
def discover_models(body: Payload, ctx: AuthContext = Depends(manage_providers), db: Session = Depends(get_db)):
    data = parse(body, Connection)
    base_url, key = credentials(data, find(db, data.id) if data.id else None)
    try:
        code, result = request_json(base_url, key, "/models", timeout=4)
    except ProviderConnectionError as error:
        raise HTTPException(502, str(error)) from None
    if not 200 <= code < 300:
        raise upstream_error(code)
    models = result.get("data") if isinstance(result, dict) else None
    if not isinstance(models, list):
        raise HTTPException(502, "供应商未返回标准模型列表，请手动填写模型 ID")
    return {"models": sorted({row["id"] for row in models if isinstance(row, dict)
                              and isinstance(row.get("id"), str) and re.fullmatch(MODEL_ID, row["id"])})[:1000]}


@router.post("/test")
def test_provider(body: Payload, ctx: AuthContext = Depends(manage_providers), db: Session = Depends(get_db)):
    data = parse(body, Settings)
    row = find(db, data.id) if data.id else None
    base_url, key = credentials(data, row)
    if row and data.capability is None:
        data.capability = row.capability
    if data.get_capability() == "image":
        db.rollback()
        try:
            generate_image(base_url, key, data.model,
                           "Square abstract album cover, a golden sunrise above blue mountains, no text.")
        except ProviderConnectionError as error:
            raise HTTPException(502, str(error)) from None
        return {"ok": True}
    provider = Provider("test", base_url, key, data.model, managed_id="test")
    request = {"messages": [{"role": "user", "content": 'Reply with {"ok":true}.'}], "max_tokens": 64}
    if data.json_output:
        request["response_format"] = {"type": "json_object"}
    try:
        content, _ = llm_gateway._request(provider, request, timeout=5)
    except LLMError as error:
        if error.code.startswith("http_"):
            raise upstream_error(int(error.code.removeprefix("http_"))) from None
        raise HTTPException(502, "模型没有返回有效答复，请核对接口地址、模型和所选输出能力") from None
    if data.json_output:
        try:
            if not isinstance(json.loads(content), dict):
                raise ValueError
        except ValueError:
            raise HTTPException(502, "模型未返回 JSON 对象，请关闭 JSON 输出或换用支持的模型") from None
    return {"ok": True}


@router.post("/{record_id}/use")
def use_provider(record_id: str, ctx: AuthContext = Depends(manage_providers), db: Session = Depends(get_db)):
    db.execute(text("SELECT pg_advisory_xact_lock(1515733587, 2)"))
    row = find(db, record_id, lock=True)
    credentials(Connection(base_url=row.base_url), row)
    db.execute(update(LLMProviderConfig).where(LLMProviderConfig.preferred.is_(True),
                                              LLMProviderConfig.capability == row.capability,
                                              LLMProviderConfig.id != row.id).values(preferred=False))
    row.enabled = row.preferred = True
    write_audit(db, tenant_id=ctx.tenant_id, actor_id=ctx.user_id, action="admin.provider_use", target=row.id)
    db.commit()
    return public(row)


@router.post("/{record_id}/enable")
def enable_provider(record_id: str, ctx: AuthContext = Depends(manage_providers), db: Session = Depends(get_db)):
    row = find(db, record_id, lock=True)
    credentials(Connection(base_url=row.base_url), row)
    row.enabled = True
    write_audit(db, tenant_id=ctx.tenant_id, actor_id=ctx.user_id, action="admin.provider_enable", target=row.id)
    db.commit()
    return public(row)


@router.post("/{record_id}/disable")
def disable_provider(record_id: str, ctx: AuthContext = Depends(manage_providers), db: Session = Depends(get_db)):
    row = find(db, record_id, lock=True)
    row.enabled = row.preferred = False
    write_audit(db, tenant_id=ctx.tenant_id, actor_id=ctx.user_id, action="admin.provider_disable", target=row.id)
    db.commit()
    return public(row)


@router.delete("/{record_id}", status_code=204)
def remove_provider(record_id: str, ctx: AuthContext = Depends(manage_providers), db: Session = Depends(get_db)):
    db.delete(find(db, record_id, lock=True))
    write_audit(db, tenant_id=ctx.tenant_id, actor_id=ctx.user_id, action="admin.provider_remove", target=record_id)
    db.commit()
