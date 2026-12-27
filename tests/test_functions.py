import unittest
from tempfile import TemporaryDirectory
from conversation_library.manager import ConversationManager


class TestConversationFunctions(unittest.TestCase):

    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.manager = ConversationManager(self.temp.name)

    def test_create_and_read(self):
        c = self.manager.create_conversation("Database Study")

        loaded = self.manager.get_conversation(
            c.conversation_id
        )

        self.assertEqual(c.title, loaded.title)

    def test_rename(self):
        c = self.manager.create_conversation("Original")

        self.manager.rename_conversation(
            c.conversation_id, "Updated"
        )

        loaded = self.manager.get_conversation(
            c.conversation_id
        )

        self.assertEqual(loaded.title, "Updated")

    def test_pin(self):
        c = self.manager.create_conversation("Database")

        self.manager.pin_conversation(c.conversation_id)

        loaded = self.manager.get_conversation(
            c.conversation_id
        )

        self.assertTrue(loaded.is_pinned)

    def test_batch_delete(self):
        a = self.manager.create_conversation("A")
        b = self.manager.create_conversation("B")

        self.manager.delete_multiple([
            a.conversation_id,
            b.conversation_id
        ])

        self.assertEqual(self.manager.list_conversations(), [])

    def test_message_version(self):
        c = self.manager.create_conversation("Test")

        old = self.manager.add_message(
            c.conversation_id, "user", "Original"
        )

        self.manager.revise_message(
            c.conversation_id, old.message_id, "Updated"
        )

        loaded = self.manager.get_conversation(
            c.conversation_id
        )

        self.assertEqual(len(loaded.messages), 2)

        self.manager.select_message(
            c.conversation_id, old.message_id
        )

        history = self.manager.get_active_history(
            c.conversation_id
        )

        self.assertEqual(history[-1].content, "Original")

    def test_feedback(self):
        c = self.manager.create_conversation("Test")

        message = self.manager.add_message(
            c.conversation_id, "assistant", "XML stores data"
        )

        self.manager.set_feedback(
            c.conversation_id, message.message_id, "like"
        )

        loaded = self.manager.get_conversation(
            c.conversation_id
        )

        self.assertEqual(
            loaded.get_message(message.message_id).feedback,
            "like"
        )

    def test_invalid_feedback(self):
        c = self.manager.create_conversation("Test")

        message = self.manager.add_message(
            c.conversation_id, "user", "Question"
        )

        with self.assertRaises(ValueError):
            self.manager.set_feedback(
                c.conversation_id, message.message_id, "like"
            )

    def test_search_accuracy(self):
        a = self.manager.create_conversation("First")
        b = self.manager.create_conversation("Second")

        self.manager.add_message(
            a.conversation_id, "user", "database"
        )

        self.manager.add_message(
            b.conversation_id, "user", "dat ata tab"
        )

        results = self.manager.search("datab")

        self.assertEqual(
            [c.conversation_id for c in results],
            [a.conversation_id]
        )

    def test_short_keyword_search(self):
        c = self.manager.create_conversation("Test")

        self.manager.add_message(
            c.conversation_id, "user", "XML AI 数据库"
        )

        for keyword in ("X", "AI", "数据", "数据库"):
            with self.subTest(keyword=keyword):

                indexed = self.manager.search(keyword, True)
                scanned = self.manager.search(keyword, False)

                self.assertEqual(
                    {x.conversation_id for x in indexed},
                    {c.conversation_id}
                )

                self.assertEqual(
                    {x.conversation_id for x in indexed},
                    {x.conversation_id for x in scanned}
                )

    def test_index_update(self):
        c = self.manager.create_conversation("Original")

        self.manager.rename_conversation(
            c.conversation_id, "Updated"
        )

        self.assertEqual(
            len(self.manager.search("Original")), 0
        )

        self.assertEqual(
            len(self.manager.search("Updated")), 1
        )


if __name__ == "__main__":
    unittest.main()