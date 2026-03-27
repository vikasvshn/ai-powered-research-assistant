"""Example: Stream chat responses via SSE.

Usage:
    # Start the server first: make run
    python -m examples.streaming_demo
"""

import httpx


BASE_URL = "http://localhost:8000"


def main() -> None:
    # Create a session and send a streaming request
    client = httpx.Client(base_url=BASE_URL, timeout=60)

    resp = client.post("/api/session/new")
    session_id = resp.json()["session_id"]

    print("Streaming response:\n")

    with client.stream(
        "POST",
        "/api/chat/stream",
        json={"message": "What is artificial intelligence?", "session_id": session_id},
    ) as response:
        for line in response.iter_lines():
            if line.startswith("data: "):
                data = line[6:]
                if data == "[DONE]":
                    break
                print(data, end="", flush=True)

    print("\n\nDone.")
    client.close()


if __name__ == "__main__":
    main()
