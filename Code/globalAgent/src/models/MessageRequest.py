from pydantic import BaseModel, Field
from typing import Optional

class MessageRequest(BaseModel):
    prompt: str = Field(..., description="User message/prompt")
    conversation_id: str = Field(..., description="Conversation ID")