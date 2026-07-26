# Phase 10 — Architecture

Phase 10 adds **local embeddings + Qdrant vector search + RAG** endpoints on the
existing FastAPI serving layer.

## RAG flow

```mermaid
flowchart LR
    subgraph corpus [Corpus sources]
        kb["Curated knowledge\n(8 policy/FAQ/category docs)"]
        gold["gold.dim_products\n(120 product docs)"]
    end

    subgraph index [Index build]
        embed["fastembed\nBAAI/bge-small-en-v1.5\n384-dim ONNX"]
        qdrant[("Qdrant\nknowledge_base\ncollection")]
    end

    subgraph query [Query time]
        q["User question"]
        qembed["embed query"]
        search["nearest-neighbour\n(COSINE)"]
        ctx["Top-k contexts"]
        ans["Answer\n(extractive or Ollama)"]
    end

    kb --> embed
    gold --> embed
    embed --> qdrant
    q --> qembed --> search
    qdrant --> search
    search --> ctx --> ans
```

## Services

```mermaid
flowchart TB
    browser["Browser / curl"]

    subgraph project [Docker Compose: lakeforge]
        api["api (FastAPI)\n:8000\n/ai/search, /ai/ask, /ai/index"]
        qdrant["qdrant\n:6333\n(dashboard UI)"]
        pg[("postgres\niceberg catalog")]
        minio[("minio\nwarehouse + gold")]
    end

    browser --> api
    api -->|"PyIceberg read\ngold.dim_products"| pg
    api --> minio
    api -->|"upsert + query\nvectors"| qdrant
    browser -->|"Qdrant dashboard"| qdrant
```

## API endpoints

```mermaid
flowchart LR
    idx["POST /ai/index\n(re)build corpus + vectors"] --> q[("Qdrant")]
    srch["GET /ai/search?q=\nsemantic search"] --> q
    ask["GET /ai/ask?q=\nRAG answer"] --> q
    ask --> gen["extractive\n(or Ollama if set)"]
```

## Verified

- 128 documents indexed (8 KB + 120 products).
- Browser: http://localhost:8000/ai/ask?q=what%20is%20the%20return%20policy
- `/ai/search?q=return policy` → "Return & Refund Policy" (score 0.74).
- `/ai/ask?q=what is the return policy` → grounded 30-day policy text.
- Qdrant UI at `http://localhost:6333/dashboard`.
