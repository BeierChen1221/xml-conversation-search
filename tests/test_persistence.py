import unittest
from tempfile import TemporaryDirectory
from conversation_library.manager import ConversationManager


class TestPersistence(unittest.TestCase):

    def test_reload_conversation(self):

        with TemporaryDirectory() as data_dir:

            manager = ConversationManager(data_dir)

            c = manager.create_conversation("Database Study")

            manager.add_message(
                c.conversation_id, "user", "What is XML?"
            )

            manager.add_message(
                c.conversation_id, "assistant",
                "XML stores structured data."
            )

            original = manager.get_conversation(
                c.conversation_id
            )

            # Create a new manager using existing stored data
            new_manager = ConversationManager(data_dir)

            loaded = new_manager.get_conversation(
                c.conversation_id
            )

            self.assertEqual(original, loaded)

            results = new_manager.search("structured")

            self.assertEqual(len(results), 1)

            self.assertEqual(
                results[0].conversation_id,
                c.conversation_id
            )


if __name__ == "__main__":
    unittest.main()