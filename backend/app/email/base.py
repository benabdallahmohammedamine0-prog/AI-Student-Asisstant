"""Email abstraction (spec §8.4). SMTP to Mailpit in development."""

from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass(frozen=True)
class EmailMessage:
    to: str
    subject: str
    text_body: str
    html_body: str | None = None


class EmailProvider(ABC):
    @abstractmethod
    def send(self, message: EmailMessage) -> None: ...
