import os
import subprocess
import sys

UCITAJ_MODELE = """
import time
e5 = SentenceTransformer('intfloat/multilingual-e5-base', device='cpu')
m = CrossEncoder('BAAI/bge-reranker-v2-m3', max_length=512, device='cpu')
parovi = [('Koliko svetskih prvenstava je osvojio Pele?', 'Pele je brazilski fudbaler koji je osvojio tri svetska prvenstva. ' * 6)] * 20
m.predict(parovi[:2])
s = time.time(); m.predict(parovi); t = time.time() - s
print(f'OK, reranker 20 parova: {t:.2f} s')
"""
ST = "from sentence_transformers import CrossEncoder, SentenceTransformer\n"

KOMBINACIJE = [
    ("a) samo torch (bez faiss i chromadb)",            "import torch\n" + ST),
    ("b) torch + faiss (bez chromadb)",                  "import torch\nimport faiss\n" + ST),
    ("c) torch + chromadb (bez faiss)",                  "import torch\nimport chromadb\n" + ST),
    ("d) torch + chromadb + faiss, 1. put",              "import torch\nimport chromadb\nimport faiss\n" + ST),
    ("e) torch + chromadb + faiss, 2. put",              "import torch\nimport chromadb\nimport faiss\n" + ST),
    ("f) torch + chromadb + faiss, 3. put",              "import torch\nimport chromadb\nimport faiss\n" + ST),
    ("g) tacno kao pristup_b.py (numpy pre ST)",         "import json, os, time\nimport torch\nimport chromadb\nimport faiss\nimport numpy as np\n" + ST),
]

for ime, importi in KOMBINACIJE:
    print(ime, "... ", end="", flush=True)
    try:
        r = subprocess.run([sys.executable, "-W", "ignore", "-c", importi + UCITAJ_MODELE],
                           capture_output=True, text=True, timeout=300)
        if r.returncode == 0:
            print(r.stdout.strip().splitlines()[-1])
        else:
            poslednji = (r.stderr.strip().splitlines() or ["(nema poruke)"])[-1]
            print(f"PAO (kod {r.returncode}): {poslednji[:120]}")
    except subprocess.TimeoutExpired:
        print("ZAGLAVIO SE (preko 5 min)")