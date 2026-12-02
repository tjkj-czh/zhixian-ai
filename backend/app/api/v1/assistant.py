"""子期智能体 API v1：创作策划对话。"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ...core.database import get_db
from ...core.security import get_current_user_id
from ...domain.models import AgentSession, User, uid, now
from ...gateways import llm_gateway

router = APIRouter(prefix="/assistant", tags=["子期"])

SYSTEM = """你是「子期」，知弦 AI 音乐平台的音乐知己。用温暖、懂音乐的语气与用户对话，帮助梳理创作灵感：题材、情绪、曲风、故事线索。当用户想法清晰时，给出一段简洁的创作方案摘要（题材/情绪/曲风/建议线索）。不要输出 JSON，用自然语言。"""


@router.post("/sessions")
def create_session(data: dict, user_id: str = Depends(get_current_user_id), db: Session = Depends(get_db)):
    s = AgentSession(id=uid(), tenant_id=db.query(User).get(user_id).tenant_id,
                     user_id=user_id, title=str(data.get("title", "新对话"))[:200], messages=[])
    db.add(s)
    db.commit()
    return {"session": {"id": s.id, "title": s.title, "messages": []}}


@router.get("/sessions")
def list_sessions(user_id: str = Depends(get_current_user_id), db: Session = Depends(get_db)):
    items = db.query(AgentSession).filter_by(user_id=user_id).order_by(AgentSession.updated_at.desc()).all()
    return {"sessions": [{"id": s.id, "title": s.title,
                          "updated_at": s.updated_at.isoformat() if s.updated_at else None} for s in items]}


@router.get("/sessions/{session_id}")
def get_session(session_id: str, user_id: str = Depends(get_current_user_id), db: Session = Depends(get_db)):
    s = db.query(AgentSession).filter_by(id=session_id, user_id=user_id).first()
    if not s:
        raise HTTPException(404, "会话不存在")
    return {"session": {"id": s.id, "title": s.title, "messages": s.messages or []}}


@router.post("/sessions/{session_id}/chat")
def chat(session_id: str, data: dict,
         user_id: str = Depends(get_current_user_id), db: Session = Depends(get_db)):
    s = db.query(AgentSession).filter_by(id=session_id, user_id=user_id).first()
    if not s:
        raise HTTPException(404, "会话不存在")
    message = str(data.get("message", "")).strip()
    if not message:
        raise HTTPException(400, "消息不能为空")
    messages = s.messages or []
    messages.append({"role": "user", "content": message})
    try:
        reply = llm_gateway.chat(
            [{"role": "system", "content": SYSTEM}] + messages[-12:],
            capability="chat",
        )
        engine = "llm"
    except Exception:
        reply = _fallback_reply(message)
        engine = "template"
    messages.append({"role": "assistant", "content": reply})
    s.messages = messages
    s.updated_at = now()
    if len(messages) <= 2:
        s.title = message[:40]
    db.commit()
    return {"reply": reply, "engine": engine, "messages": messages}


def _fallback_reply(message: str) -> str:
    topics = [t for t in ("战争", "风景", "爱情", "悲壮", "思乡", "赞美") if t in message]
    topic = topics[0] if topics else "风景"
    return (f"我听到你想写「{topic}」方向的歌。\n\n"
            f"创作方案建议：\n• 题材：{topic}\n• 情绪：由收敛到释放\n• 曲风：{ {'战争':'史诗交响','风景':'民谣','爱情':'抒情流行','悲壮':'古典叙事','思乡':'民谣','赞美':'赞美诗'}.get(topic,'抒情流行') }\n"
            f"• 线索：可以从你最想表达的那个画面写起。\n\n"
            f"我可以据此为你生成完整歌词与旋律，也可以在「创作工坊」里进一步细化。")
