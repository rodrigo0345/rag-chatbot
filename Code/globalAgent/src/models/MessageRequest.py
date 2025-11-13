from pydantic import BaseModel, Field
from typing import Optional

class MessageRequest(BaseModel):
    prompt: str = Field(..., description="User message/prompt")
    session_id: str = Field(..., description="Conversation ID")
    message_id: str = Field(..., description="Message ID")
