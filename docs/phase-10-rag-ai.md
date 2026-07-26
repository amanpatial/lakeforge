# Phase 10 — AI: Embeddings, Qdrant, RAG

---

## 1. Concept

Analytics dashboards answer **structured** questions ("revenue by category?").
Business users also ask **unstructured** questions ("What is our return policy?").
Phase 10 adds **Retrieval-Augmented Generation (RAG)**: embed documents, store
vectors in a database, retrieve the most relevant passages for a question, and
return a grounded answer.

```
Lakehouse (Gold products) + curated knowledge ──▶ embed ──▶ Qdrant
                                                              │
User question ──▶ embed ──▶ nearest-neighbour search ──▶ context ──▶ answer
```

The corpus is **grounded in our platform data** — not the open internet.

---

## 2. Why enterprises use it

- **Self-service knowledge.** Support, sales, and ops ask natural-language
  questions and get answers from internal docs + product catalog.
- **Grounded answers.** RAG retrieves from *your* data, reducing hallucination
  vs a bare LLM.
- **Composable with the lakehouse.** Gold marts become searchable knowledge;
  the same data that powers BI also powers AI.
- **Local-first option.** fastembed (ONNX) + Qdrant run entirely on your
  machine — no cloud API keys required for the lab.

---

## 3. Why these technologies were chosen

| Component | Choice | Why |
| --- | --- | --- |
| Embeddings | **fastembed** + `BAAI/bge-small-en-v1.5` | ONNX runtime, no PyTorch/GPU; 384-dim, fast on CPU; downloads once and caches |
| Vector DB | **Qdrant** | Open-source, Docker-friendly, REST + dashboard UI, good Python client |
| Corpus | Gold products + curated KB | Grounded in our lakehouse; products auto-indexed from `gold.dim_products` |
| Generation | Extractive (default) / Ollama (optional) | Works offline with no LLM; set `OLLAMA_URL` for generative RAG |

---

## 4. Alternative technologies

| We chose | Alternatives | Why not (here) |
| --- | --- | --- |
| fastembed | OpenAI embeddings, sentence-transformers | Cloud APIs need keys + network; sentence-transformers pulls PyTorch (heavy) |
| Qdrant | Pinecone, Weaviate, pgvector | Pinecone is cloud-only; pgvector is great but Qdrant gives a dedicated vector UI |
| Extractive RAG | OpenAI GPT, local Llama | Extractive works with zero LLM setup; Ollama is optional for generative answers |
| Index in API | Separate indexing job / Airflow DAG | For the lab, a POST `/ai/index` + CLI indexer is enough; production would schedule it |

---

## 5. Tradeoffs

- **Extractive answers** return the best-matching passage verbatim — accurate but
  not conversational. Add Ollama for generative synthesis.
- **Re-index on demand.** `POST /ai/index` recreates the collection; production
  would incremental-update on product/catalog changes.
- **Embedding model size.** `bge-small` is fast but not SOTA; `bge-base` or
  `bge-large` improve quality at the cost of speed/memory.
- **No chunking.** Each product is one doc; long PDFs would need text splitting.

---

## 6. Folder walkthrough

```
src/data_platform/ai/
├── embedding.py      # fastembed wrapper (BAAI/bge-small-en-v1.5, 384-dim)
├── documents.py      # corpus builder: KNOWLEDGE_DOCS + product_document()
├── rag.py            # index_corpus(), search(), ask() — Qdrant + RAG logic
└── indexer.py        # CLI: python -m data_platform.ai.indexer

docker/
└── ai.yml            # overlay: qdrant service (REST :6333, dashboard UI)

API endpoints (added to main.py):
  POST /ai/index      — (re)build the vector index
  GET  /ai/search?q=  — semantic search (top_k hits with scores)
  GET  /ai/ask?q=     — RAG: retrieve + synthesize answer
```

Corpus composition (128 docs in our run):

- **8 curated knowledge docs** — return policy, shipping, payments, loyalty,
  category overviews (Books, Electronics, Sports, Home).
- **120 product docs** — one per row in `gold.dim_products`.

---

## 7. Implementation

```bash
# Start core + API (with AI deps) + Qdrant, then build the index:
./scripts/dev-setup.sh ai

# Or manually:
docker compose -f docker-compose.yml -f docker/api.yml -f docker/ai.yml up -d --build
docker exec dp_api python -m data_platform.ai.indexer

# Try it (browser or curl):
open "http://localhost:8000/ai/ask?q=what%20is%20the%20return%20policy"
open http://localhost:8000/docs          # Swagger — try /ai/search and /ai/ask
open http://localhost:6333/dashboard     # Qdrant UI — browse the collection

curl "http://localhost:8000/ai/search?q=return%20policy&top_k=3"
curl "http://localhost:8000/ai/ask?q=what%20is%20the%20return%20policy"
```

Optional generative RAG (requires Ollama running locally):

```bash
export OLLAMA_URL=http://host.docker.internal:11434
export OLLAMA_MODEL=llama3.2
# restart api; /ai/ask will call Ollama instead of extractive fallback
```

---

## 8. Testing / verification

- **Index build:** `docker exec dp_api python -m data_platform.ai.indexer`
  → `Indexed 128 documents`.
- **Search:** `/ai/search?q=return policy` → top hit is "Return & Refund Policy"
  (score ~0.74).
- **Ask:** `/ai/ask?q=what is the return policy` → extractive answer with the
  30-day policy text; `generator: "extractive"`.
- **Product search:** `/ai/search?q=electronics warranty` → "Category: Electronics"
  (score ~0.83).
- **Unit tests:** `tests/unit/test_ai_documents.py` covers pure document builders.
- **Qdrant UI:** `http://localhost:6333/dashboard` — browse `knowledge_base`
  collection, inspect vectors/payloads.

---

## 9. Common mistakes

- **Forgetting to index.** Endpoints return 503 until `/ai/index` or the indexer
  CLI has run at least once.
- **Embedding model download on every restart.** Set `FASTEMBED_CACHE_PATH` (we
  mount a Docker volume) so the ONNX model persists.
- **Qdrant client/server version mismatch.** Keep them within one minor version
  (warning is harmless in the lab).
- **Expecting conversational answers without an LLM.** Default is extractive;
  set `OLLAMA_URL` for generative synthesis.

---

## 10. Platform complete

Phases 0–10 form an end-to-end **Modern Data Engineering Platform**:

```
Sources → Raw (MinIO) → Bronze (Spark) → Silver (Iceberg) → Gold (dbt)
                                    ↘ Streaming (Kafka → Bronze Iceberg)
Gold + Bronze → API (FastAPI) → Dashboard (Streamlit) + RAG (Qdrant)
```

See `docs/RUNBOOK.md` for step-by-step recreation from a clean clone, and
`docs/ADVANCED-ROADMAP.md` for what to build next.
