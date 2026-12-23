# НБП/БП 2026 – Пројекат бр. 1б: RAG nad srpskom fudbalskom bazom znanja

Baza znanja: 96 članaka o fudbalu sa srpske Wikipedije (preslovljeno u latinicu).
Poređena su dva RAG pristupa:

- **A (prost):** fiksni fragmenti 500 karaktera (preklapanje 100), `intfloat/multilingual-e5-small`, FAISS `IndexFlatL2`, ChromaDB za tekst.
- **B (napredni):** fragmenti po sekcijama sa prefiksom `Članak › Sekcija:`, `intfloat/multilingual-e5-base`, HNSW u ChromaDB-u, reranker `BAAI/bge-reranker-v2-m3`.

Detaljan opis i rezultati su u `izvestaj_RAG.pdf`.

## Instalacija

```
python3 -m pip install -r requirements.txt
```

Za odgovore LLM-a (Groq, `openai/gpt-oss-120b`) potrebna je promenljiva okruženja:

```
export GROQ_API_KEY="..."
```

Ključ se ne nalazi u kodu.

## Pokretanje (redom)

| Korak | Komanda | Rezultat |
|---|---|---|
| 1 | `python3 preuzmi_wiki.py` | `fudbal_wiki.json` (već priložen, nije potrebno ponovo) |
| 2 | `python3 fragmentacija.py` | `fragmenti_a.json` (2563), `fragmenti_b.json` (2581) |
| 3 | `python3 pristup_a.py` | pravi FAISS indeks i Chroma kolekciju, pa prima pitanja |
| 4 | `python3 pristup_b.py` | pravi vektore i Chroma kolekciju sa HNSW, pa prima pitanja |
| 5 | `python3 evaluacija.py` | poređenje A i B, odgovori LLM-a, `rezultati_evaluacije.json` |

Indeksi (`indeks_a.faiss`, `vektori_b.npy`, folder `chroma_db/`) nisu priloženi zbog veličine;
koraci 3 i 4 ih sami naprave pri prvom pokretanju (modeli se preuzimaju sa Hugging Face-a).

Posle izmene fragmentacije ili modela treba obrisati `indeks_a.faiss`, `indeks_a_ids.json`,
`vektori_b.npy`, `indeks_b_ids.json` i `chroma_db/`, da bi se embeddinzi napravili ponovo.

## Ostalo

- `dijagnostika.py` – provera kombinacija biblioteka (torch / faiss / chromadb) zbog sudara
  OpenMP biblioteka na macOS-u; objašnjeno u izveštaju.
