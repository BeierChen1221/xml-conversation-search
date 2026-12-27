from pathlib import Path
from filelock import FileLock


class TransactionManager:
    def __init__(self, lock_dir="data/locks", timeout=10):
        self.lock_dir = Path(lock_dir)
        self.lock_dir.mkdir(parents=True, exist_ok=True)
        self.timeout = timeout

    def lock(self, conversation_id):
        # Create an independent lock for each conversation
        lock_path = self.lock_dir / f"{conversation_id}.lock"

        return FileLock(str(lock_path), timeout=self.timeout)