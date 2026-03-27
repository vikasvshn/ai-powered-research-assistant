# AI Research Assistant Diagrams

## Full System Architecture

```mermaid
flowchart TB
    subgraph Frontend
        UI[HTML/JS UI<br/>Chat + Upload]
    end

    subgraph Backend["FastAPI Backend"]
        API[API Router]
        RATE[Rate Limiter]
        CHAT[Chat Service]
        MEM[Memory Manager]
        DOC[Document Processor]
    end

    subgraph Storage
        CHROMA[(ChromaDB<br/>Vector Store)]
        FILES[(File Storage<br/>uploads/)]
    end

    subgraph External
        OAI[OpenAI API<br/>Chat + Embeddings]
    end

    UI -->|HTTP/SSE| API
    API --> RATE
    RATE --> CHAT
    CHAT --> MEM
    CHAT --> DOC
    DOC --> CHROMA
    DOC --> FILES
    CHAT --> OAI
    DOC --> OAI
    MEM --> OAI
```

## API Sequence Diagram

```mermaid
sequenceDiagram
    participant U as User Browser
    participant F as FastAPI
    participant R as Rate Limiter
    participant D as Doc Processor
    participant C as Chat Service
    participant M as Memory Manager
    participant V as ChromaDB
    participant O as OpenAI API

    Note over U,O: Document Upload Flow
    U->>F: POST /api/upload (file)
    F->>D: process_file()
    D->>D: Extract text + chunk
    D->>O: Generate embeddings
    O-->>D: Embedding vectors
    D->>V: Store chunks + embeddings
    D-->>F: chunks_created
    F-->>U: UploadResponse

    Note over U,O: Chat Flow (Streaming)
    U->>F: POST /api/chat/stream
    F->>R: is_allowed?
    R-->>F: allowed
    F->>C: chat_stream()
    C->>M: get_context()
    M-->>C: conversation history
    C->>D: search(query)
    D->>V: query embeddings
    V-->>D: relevant chunks
    D-->>C: context documents
    C->>O: chat.completions.create(stream=True)
    loop Token Streaming
        O-->>C: token chunk
        C-->>F: yield token
        F-->>U: SSE event
    end
    C->>M: add_message()
```

## Deployment Topology

```mermaid
flowchart LR
    subgraph Docker["Docker Compose"]
        subgraph App["app container"]
            UV[Uvicorn] --> FA[FastAPI]
            FA --> SRC[src/]
            FA --> FE[frontend/]
        end
    end

    subgraph Volumes
        UPL[uploads/]
        CHR[chroma_data/]
    end

    subgraph External
        OAI[OpenAI API]
    end

    BROWSER[Browser] -->|:8000| UV
    App --> UPL
    App --> CHR
    FA --> OAI
```
