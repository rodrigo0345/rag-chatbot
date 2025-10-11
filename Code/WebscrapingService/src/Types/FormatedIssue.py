from dataclasses import dataclass

@dataclass
class FormattedIssue:
    title: str
    url: str
    question: str
    answer: str
    date: str

    def to_dict(self):
        return {
            "title": self.title,
            "url": self.url,
            "date": self.date,
            "question": self.question,
            "answer": self.answer
        }