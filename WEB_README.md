# Web interface

A lightweight FastAPI and vanilla JavaScript interface for the existing XML conversation library. No Node.js, database server or frontend framework is required.

## Run locally

Copy the contents of this add-on into the repository root (the directory containing `conversation_library/` and `schemas/`), then run:

```bash
python -m pip install -r requirements-web.txt
python -m uvicorn web_app:app --host 127.0.0.1 --port 8000
```

Open http://127.0.0.1:8000 in a browser. Interactive API documentation is at http://127.0.0.1:8000/docs.

The first run initializes a small, synthetic archive in `data/web_demo/`. It does not modify the original experiment data. New messages and edits are persisted across restarts. To stop the server, press Ctrl+C.

To use another archive directory (optional), set `CONVERSATION_DATA_DIR` to its path before starting the server. Custom directories are not seeded. The original XML structure and indexing code are unchanged. Keep a backup before using the UI on important data.

## Features

- Create, rename, pin, delete and export conversations as XML.
- Append user or assistant records; revise messages without deleting the original version.
- Switch between the current conversation path and all stored versions.
- Search conversation titles and messages with the original indexed or full-scan implementations; compare timings and returned conversation IDs.
- Real data persistence, not static mock data. No chatbot inference is performed.

Search covers every stored version. A revised message becomes the endpoint of the active path, as defined by the original library. A small demo dataset may not benefit from indexing. Live comparison timings are measurements for that run, not the historical 10 GB benchmark results.

## Testing

```bash
python -m pip install httpx
python -m unittest discover -s tests -p test_web_app.py -v
```

## Limitations

This is a local single-user demonstration, with no login, authorization or production deployment configuration. Do not expose the server on the public internet. The UI exposes a subset of the original library's operations. The underlying concurrency and index semantics are unchanged.
