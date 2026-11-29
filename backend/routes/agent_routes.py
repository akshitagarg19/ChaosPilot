from fastapi import APIRouter
from pydantic import BaseModel
from backend.agent.agent import chat

router = APIRouter(prefix="/api/agent")


class Msg(BaseModel):
    role: str
    content: str


class Req(BaseModel):
    messages: list[Msg]


@router.post("/chat")
def agent_chat(req: Req):
    return chat([m.model_dump() for m in req.messages if m.role in ("user", "assistant")][-20:])
