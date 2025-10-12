import enum
from dataclasses import dataclass

class IssueType(enum.Enum):
    BUG = "bug"
    DOCUMENTATION = "documentation"

@dataclass
class FormattedIssue:
    title: str
    url: str
    question: str
    answer: str
    date: str
    type: IssueType = IssueType.BUG


    def to_dict(self):
        return {
            "title": self.title,
            "url": self.url,
            "date": self.date,
            "question": self.question,
            "answer": self.answer,
            "type": self.type.value
        }