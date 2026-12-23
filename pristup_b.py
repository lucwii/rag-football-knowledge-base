import json
import os
import time

import torch
import chromadb
import numpy as np
from sentence_transformers import CrossEncoder, SentenceTransformer

FRAGMENTI = "fragmenti_b.json"
MODEL = "intfloat/multilingual-e5-base"
RERANKER = "BAAI/bge-reranker-v2-m3"
VEKTORI_FAJL = "vektori_b.npy"   
IDS_FAJL = "indeks_b_ids.json"
CHROMA_FOLDER = "chroma_db"
KOLEKCIJA = "pristup_b"
BROJ_KANDIDATA = 20     

HNSW = {
    "space": "ip",       
    "max_neighbors": 32,    
    "ef_construction": 200,   
    "ef_search": 64,    
}

UREDJAJ = "cpu"


class PristupB:

    def __init__(self, indeks="hnsw", reranker=True):
        self.vrsta_indeksa = indeks
        print(f"Ucitavam model {MODEL} (uredjaj: {UREDJAJ}) ...", flush=True)
        self.model = SentenceTransformer(MODEL, device=UREDJAJ)
        self.reranker = None
        if reranker:
            print(f"Ucitavam reranker {RERANKER} ...", flush=True)
            self.reranker = CrossEncoder(RERANKER, max_length=512, device=UREDJAJ)

        if os.path.exists(VEKTORI_FAJL) and os.path.exists(IDS_FAJL):
            print("Ucitavam sacuvane vektore ...", flush=True)
            self.vektori = np.load(VEKTORI_FAJL)
            with open(IDS_FAJL, encoding="utf-8") as f:
                self.ids = json.load(f)
        else:
            self.vektori = self.napravi_embeddinge()

        print("Otvaram Chroma bazu ...", flush=True)
        self.chroma = chromadb.PersistentClient(path=CHROMA_FOLDER)
        self.kolekcija = self.pripremi_kolekciju()

        print(f"Spremno ({self.vrsta_indeksa}, {self.kolekcija.count()} fragmenata, "
              f"reranker: {'da' if self.reranker else 'ne'})", flush=True)


    def napravi_embeddinge(self):
        with open(FRAGMENTI, encoding="utf-8") as f:
            fragmenti = json.load(f)
        print(f"Pravim embeddinge za {len(fragmenti)} fragmenata (prvi put traje nekoliko minuta)...")

        tekstovi = ["passage: " + f["tekst"] for f in fragmenti]
        start = time.time()
        vektori = self.model.encode(tekstovi, batch_size=32, show_progress_bar=True,
                                    normalize_embeddings=True, convert_to_numpy=True).astype("float32")
        print(f"Embeddinzi gotovi za {time.time() - start:.1f} s, oblik matrice: {vektori.shape}")

        self.ids = [f["id"] for f in fragmenti]
        np.save(VEKTORI_FAJL, vektori)
        with open(IDS_FAJL, "w", encoding="utf-8") as f:
            json.dump(self.ids, f)
        return vektori


    def pripremi_kolekciju(self):
        try:
            kolekcija = self.chroma.get_collection(KOLEKCIJA, embedding_function=None)
            prostor = kolekcija.configuration.get("hnsw", {}).get("space")
            if kolekcija.count() == len(self.ids) and prostor == HNSW["space"]:
                return kolekcija                     
            self.chroma.delete_collection(KOLEKCIJA) 
        except Exception:
            pass                                 

        print("Pravim Chroma kolekciju sa HNSW indeksom ...", flush=True)
        with open(FRAGMENTI, encoding="utf-8") as f:
            fragmenti = json.load(f)
        kolekcija = self.chroma.create_collection(KOLEKCIJA, embedding_function=None,
                                                  configuration={"hnsw": HNSW})
        for i in range(0, len(fragmenti), 500):
            paket = fragmenti[i:i + 500]
            kolekcija.add(
                ids=[f["id"] for f in paket],
                documents=[f["tekst"] for f in paket],
                metadatas=[{"naslov": f["naslov"], "sekcija": f["sekcija"]} for f in paket],
                embeddings=self.vektori[i:i + 500].tolist(),
            )
        return kolekcija


    def pretrazi(self, pitanje, k=5):
        """Vraca (lista rezultata, vreme u sekundama). Rezultat: rang, id, naslov, sekcija, tekst, skor."""
        start = time.perf_counter()
        broj = max(BROJ_KANDIDATA, k) if self.reranker else k
        upit = self.model.encode(["query: " + pitanje], normalize_embeddings=True,
                                 convert_to_numpy=True).astype("float32")

        if self.vrsta_indeksa == "hnsw":
            r = self.kolekcija.query(query_embeddings=upit.tolist(), n_results=broj,
                                     include=["documents", "metadatas", "distances"])
            kandidati = [(i, d, m, 1 - u) for i, d, m, u in
                         zip(r["ids"][0], r["documents"][0], r["metadatas"][0], r["distances"][0])]
        else:
            slicnosti = self.vektori @ upit[0]
            najbolji = np.argsort(-slicnosti)[:broj]
            nadjeni_ids = [self.ids[p] for p in najbolji]
            r = self.kolekcija.get(ids=nadjeni_ids, include=["documents", "metadatas"])
            po_id = {i: (d, m) for i, d, m in zip(r["ids"], r["documents"], r["metadatas"])}
            kandidati = [(self.ids[p], *po_id[self.ids[p]], float(slicnosti[p])) for p in najbolji]

        self.vreme_rerankera = 0.0
        if self.reranker:
            start_r = time.perf_counter()
            ocene = self.reranker.predict([(pitanje, tekst) for _, tekst, _, _ in kandidati])
            kandidati = [(i, d, m, float(o)) for (i, d, m, _), o in zip(kandidati, ocene)]
            kandidati.sort(key=lambda kand: kand[3], reverse=True)
            self.vreme_rerankera = time.perf_counter() - start_r

        vreme = time.perf_counter() - start
        rezultati = []
        for rang, (id_, tekst, meta, skor) in enumerate(kandidati[:k], start=1):
            rezultati.append({"rang": rang, "id": id_, "naslov": meta["naslov"],
                              "sekcija": meta["sekcija"], "tekst": tekst, "skor": skor})
        return rezultati, vreme


if __name__ == "__main__":
    rag = PristupB()
    while True:
        pitanje = input("\nPitanje (Enter za kraj): ").strip()
        if not pitanje:
            break
        rezultati, vreme = rag.pretrazi(pitanje, k=5)
        print(f"Pretraga trajala {vreme * 1000:.0f} ms (od toga reranker {rag.vreme_rerankera * 1000:.0f} ms)")
        for r in rezultati:
            print(f"\n#{r['rang']}  [{r['id']}]  {r['naslov']} › {r['sekcija']}  (skor {r['skor']:.3f})")
            print("   " + r["tekst"])