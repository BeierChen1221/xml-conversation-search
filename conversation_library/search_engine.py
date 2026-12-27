import sqlite3
from pathlib import Path
from contextlib import closing


class SearchIndex:

    def __init__(self, db_path="data/indexes/search.db"):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def _connect(self):
        return sqlite3.connect(str(self.db_path), timeout=30)

    def _initialize(self):
        # Create N-gram index tables
        with closing(self._connect()) as conn, conn:

            conn.execute("""
                CREATE TABLE IF NOT EXISTS ngrams (
                    gram TEXT NOT NULL,
                    conversation_id TEXT NOT NULL,
                    PRIMARY KEY (gram, conversation_id)
                )
            """)

            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_ngram_conversation
                ON ngrams (conversation_id)
            """)

            conn.execute("""
                CREATE TABLE IF NOT EXISTS ngram_indexed (
                    conversation_id TEXT PRIMARY KEY
                )
            """)

    @staticmethod
    def generate_ngrams(text, n):
        # Generate unique character N-grams
        text = text.casefold()

        return {
            text[i:i + n]
            for i in range(len(text) - n + 1)
        }

    @staticmethod
    def generate_trigrams(text):
        return SearchIndex.generate_ngrams(text, 3)

    def index_conversation(self, conversation):
        # Index the title and all message contents
        texts = [conversation.title]

        texts.extend(
            message.content
            for message in conversation.messages
        )

        grams = set()

        # Generate unigrams, bigrams and trigrams
        for text in texts:
            for n in (1, 2, 3):
                grams.update(self.generate_ngrams(text, n))

        cid = conversation.conversation_id

        with closing(self._connect()) as conn, conn:

            conn.execute(
                "DELETE FROM ngrams WHERE conversation_id = ?",
                (cid,)
            )

            conn.executemany(
                """
                INSERT INTO ngrams (gram, conversation_id)
                VALUES (?, ?)
                """,
                ((gram, cid) for gram in grams)
            )

            conn.execute(
                "INSERT OR IGNORE INTO ngram_indexed VALUES (?)",
                (cid,)
            )

    def mark_dirty(self, conversation_id):
        # Mark an index as outdated before XML modification
        with closing(self._connect()) as conn, conn:

            conn.execute(
                """
                DELETE FROM ngram_indexed
                WHERE conversation_id = ?
                """,
                (conversation_id,)
            )

    def remove_conversation(self, conversation_id):
        # Delete all index entries for a conversation
        with closing(self._connect()) as conn, conn:

            conn.execute(
                "DELETE FROM ngrams WHERE conversation_id = ?",
                (conversation_id,)
            )

            conn.execute(
                "DELETE FROM ngram_indexed WHERE conversation_id = ?",
                (conversation_id,)
            )

    def _query_candidates(self, conn, keyword):
        keyword = keyword.casefold()

        if not keyword:
            return set()

        # Select the N-gram length according to the keyword
        n = min(len(keyword), 3)

        grams = sorted(self.generate_ngrams(keyword, n))[:32]

        placeholders = ",".join("?" for _ in grams)

        query = f"""
            SELECT conversation_id
            FROM ngrams
            WHERE gram IN ({placeholders})
            GROUP BY conversation_id
            HAVING COUNT(*) = ?
        """

        rows = conn.execute(
            query,
            (*grams, len(grams))
        )

        return {row[0] for row in rows}

    def candidate_ids(self, keyword):
        with closing(self._connect()) as conn:
            return self._query_candidates(conn, keyword)

    def indexed_ids(self):
        with closing(self._connect()) as conn:

            rows = conn.execute(
                "SELECT conversation_id FROM ngram_indexed"
            )

            return {row[0] for row in rows}

    def search_plan(self, keyword):
        # Read both index results from one SQLite snapshot
        with closing(self._connect()) as conn, conn:

            conn.execute("BEGIN")

            candidates = self._query_candidates(conn, keyword)

            indexed = {
                row[0]
                for row in conn.execute(
                    "SELECT conversation_id FROM ngram_indexed"
                )
            }

            return candidates, indexed


class SearchEngine:

    def __init__(self, storage, index):
        self.storage = storage
        self.index = index

    @staticmethod
    def matches(conversation, keyword):
        # Verify the keyword against the original XML data
        keyword = keyword.casefold()

        if keyword in conversation.title.casefold():
            return True

        return any(
            keyword in message.content.casefold()
            for message in conversation.messages
        )

    def search(self, keyword, use_index=True):

        if not keyword:
            return []

        results = []

        if use_index:
            candidates, indexed = self.index.search_plan(keyword)

        for cid in self.storage.iter_ids():

            if use_index:
                # Include unindexed or outdated conversations
                if cid in indexed and cid not in candidates:
                    continue

            # Load and verify the original conversation
            conversation = self.storage.load(cid)

            if self.matches(conversation, keyword):
                results.append(conversation)

        return results