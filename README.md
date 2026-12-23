# ⚽ Serbian Football RAG: Naive vs. Advanced Retrieval

![Python](https://img.shields.io/badge/Python-3.9+-3776AB?logo=python&logoColor=white)
![PyTorch](https://img.shields.io/badge/PyTorch-EE4C2C?logo=pytorch&logoColor=white)
![Hugging Face](https://img.shields.io/badge/Hugging%20Face-Sentence%20Transformers-FFD21E?logo=huggingface&logoColor=black)
![FAISS](https://img.shields.io/badge/FAISS-vector%20search-0467DF)
![ChromaDB](https://img.shields.io/badge/ChromaDB-vector%20database-FF6446)
![Groq](https://img.shields.io/badge/Groq-LLM%20inference-F55036)

An end-to-end **Retrieval-Augmented Generation (RAG)** system for question answering over a Serbian-language football knowledge base. It covers data ingestion, chunking, multilingual embeddings, vector search, cross-encoder reranking and grounded LLM answers with citations.

The project implements two retrieval pipelines and benchmarks them on the same questions. The advanced pipeline raises **MRR from 0.508 to 0.875** and **Hit@1 from 38% to 81%** over the naive baseline.

## Highlights

- **Two-stage retrieval:** dense bi-encoder search over an HNSW index, followed by cross-encoder reranking of the top 20 candidates.
- **Context-aware chunking:** section-based chunks carry an `Article › Section:` prefix, so a sentence stays searchable even when it never names the match or year it describes.
- **Quantitative evaluation:** Hit@1/3/5, MRR and latency on 16 hand-written questions, with ablations for the reranker and the index type.
- **Low-resource language NLP:** Serbian Wikipedia text is transliterated from Cyrillic to Latin and embedded with multilingual models.
- **Grounded generation:** the LLM is instructed to answer only from the retrieved chunks, cite them, and say when the answer is missing.
- **Resilient ingestion:** the Wikipedia API client handles rate limits (`Retry-After`), retries and resuming after interruption.

## Architecture

```mermaid
flowchart TD
    W[Serbian Wikipedia API<br/>96 articles] --> T[Cleaning and<br/>Cyrillic to Latin transliteration]

    T --> A1[Fixed-size chunks<br/>500 chars, 100 overlap]
    T --> B1[Section-based chunks<br/>with context prefix]

    subgraph A[Pipeline A: naive]
        A1 --> A2[multilingual-e5-small<br/>384 dimensions]
        A2 --> A3[FAISS IndexFlatL2<br/>exact search]
    end

    subgraph B[Pipeline B: advanced]
        B1 --> B2[multilingual-e5-base<br/>768 dimensions]
        B2 --> B3[ChromaDB HNSW<br/>top 20 candidates]
        B3 --> B4[bge-reranker-v2-m3<br/>cross-encoder]
    end

    A3 --> L[Top 5 chunks to LLM<br/>gpt-oss-120b via Groq]
    B4 --> L
    L --> R[Answer with citations]
```

| | A: Naive RAG | B: Advanced RAG |
|---|---|---|
| **Chunking** | Fixed 500 characters, 100 overlap | By section and paragraph, with context prefix |
| **Chunks** | 2,563 | 2,581 |
| **Embeddings** | `intfloat/multilingual-e5-small` | `intfloat/multilingual-e5-base` |
| **Vector index** | FAISS `IndexFlatL2` (exact) | ChromaDB HNSW (approximate) |
| **Reranker** | None | `BAAI/bge-reranker-v2-m3` |

## Results

| Variant | Hit@1 | Hit@3 | Hit@5 | MRR | Avg. retrieval time |
|---|:---:|:---:|:---:|:---:|---:|
| A: naive | 0.38 | 0.62 | 0.69 | 0.508 | 27 ms |
| B without reranker | 0.69 | 0.81 | 0.81 | 0.765 | 34 ms |
| B without reranker, exact search | 0.69 | 0.81 | 0.81 | 0.765 | 33 ms |
| **B: full pipeline** | **0.81** | **0.94** | **0.94** | **0.875** | 6,973 ms |

Measured on CPU. Timings vary between runs, so they differ slightly from those in the report.

**Key findings**

- **Chunking, the larger embedding model and the index change** together account for most of the gain (MRR +0.257) with almost no added latency.
- **Reranking** adds another +0.110 MRR but takes about 7 s per query on CPU. Without it, pipeline B is a good speed/quality trade-off.
- **HNSW matched exact search** on all 16 questions. At this corpus size it offers no speed advantage.
- **Larger chunks can hide minor facts:** on one question, A ranked the source first while B missed it in the top 20.

The test set is small and written by the project author, so the results show a trend rather than precise percentages.

## Tech Stack

| Area | Tools |
|---|---|
| Language | Python |
| Embeddings and reranking | PyTorch, Sentence Transformers, Hugging Face models |
| Vector search and storage | FAISS, ChromaDB (HNSW), NumPy |
| LLM | `openai/gpt-oss-120b` via the Groq API |
| Data source | Wikipedia (MediaWiki) API |

## Getting Started

```bash
git clone https://github.com/lucwii/rag-football-knowledge-base.git
cd rag-football-knowledge-base
python3 -m pip install -r requirements.txt
```

The dataset and prebuilt indexes are included, so you can start asking questions (in Serbian, Latin script) right away. Models are downloaded from Hugging Face on first use.

```bash
python3 pristup_a.py   # naive pipeline
python3 pristup_b.py   # advanced pipeline
```

These interactive scripts return the top 5 retrieved chunks. LLM answers are generated during evaluation, for the three main questions, and need a Groq API key:

```bash
export GROQ_API_KEY="..."   # optional; LLM answers are skipped without it
python3 evaluacija.py
```

<details>
<summary><b>Rebuilding everything from scratch</b></summary>

After changing the chunking or the embedding models, delete the old indexes:

```bash
rm -rf indeks_a.faiss indeks_a_ids.json vektori_b.npy indeks_b_ids.json chroma_db/
```

Then run the steps in order:

| Step | Command | Output |
|:---:|---|---|
| 1 | `python3 preuzmi_wiki.py` | `fudbal_wiki.json` (skips articles already downloaded) |
| 2 | `python3 fragmentacija.py` | `fragmenti_a.json`, `fragmenti_b.json` |
| 3 | `python3 pristup_a.py` | FAISS index and Chroma collection |
| 4 | `python3 pristup_b.py` | Embeddings and Chroma HNSW collection |
| 5 | `python3 evaluacija.py` | `rezultati_evaluacije.json` |

</details>

## Project Structure

```
├── preuzmi_wiki.py             # Wikipedia ingestion and transliteration
├── fragmentacija.py            # Both chunking strategies
├── pristup_a.py                # Pipeline A: naive RAG
├── pristup_b.py                # Pipeline B: advanced RAG
├── evaluacija.py               # Benchmark, ablations and LLM answers
├── dijagnostika.py             # Diagnoses OpenMP conflicts on macOS
├── fudbal_wiki.json            # Source articles
├── fragmenti_*.json            # Chunks
├── indeks_*, vektori_b.npy     # Vector index, embeddings and ID maps
├── chroma_db/                  # ChromaDB storage
├── rezultati_evaluacije.json   # Evaluation results
└── izvestaj_RAG (1).pdf        # Full report (in Serbian)
```

## Engineering Notes

PyTorch and FAISS each ship their own OpenMP runtime, which caused segmentation faults on macOS when FAISS built an HNSW graph. `dijagnostika.py` isolates the problem by testing library combinations in separate processes. The fix was to use ChromaDB's built-in HNSW index for pipeline B.

## Report

The methodology, per-question rankings and discussion are in the [full report (PDF, in Serbian)](izvestaj_RAG%20%281%29.pdf).

Developed as a university database systems project (NBP/BP 2026). Article text comes from [Serbian Wikipedia](https://sr.wikipedia.org), available under CC BY-SA.
