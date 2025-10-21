from pydantic import BaseModel
from typing import  List, Literal

class Message(BaseModel):
    role: Literal["user", "bot"]
    text: str


class UserModel(BaseModel):
    conversation: List[Message]