"""Example: Interact with the research assistant API programmatically.

Usage:
    # Start the server first: make run
    python -m examples.api_usage
"""

import json

import httpx


BASE_URL = "http://localhost:8000"


def main() -> None:
    client = httpx.Client(base_url=BASE_URL, timeout=30)

    # 1. Health check
    resp = client.get("/api/health")
    print(f"Health: {resp.json()}")

    # 2. Create session
    resp = client.post("/api/session/new")
    session = resp.json()
    session_id = session["session_id"]
    print(f"Session: {session_id}")

    # 3. Upload a document
    sample_content = (
        "# AI Overview\n\n"
        "Artificial intelligence is the simulation of human intelligence by machines.\n\n"
        "## Machine Learning\n\n"
        "ML is a subset of AI that enables systems to learn from data.\n"
    )
    with open("/tmp/sample.md", "w") as f:
        f.write(sample_content)

    with open("/tmp/sample.md", "rb") as f:
        resp = client.post(
            "/api/upload",
            files={"file": ("sample.md", f, "text/markdown")},
            data={"session_id": session_id},
        )
    print(f"Upload: {resp.json()}")

    # 4. Chat (non-streaming)
    resp = client.post(
        "/api/chat",
        json={"message": "What is machine learning?", "session_id": session_id},
    )
    result = resp.json()
    print(f"\nQuestion: What is machine learning?")
    print(f"Answer: {result['answer']}")
    print(f"Sources: {json.dumps(result['sources'], indent=2)}")

    client.close()


if __name__ == "__main__":
    main()
