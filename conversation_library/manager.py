from pathlib import Path

from .models import Conversation
from .xml_storage import XMLStorage
from .transaction import TransactionManager
from .search_engine import SearchIndex, SearchEngine


class ConversationManager:

    def __init__(self, data_dir="data"):
        self.data_dir = Path(data_dir)

        self.storage = XMLStorage(
            data_dir=self.data_dir / "conversations"
        )

        self.transaction = TransactionManager(
            lock_dir=self.data_dir / "locks"
        )

        self.index = SearchIndex(
            db_path=self.data_dir / "indexes" / "search.db"
        )

        self.search_engine = SearchEngine(
            self.storage, self.index
        )

    def _save(self, conversation):
        # Mark the previous index as outdated
        self.index.mark_dirty(conversation.conversation_id)

        # Save the original conversation
        self.storage.save(conversation)

        # Update the search index
        self.index.index_conversation(conversation)

    def create_conversation(self, title):
        conversation = Conversation(title)

        with self.transaction.lock(conversation.conversation_id):
            self._save(conversation)

        return conversation

    def get_conversation(self, conversation_id):
        with self.transaction.lock(conversation_id):
            return self.storage.load(conversation_id)

    def rename_conversation(self, conversation_id, title):

        with self.transaction.lock(conversation_id):

            conversation = self.storage.load(conversation_id)

            conversation.rename(title)

            self._save(conversation)

        return conversation

    def add_message(self, conversation_id, role, content, **kwargs):

        with self.transaction.lock(conversation_id):

            conversation = self.storage.load(conversation_id)

            message = conversation.add_message(
                role, content, **kwargs
            )

            self._save(conversation)

        return message

    def delete_conversation(self, conversation_id):

        with self.transaction.lock(conversation_id):

            self.index.mark_dirty(conversation_id)

            self.storage.delete(conversation_id)

            self.index.remove_conversation(conversation_id)

    def search(self, keyword, use_index=True):

        return self.search_engine.search(
            keyword, use_index
        )

    def list_conversations(self):

        conversations = []

        for cid in list(self.storage.iter_ids()):

            with self.transaction.lock(cid):

                # Skip conversations deleted by another process
                if not self.storage.path_for(cid).exists():
                    continue

                conversations.append(self.storage.load(cid))

        # Pinned conversations appear first,
        # followed by the most recently updated conversations
        conversations.sort(
            key=lambda c: (c.is_pinned, c.updated_at),
            reverse=True
        )

        return conversations

    def pin_conversation(self, conversation_id, pinned=True):

        with self.transaction.lock(conversation_id):

            conversation = self.storage.load(conversation_id)

            conversation.is_pinned = pinned

            conversation.touch()

            # Pinning does not change searchable content
            self.storage.save(conversation)

        return conversation

    def delete_multiple(self, conversation_ids):

        # Remove duplicate conversation IDs
        for cid in dict.fromkeys(conversation_ids):

            self.delete_conversation(cid)


    def revise_message(self, conversation_id, message_id,
                       content, **metadata):

        with self.transaction.lock(conversation_id):

            conversation = self.storage.load(conversation_id)

            message = conversation.revise_message(
                message_id, content, **metadata
            )

            self._save(conversation)

        return message

    def select_message(self, conversation_id, message_id):

        with self.transaction.lock(conversation_id):

            conversation = self.storage.load(conversation_id)

            conversation.select_message(message_id)

            self.storage.save(conversation)

        return conversation

    def get_active_history(self, conversation_id):

        conversation = self.get_conversation(conversation_id)

        return conversation.active_history()

    def set_feedback(self, conversation_id, message_id, feedback):

        if feedback not in ("none", "like", "dislike"):
            raise ValueError("Invalid feedback")

        with self.transaction.lock(conversation_id):

            conversation = self.storage.load(conversation_id)

            message = conversation.get_message(message_id)

            if message.role != "assistant":
                raise ValueError(
                    "Feedback is only for assistant messages"
                )

            message.feedback = feedback

            conversation.touch()

            self.storage.save(conversation)

        return message

    def copy_message(self, conversation_id, message_id):

        conversation = self.get_conversation(conversation_id)

        return conversation.get_message(message_id).content

    def export_conversation(self, conversation_id):

        conversation = self.get_conversation(conversation_id)

        return self.storage.serialize(conversation)