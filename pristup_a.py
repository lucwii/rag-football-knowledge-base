import json
import os
import time

import torch
from sentence_transformers import SentenceTransformer

import chromadb
import faiss

FRAGMENTI = "fragmenti_a.json"
MODEL = "intfloat/multilingual-e5-small"
FAISS_FAJL = "indeks_a.faiss" 
IDS_FAJL = "indeks_a_ids.json"
CHROMA_FOLDER = "chroma_db"
KOLEKCIJA = "pristup_a"
UREDJAJ = "cpu"


class PristupA:

    def __init__(self):
        print(f"Ucitavam model {MODEL} (uredjaj: {UREDJAJ}) ...")
        self.model = SentenceTransformer(MODEL, device=UREDJAJ)
        self.chroma = chromadb.PersistentClient(path=CHROMA_FOLDER)

        sve_postoji = os.path.exists(FAISS_FAJL) and os.path.exists(IDS_FAJL)
        if sve_postoji:
            self.kolekcija = self.chroma.get_or_create_collection(KOLEKCIJA, embedding_function=None)
            sve_postoji = self.kolekcija.count() > 0

        if sve_postoji:
            self.indeks = faiss.read_index(FAISS_FAJL)
            with open(IDS_FAJL, encoding="utf-8") as f:
                self.ids = json.load(f)
            print(f"Ucitan gotov indeks: {self.indeks.ntotal} fragmenata")
        else:
            self.izgradi()


    def izgradi(self):
        with open(FRAGMENTI, encoding="utf-8") as f:
            fragmenti = json.load(f)
        print(f"Pravim embeddinge za {len(fragmenti)} fragmenata (prvi put traje par minuta)...")

        tekstovi = ["passage: " + f["tekst"] for f in fragmenti]
        start = time.time()
        vektori = self.model.encode(tekstovi, batch_size=32, show_progress_bar=True,
                                    normalize_embeddings=True, convert_to_numpy=True).astype("float32")
        print(f"Embeddinzi gotovi za {time.time() - start:.1f} s, oblik matrice: {vektori.shape}")

        self.indeks = faiss.IndexFlatL2(vektori.shape[1])
        self.indeks.add(vektori)
        self.ids = [f["id"] for f in fragmenti] 
        faiss.write_index(self.indeks, FAISS_FAJL)
        with open(IDS_FAJL, "w", encoding="utf-8") as f:
            json.dump(self.ids, f)

        try:
            self.chroma.delete_collection(KOLEKCIJA)
        except Exception:
            pass
        self.kolekcija = self.chroma.create_collection(KOLEKCIJA, embedding_function=None)
        for i in range(0, len(fragmenti), 500):
            paket = fragmenti[i:i + 500]
            self.kolekcija.add(
                ids=[f["id"] for f in paket],
                documents=[f["tekst"] for f in paket],
                metadatas=[{"naslov": f["naslov"]} for f in paket],
                embeddings=vektori[i:i + 500].tolist(),
            )
        print(f"Sacuvano: {FAISS_FAJL}, {IDS_FAJL} i Chroma kolekcija '{KOLEKCIJA}' ({self.kolekcija.count()})")


    def pretrazi(self, pitanje, k=5):
        """Vraca (lista rezultata, vreme u sekundama). Rezultat: rang, id, naslov, tekst, udaljenost."""
        start = time.perf_counter()

        upit = self.model.encode(["query: " + pitanje], normalize_embeddings=True,
                                 convert_to_numpy=True).astype("float32")
        udaljenosti, pozicije = self.indeks.search(upit, k)
        nadjeni_ids = [self.ids[p] for p in pozicije[0]]

        r = self.kolekcija.get(ids=nadjeni_ids, include=["documents", "metadatas"])
        po_id = {i: (d, m) for i, d, m in zip(r["ids"], r["documents"], r["metadatas"])}

        vreme = time.perf_counter() - start
        rezultati = []
        for rang, (id_, udalj) in enumerate(zip(nadjeni_ids, udaljenosti[0]), start=1):
            tekst, meta = po_id[id_]
            rezultati.append({"rang": rang, "id": id_, "naslov": meta["naslov"],
                              "tekst": tekst, "udaljenost": float(udalj)})
        return rezultati, vreme


if __name__ == "__main__":
    rag = PristupA()
    while True:
        pitanje = input("\nPitanje (Enter za kraj): ").strip()
        if not pitanje:
            break
        rezultati, vreme = rag.pretrazi(pitanje, k=5)
        print(f"Pretraga trajala {vreme * 1000:.0f} ms")
        for r in rezultati:
            print(f"\n#{r['rang']}  [{r['id']}]  {r['naslov']}  (udaljenost {r['udaljenost']:.3f})")
            print("   " + r["tekst"]) 