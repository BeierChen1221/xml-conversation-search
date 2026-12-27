
import os
import re
import tempfile
from pathlib import Path
from lxml import etree
from .models import Conversation, Message


PROJECT_ROOT = Path(__file__).resolve().parents[1]


class XMLStorage:
    """Store each conversation as an independent XML document."""

    def __init__(self, data_dir=None, schema_path=None):
        self.data_dir = Path(
            data_dir or PROJECT_ROOT / "data/conversations"
        )
        self.data_dir.mkdir(parents=True, exist_ok=True)

        schema_path = Path(
            schema_path or PROJECT_ROOT / "schemas/conversation.xsd"
        )

        self.schema = etree.XMLSchema(
            etree.parse(str(schema_path))
        )

    def path_for(self, conversation_id: str) -> Path:
        """Use the first two ID characters to partition files."""

        if not re.fullmatch(r"[0-9a-f]{32}", conversation_id):
            raise ValueError("Invalid conversation ID")

        return (
            self.data_dir
            / conversation_id[:2]
            / f"{conversation_id}.xml"
        )

    @staticmethod
    def _bool_text(value: bool) -> str:
        if not isinstance(value, bool):
            raise ValueError("Expected a boolean value")

        return "true" if value else "false"

    @staticmethod
    def _read_bool(value: str) -> bool:
        return value in ("true", "1")

    def serialize(self, conversation: Conversation) -> bytes:
        """Convert a conversation into validated XML bytes."""

        conversation.validate()

        root = etree.Element(
            "conversation",
            id=conversation.conversation_id,
            created_at=conversation.created_at,
            updated_at=conversation.updated_at,
            is_pinned=self._bool_text(conversation.is_pinned)
        )

        if conversation.active_message_id is not None:
            root.set(
                "active_message_id",
                conversation.active_message_id
            )

        etree.SubElement(root, "title").text = conversation.title

        messages = etree.SubElement(root, "messages")

        for message in conversation.messages:
            message.__post_init__()

            element = etree.SubElement(
                messages,
                "message",
                id=message.message_id,
                role=message.role,
                created_at=message.created_at,
                feedback=message.feedback,
                deep_think=self._bool_text(message.deep_think),
                web_search=self._bool_text(message.web_search)
            )

            if message.parent_id is not None:
                element.set("parent_id", message.parent_id)

            etree.SubElement(
                element, "content"
            ).text = message.content

            etree.SubElement(
                element, "reasoning"
            ).text = message.reasoning

            attachments = etree.SubElement(
                element, "attachments"
            )

            for name in message.attachments:
                etree.SubElement(
                    attachments, "attachment"
                ).text = name

        # Validate the XML before saving.
        self.schema.assertValid(root)

        return etree.tostring(
            root,
            encoding="UTF-8",
            xml_declaration=True,
            pretty_print=True
        )

    def save(self, conversation: Conversation) -> Path:
        """Validate and safely replace the target XML file."""

        path = self.path_for(conversation.conversation_id)

        xml_data = self.serialize(conversation)

        path.parent.mkdir(parents=True, exist_ok=True)

        temp_path = None

        try:
            # Write to a temporary file first.
            with tempfile.NamedTemporaryFile(
                mode="wb",
                dir=path.parent,
                suffix=".tmp",
                delete=False
            ) as temp:

                temp_path = Path(temp.name)
                temp.write(xml_data)
                temp.flush()

                os.fsync(temp.fileno())

            # Replace the original file after a successful write.
            os.replace(temp_path, path)

        finally:
            if temp_path is not None:
                temp_path.unlink(missing_ok=True)

        return path

    def load(self, conversation_id: str) -> Conversation:
        """Read and validate one XML document."""

        path = self.path_for(conversation_id)

        parser = etree.XMLParser(
            resolve_entities=False,
            no_network=True,
            load_dtd=False
        )

        tree = etree.parse(str(path), parser)

        if tree.docinfo.doctype:
            raise ValueError("DOCTYPE is not supported")

        self.schema.assertValid(tree)

        root = tree.getroot()

        if root.get("id") != conversation_id:
            raise ValueError(
                "Conversation ID does not match file name"
            )

        messages = []

        for element in root.findall("messages/message"):

            messages.append(Message(
                message_id=element.get("id"),
                parent_id=element.get("parent_id"),
                role=element.get("role"),
                content=element.findtext(
                    "content", default=""
                ),
                created_at=element.get("created_at"),
                feedback=element.get("feedback"),
                reasoning=element.findtext(
                    "reasoning", default=""
                ),
                deep_think=self._read_bool(
                    element.get("deep_think")
                ),
                web_search=self._read_bool(
                    element.get("web_search")
                ),
                attachments=[
                    item.text or ""
                    for item in element.findall(
                        "attachments/attachment"
                    )
                ]
            ))

        return Conversation(
            conversation_id=root.get("id"),
            title=root.findtext("title"),
            created_at=root.get("created_at"),
            updated_at=root.get("updated_at"),
            is_pinned=self._read_bool(
                root.get("is_pinned")
            ),
            messages=messages,
            active_message_id=root.get("active_message_id")
        )

    def delete(self, conversation_id: str):
        """Remove a conversation XML file."""

        self.path_for(conversation_id).unlink()

    def iter_ids(self):
        """Yield stored IDs without loading conversation contents."""

        for path in self.data_dir.glob("*/*.xml"):

            if re.fullmatch(r"[0-9a-f]{32}", path.stem):
                if path.parent.name == path.stem[:2]:
                    yield path.stem
