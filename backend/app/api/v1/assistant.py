"""Account-scoped Ziqi conversation API."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from ...core.auth import AuthContext, get_auth_context
from ...core.database import get_db
from ...domain.models import AgentSession, MusicProject, uid, now
from ...services import creative_assistant
from ...services.model_usage import track_usage

router = APIRouter(prefix="/assistant", tags=["子期"])

MAX_MESSAGE_CHARS = 2000
MAX_MESSAGES = 200


class SessionIn(BaseModel):
    title: str = Field(default="新对话", max_length=200)
    project_id: str | None = Field(default=None, max_length=32)


class MessageIn(BaseModel):
    message: str = ""
    request_id: str | None = Field(default=None, pattern=r"^[a-zA-Z0-9_-]{1,64}$")


def _owned(db, ctx):
    return db.query(AgentSession).filter_by(tenant_id=ctx.tenant_id, user_id=ctx.user_id)


def _get_session(db, ctx, session_id, *, write=False):
    query = _owned(db, ctx).filter_by(id=session_id)
    try:
        item = (query.with_for_update(nowait=True) if write else query).first()
    except OperationalError as error:
        if getattr(error.orig, "sqlstate", None) != "55P03":
            raise
        db.rollback()
        raise HTTPException(409, "会话正在处理另一条消息，请稍后重试") from error
    if not item:
        raise HTTPException(404, "会话不存在")
    return item


def _summary(session):
    return {"id": session.id, "title": session.title,
            "updated_at": session.updated_at.isoformat() if session.updated_at else None}


def _detail(session):
    messages = session.messages or []
    engine, brief = creative_assistant.last_result(messages)
    return {**_summary(session), "messages": messages, "engine": engine, "brief": brief}


def _chat_result(session, turn):
    detail = _detail(session)
    return {"reply": turn["content"], "engine": turn.get("engine"), "messages": detail["messages"],
            "brief": detail["brief"], "session": detail}


@router.post("/sessions")
def create_session(data: SessionIn, ctx: AuthContext = Depends(get_auth_context),
                   db: Session = Depends(get_db)):
    if data.project_id:
        project = db.query(MusicProject).filter_by(
            id=data.project_id, tenant_id=ctx.tenant_id, user_id=ctx.user_id).first()
        if not project:
            raise HTTPException(404, "作品不存在")
    item = AgentSession(id=uid(), tenant_id=ctx.tenant_id, user_id=ctx.user_id,
                        project_id=data.project_id or None, title=data.title.strip() or "新对话", messages=[])
    db.add(item)
    db.commit()
    return {"session": _detail(item)}


@router.get("/sessions")
def list_sessions(ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)):
    items = _owned(db, ctx).order_by(AgentSession.updated_at.desc(), AgentSession.id.desc()).all()
    return {"sessions": [_summary(item) for item in items]}


@router.get("/sessions/{session_id}")
def get_session(session_id: str, ctx: AuthContext = Depends(get_auth_context),
                db: Session = Depends(get_db)):
    return {"session": _detail(_get_session(db, ctx, session_id))}


@router.post("/sessions/{session_id}/chat")
def chat(session_id: str, data: MessageIn, ctx: AuthContext = Depends(get_auth_context),
         db: Session = Depends(get_db)):
    message = data.message.strip()
    if not message:
        raise HTTPException(400, "消息不能为空")
    if len(message) > MAX_MESSAGE_CHARS:
        raise HTTPException(400, f"消息过长（上限 {MAX_MESSAGE_CHARS} 字）")
    item = _get_session(db, ctx, session_id, write=True)
    messages = list(item.messages or [])
    if data.request_id:
        for index, turn in enumerate(messages):
            if turn.get("role") == "user" and turn.get("request_id") == data.request_id:
                if turn["content"] != message:
                    raise HTTPException(409, "同一消息标识不能用于不同内容")
                return _chat_result(item, messages[index + 1])
    if len(messages) + 2 > MAX_MESSAGES:
        raise HTTPException(409, "会话已达到消息上限，请新建对话")

    _, previous = creative_assistant.last_result(messages)
    user_turn = {"role": "user", "content": message}
    if data.request_id:
        user_turn["request_id"] = data.request_id
    messages.append(user_turn)
    with track_usage(ctx.tenant_id, ctx.user_id, "assistant"):
        answer, engine = creative_assistant.respond(messages, previous)
    assistant_turn = {"role": "assistant", "content": answer.reply, "engine": engine,
                      "brief": answer.brief.model_dump() if answer.brief else None}
    messages.append(assistant_turn)
    item.messages = messages
    item.updated_at = now()
    if len(messages) == 2 and item.title == "新对话":
        item.title = message[:40]
    db.commit()
    return _chat_result(item, assistant_turn)


@router.delete("/sessions/{session_id}")
def delete_session(session_id: str, ctx: AuthContext = Depends(get_auth_context),
                   db: Session = Depends(get_db)):
    item = _get_session(db, ctx, session_id, write=True)
    db.delete(item)
    db.commit()
    return {"deleted": session_id}
