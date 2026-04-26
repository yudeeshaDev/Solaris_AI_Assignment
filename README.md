# Solaris Support - Multi-Agent AI System

Proof-of-concept for **Solaris Energy Solutions**: **Flask** API, **React (Vite)** chat UI, **LangGraph** (`router` → `technical` | `billing`), **Gemini**, **Chroma** RAG over `data/Solaris Energy Solutions.md`, and **per-session memory** using `thread_id` with LangGraph’s checkpointer.

## Prerequisites

- Python 3.10+
- Node.js 18+ (for the UI)
- A [Gemini API key](https://aistudio.google.com/app/apikey) (`GOOGLE_API_KEY` in `.env`)

## 1. Clone and install (backend)

Clone your repository, then go to the folder that contains this `README.md` (often `solaris_support`).

**Windows (PowerShell)**

```bash
cd solaris_support

python -m venv .venv                #This creates a .venv folder.
.\.venv\Scripts\Activate.ps1        #Then activate it

#Install dependencies:
pip install -r requirements.txt
pip install -e .
```

**macOS / Linux**

```bash
cd solaris_support
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pip install -e .
```

## 2. Environment

| Platform | Create `.env` from the example |
|----------|-------------------------------|
| Windows  | `copy .env.example .env`     |
| macOS / Linux | `cp .env.example .env`  |

Open `.env` and set:

`GOOGLE_API_KEY=<your gemini key>`

## 3. Run the backend

From `solaris_support` with the venv activated:

```bash
python web_demo.py
```

In the terminal, use the line **`Starting Solaris demo at http://127.0.0.1:PORT`**. The real **PORT** may not be `5000` if that port is busy. The API serves `GET /` (small JSON) and `POST /chat` (the UI calls this).

## 4. Run the frontend (second terminal)

If the backend **PORT** is not **5000**, point the Vite dev proxy at it **before** `npm run dev`.

**Windows (PowerShell)** - change `8000` to your backend PORT if needed:

```powershell
$env:VITE_BACKEND_URL="http://127.0.0.1:8000"
cd ui
npm install
npm run dev
```

**macOS / Linux**

```bash
export VITE_BACKEND_URL=http://127.0.0.1:8000
cd ui
npm install
npm run dev
```

Open the URL Vite prints (usually `http://127.0.0.1:5173`). 

---

## Analytical Questions

### 1. Orchestration Choice: Graph-based vs Linear Chain

**Pros of a graph-based approach**

- **Routing - only pay for RAG when it matters.** When a customer asks a billing question, there is no point running a vector search over the Solaris manual - that is wasted time and API calls. With a graph, the **router** sends billing queries straight to the billing agent and technical queries through RAG. Each path only does what it needs.


- **Clean separation between flows.** The two agents **stay separated by design**: each user turn follows **one** branch after the router. If something breaks in the billing path, the technical path remains a separate node you can test and change on its own. In a **linear chain**, one broken step can block the rest of the run.


- **Extending the system** is also easy: add a new node and a conditional edge (for example in `workflow.py`). The rest of the graph doesn't need to change.

**Cons of a graph-based approach**

If the system only ever did **one** thing - say, always answered technical questions with **no** routing - a linear chain would be simpler and easier to read. Graphs add overhead when there is only one path anyway.

**Why the graph fits this problem**

Billing and technical are **fundamentally different**: one path should search the knowledge base, the other should not. Running retrieval on every billing question would be wasteful; the graph **avoids** that by branching first.

---

### 2. Failure Analysis: Debugging Wrong Retrieval

When the agent gives a wrong answer, the cause could be in one of three places the chunks, the embeddings, or the prompt. so it is better to debug it step by step.

**Step 1 - Chunking**

Print what the retriever actually returns for the failing query:

```python
docs = retriever.invoke("what does error E-02 mean?")
for doc in docs:
    print(doc.page_content)
    print("---")
```

If the correct answer is not showing up in the retrieved chunks, then the problem is most likely how the document was split before storing it in the vector database.

This usually means the content was broken into chunks in the wrong way. For example, the answer might be split between two chunks, cut in the middle of a sentence, or stored under a section that is too large or too messy to retrieve properly.

In this project, the document is split using `RecursiveCharacterTextSplitter`. That works, but since the file is in markdown format, a markdown-aware splitter (for example one that splits by headings and sections) may work better.

To fix this, I would try:

- changing the `chunk_size`
- changing the `chunk_overlap`
- or using a better splitter for markdown files

After changing that, I would delete the old vector database, create embeddings again, and test retrieval one more time.

**Step 2 - Embeddings**

If the correct text exists in the knowledge base but irrelevant chunks are ranking above it, the issue is in how the query and documents are being matched. Compare the similarity score between the query and the correct chunk versus the wrong chunks being returned. A low score on the correct chunk points to the embedding model. Switch to a different Gemini embedding model in `config.py`, re-index fully, and measure again on a fixed set of test queries.

**Step 3 - Prompt**

If the retrieved chunks clearly contain the correct answer but the model still responds incorrectly, the prompt is not grounding the model to the retrieved context. To isolate this, bypass retrieval entirely and inject the correct chunk manually into the prompt. If the model still fails, the prompt needs an explicit instruction such as:

```
Answer only using the context below.
If the answer is not in the context, say you don't know.
Do not use outside knowledge.
```

---

### 3. Scaling to 1,000 Concurrent Users

**Handle LLM traffic carefully**

If too many users send requests at the same time, the LLM can become slow or hit rate limits. To avoid that, I would queue requests, retry failed ones, and cache common answers so the system does not call the model for the same question again and again. For simple tasks like routing, I would use a smaller and cheaper model.

**Keep RAG fast**

The knowledge base should already be loaded and ready when the app starts. Embeddings should be created in advance, not during live requests. I would also tune things like chunk size and how many results are retrieved so search stays fast. If usage grows more, I would move the vector store to a dedicated service like Qdrant or Pinecone.

**Make the app easier to scale**

I would keep the app servers simple and stateless, so more servers can be added when traffic increases. Shared parts like memory and vector search should be stored outside the app, so every server can access the same data. I would also use async handling so the server can manage more users while waiting for LLM responses.

---

## Architecture Overview

```
User Message
      │
      ▼
┌─────────────┐
│ Router Node │  ← LLM classifies intent: "technical" or "billing"
└──────┬──────┘
       │
  ┌────┴─────┐
  │          │
  ▼          ▼
┌──────────┐ ┌─────────┐
│Technical │ │ Billing │
│  Agent   │ │  Agent  │
│(RAG+LLM) │ │ (LLM)   │
└──────────┘ └─────────┘
       └────┬─────┘
            ▼
     Response to User
   (saved to thread memory)

```


| File | Role |
|---|---|
| `rag/vector_store.py` | Builds/loads Chroma vector index from the Solaris KB |
| `agents/router.py` | LLM-based intent classifier → `technical` or `billing` |
| `agents/technical.py` | Retrieve-then-Generate using ChromaDB + Gemini |
| `agents/billing.py` | Billing, refund, and payment policy; no RAG (LLM only) |
| `graph/state.py` | `AgentState` schema (`messages`, `next_step`) |
| `graph/workflow.py` | LangGraph `StateGraph` wiring all nodes together |
| `web_demo.py` | Flask API (`GET /`, `POST /chat`) |

---


## Verifying the Memory Test

**Same thread remembers:**
```
Thread ID: demo-1  →  "Hi, my name is Kamal."
Thread ID: demo-1  →  "What was my name again?"
Expected           →  "Your name is Kamal."
```

**Different thread does not carry over:**
```
Thread ID: demo-2  →  "What was my name again?"
Expected           →  "I don't have any record of your name."
```

---
