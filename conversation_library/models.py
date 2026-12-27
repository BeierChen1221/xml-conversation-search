from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Optional
from uuid import uuid4


def new_id() -> str:
    """Generate a unique identifier."""
    return uuid4().hex


def utc_now() -> str:
    """Return the current UTC timestamp."""
    return datetime.now(timezone.utc).isoformat()


@dataclass
class Message:
    """Represent a message in a conversation."""

    role: str
    content: str
    message_id: str = field(default_factory=new_id)
    parent_id: Optional[str] = None
    created_at: str = field(default_factory=utc_now)
    feedback: str = "none"

    # Additional message metadata
    reasoning: str = ""
    deep_think: bool = False
    web_search: bool = False
    attachments: list[str] = field(default_factory=list)

    def __post_init__(self):
        """Validate basic message attributes."""
        if self.role not in ("user", "assistant"):
            raise ValueError("Invalid message role")

        if not isinstance(self.content, str):
            raise ValueError("Content must be text")

        if self.feedback not in ("none", "like", "dislike"):
            raise ValueError("Invalid feedback")

        if self.role == "user" and self.feedback != "none":
            raise ValueError(
                "Feedback is only for assistant messages"
            )


@dataclass
class Conversation:
    """Represent a conversation and its message history."""
    title: str
    conversation_id: str = field(default_factory=new_id)
    created_at: str = field(default_factory=utc_now)
    updated_at: str = field(default_factory=utc_now)
    is_pinned: bool = False
    messages: list[Message] = field(default_factory=list)
    active_message_id: Optional[str] = None

    def __post_init__(self):
        self.title = self.title.strip()

        if not self.title:
            raise ValueError("Title cannot be empty")

        self.validate()

    def validate(self):
        """Validate message identifiers and relationships."""
        seen = set()

        # Parents must appear before their children.
        for message in self.messages:

            if message.message_id in seen:
                raise ValueError("Duplicate message ID")

            if (
                message.parent_id is not None
                and message.parent_id not in seen
            ):
                raise ValueError("Invalid parent message ID")

            seen.add(message.message_id)

        if self.messages and self.active_message_id not in seen:
            raise ValueError("Invalid active message ID")

        if not self.messages and self.active_message_id is not None:
            raise ValueError(
                "Empty conversation has an active message"
            )

    def touch(self):
        """Update the last modification time."""
        self.updated_at = utc_now()

    def rename(self, title: str):
        """Rename the conversation."""
        title = title.strip()

        if not title:
            raise ValueError("Title cannot be empty")

        self.title = title
        self.touch()

    def get_message(self, message_id: str) -> Message:
        """Retrieve a message by its ID."""
        for message in self.messages:
            if message.message_id == message_id:
                return message

        raise KeyError(message_id)

    def add_message(
        self, role: str, content: str, **metadata
    ) -> Message:
        """Append a message to the active conversation path."""
        message = Message(
            role=role,
            content=content,
            parent_id=self.active_message_id,
            **metadata
        )

        self.messages.append(message)
        self.active_message_id = message.message_id
        self.touch()

        return message

    def revise_message(
        self, message_id: str, content: str, **metadata
    ) -> Message:
        """Create a new version without removing the original."""
        old = self.get_message(message_id)

        message = Message(
            role=old.role,
            content=content,
            parent_id=old.parent_id,
            **metadata
        )

        self.messages.append(message)
        self.active_message_id = message.message_id
        self.touch()

        return message

    def select_message(self, message_id: str):
        """Select the endpoint of a message path."""
        self.get_message(message_id)
        self.active_message_id = message_id
        self.touch()

    def active_history(self) -> list[Message]:
        """Retrieve messages along the active path."""
        self.validate()

        by_id = {
            m.message_id: m for m in self.messages
        }

        history = []
        current = self.active_message_id

        while current is not None:
            message = by_id[current]
            history.append(message)
            current = message.parent_id

        return list(reversed(history))
