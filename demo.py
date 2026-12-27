from pathlib import Path
from conversation_library.manager import ConversationManager


def main():
    data_dir = Path(__file__).resolve().parent / "data" / "demo"
    manager = ConversationManager(str(data_dir))

    # Create a conversation
    conversation = manager.create_conversation("Database Study")
    cid = conversation.conversation_id

    print("1. Conversation Created")
    print("Title:", conversation.title)

    # Add messages
    manager.add_message(cid, "user", "What is XML?")
    reply = manager.add_message(
        cid, "assistant", "XML is a markup language."
    )

    print("\n2. Messages Added")
    for message in manager.get_active_history(cid):
        print(f"{message.role}: {message.content}")

    # Search conversations
    print("\n3. Keyword Search")
    results = manager.search("XML")
    print("Matching conversations:", len(results))

    # Manage conversation
    manager.rename_conversation(cid, "XML Database Study")
    manager.pin_conversation(cid, True)

    print("\n4. Conversation Updated")
    updated = manager.get_conversation(cid)
    print("New title:", updated.title)
    print("Pinned:", updated.is_pinned)

    # Revise a message
    manager.revise_message(
        cid, reply.message_id,
        "XML represents structured hierarchical data."
    )

    print("\n5. Message Version Management")
    for message in manager.get_active_history(cid):
        print(f"{message.role}: {message.content}")

    # Show XML persistence
    print("\n6. XML Persistence")
    xml_file = next(data_dir.rglob(f"{cid}.xml"), None)

    if xml_file is not None:
        print("XML file:", xml_file)
        print(xml_file.read_text(encoding="utf-8")[:500])

    # Reload stored conversation
    new_manager = ConversationManager(str(data_dir))
    restored = new_manager.get_conversation(cid)

    print("\n7. Persistence Verification")
    print("Reloaded title:", restored.title)
    print("Stored message count:", len(restored.messages))

    print("\nDemo completed successfully.")


if __name__ == "__main__":
    main()