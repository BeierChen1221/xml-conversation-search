import argparse
import random
import shutil
import time
from pathlib import Path

from conversation_library.models import Conversation
from conversation_library.xml_storage import XMLStorage


TOPICS = {
    "Database": [
        "Database systems store and manage structured data.",
        "Indexes improve query performance.",
        "Transactions maintain data consistency."
    ],
    "Machine Learning": [
        "Machine learning models learn patterns from data.",
        "Training and testing datasets are separated.",
        "Model evaluation measures prediction accuracy."
    ],
    "Python": [
        "Python supports object-oriented programming.",
        "Functions help organise reusable code.",
        "Data structures include lists and dictionaries."
    ],
    "Computer Networks": [
        "Network protocols support communication.",
        "Packets transfer information between devices.",
        "Network latency affects transmission performance."
    ],
    "Data Science": [
        "Data cleaning improves data quality.",
        "Statistical analysis helps identify patterns.",
        "Visualisation makes results easier to understand."
    ]
}


def generate_dataset(target_mb):
    random.seed(42)

    target_bytes = target_mb * 1_000_000

    output_dir = Path(
        f"data/benchmarks/{target_mb}MB"
    )

    if output_dir.exists() and any(output_dir.iterdir()):
        raise FileExistsError(
            f"Dataset already exists: {output_dir}"
        )

    output_dir.mkdir(parents=True, exist_ok=True)

    if shutil.disk_usage(output_dir).free < target_bytes:
        raise OSError("Insufficient disk space")

    storage = XMLStorage(
        data_dir=output_dir / "conversations"
    )

    total_bytes = 0
    conversation_count = 0
    message_count = 0

    start = time.perf_counter()

    while total_bytes < target_bytes:

        topic = random.choice(list(TOPICS))

        c = Conversation(
            f"{topic} Study {conversation_count + 1}"
        )

        num_messages = random.randrange(32, 65, 2)

        for i in range(num_messages):

            role = "user" if i % 2 == 0 else "assistant"

            content = " ".join(
                random.choices(
                    TOPICS[topic],
                    k=random.randint(20, 80)
                )
            )

            # Add a rare keyword for search testing
            if conversation_count % 100 == 0 and i == 0:
                content += " benchmark needle"

            c.add_message(role, content)

        xml_data = storage.serialize(c)

        if total_bytes + len(xml_data) > target_bytes:
            break

        path = storage.save(c)

        total_bytes += path.stat().st_size
        conversation_count += 1
        message_count += num_messages

        if conversation_count % 100 == 0:
            print(
                f"Generated: {total_bytes / 1e6:.2f} MB",
                flush=True
            )

    elapsed = time.perf_counter() - start

    print("\nDataset generation completed")
    print("Target size:", target_mb, "MB")
    print(f"Actual size: {total_bytes / 1e6:.2f} MB")
    print("Conversations:", conversation_count)
    print("Messages:", message_count)
    print(f"Generation time: {elapsed:.3f} seconds")
    print("Output directory:", output_dir)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--size",
        type=int,
        required=True
    )

    args = parser.parse_args()

    if args.size <= 0:
        parser.error("--size must be positive")

    generate_dataset(args.size)