import multiprocessing as mp
import unittest
from tempfile import TemporaryDirectory

from conversation_library.manager import ConversationManager


def add_messages(data_dir, conversation_id, worker_id, count):
    manager = ConversationManager(data_dir)

    for i in range(count):
        content = f"Worker {worker_id} message {i}"

        manager.add_message(
            conversation_id, "user", content
        )


class TestConcurrency(unittest.TestCase):

    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.manager = ConversationManager(self.temp.name)

    def run_workers(self, tasks):
        ctx = mp.get_context("spawn")

        with ctx.Pool(processes=4) as pool:
            pool.starmap(add_messages, tasks)

    def test_same_conversation(self):
        c = self.manager.create_conversation("Shared Chat")
        cid = c.conversation_id

        tasks = [
            (self.temp.name, cid, worker_id, 10)
            for worker_id in range(4)
        ]

        self.run_workers(tasks)

        loaded = self.manager.get_conversation(cid)

        expected = {
            f"Worker {w} message {i}"
            for w in range(4)
            for i in range(10)
        }

        actual = {m.content for m in loaded.messages}

        self.assertEqual(len(loaded.messages), 40)
        self.assertEqual(actual, expected)
        self.assertEqual(len(loaded.active_history()), 40)

        results = self.manager.search("Worker 3 message 9")
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].conversation_id, cid)

        print("\nSame conversation:")
        print("Expected messages: 40")
        print("Actual messages:", len(loaded.messages))
        print("Lost updates: 0")

    def test_different_conversations(self):
        conversations = [
            self.manager.create_conversation(f"Chat {i}")
            for i in range(4)
        ]

        tasks = [
            (self.temp.name, c.conversation_id, i, 10)
            for i, c in enumerate(conversations)
        ]

        self.run_workers(tasks)

        counts = []

        for i, c in enumerate(conversations):
            loaded = self.manager.get_conversation(
                c.conversation_id
            )

            expected = {
                f"Worker {i} message {j}"
                for j in range(10)
            }

            actual = {m.content for m in loaded.messages}

            self.assertEqual(len(loaded.messages), 10)
            self.assertEqual(actual, expected)

            counts.append(len(loaded.messages))

        print("\nDifferent conversations:")
        print("Expected messages: [10, 10, 10, 10]")
        print("Actual messages:", counts)
        print("Total messages:", sum(counts))


if __name__ == "__main__":
    mp.freeze_support()
    unittest.main()