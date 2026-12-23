import json
import math
import os
import time

from pristup_a import PristupA
from pristup_b import PristupB

DUBINA = 20
PRAG_POKLAPANJA = 0.6
LLM_MODEL = "openai/gpt-oss-120b"
REZULTATI_FAJL = "rezultati_evaluacije.json"

PITANJA = [
    {"pitanje": "Koliko je golova Pele postigao tokom cele karijere?",
     "izvor": ["Karijeru je završio sa 1324 postignutim golom u 1413 utakmice",
               "Peleov rekord u postizanju golova često objavljuje FIFA kao 1.281 golova u 1.363 utakmice"],
     "tip": "cinjenica sa brojem", "glavno": True},
    {"pitanje": "Na koja dva osnovna dela se deli igra po pravilima fudbala?",
     "izvor": "Po pravilima postoje dva osnovna dela igre: lopta u igri i lopta van igre",
     "tip": "opisno pitanje", "glavno": True},
    {"pitanje": "Ko je izjednačio za Jugoslaviju protiv Holandije na Svetskom prvenstvu 1998?",
     "izvor": "U 48. minutu Slobodan Komljenović postiže izjednačujući gol za 1:1",
     "tip": "odgovor zakopan u dugom tekstu, trazi kontekst", "glavno": True},

    {"pitanje": "Koji bivši golman Crvene zvezde je trenirao mlađe kategorije Partizana?",
     "izvor": "Bivši golman Crvene zvezde Petar Ćosić je godinama radio kao trener u mlađim kategorijama Partizana"},
    {"pitanje": "U kojoj grupi je Srbija igrala na Mundijalu u Kataru?",
     "izvor": "Srbija je, iz trećeg šešira, smeštena u grupu G"},
    {"pitanje": "Koji igrač je postigao gol na svakoj utakmici Svetskog prvenstva 1970?",
     "izvor": "Žairzinjo je jedini igrač koji je postigao golove na svakoj od utakmica"},
    {"pitanje": "Ko je postao svetski prvak i kao igrač i kao trener?",
     "izvor": "Mario Zagalo je prvi fudbaler koji je osvojio titulu svetskog šampiona kao igrač"},
    {"pitanje": "Zašto je Brazil zauvek zadržao pehar Žil Rime?",
     "izvor": "Sa ovom trećom titulom svetskog šampiona Brazil je dobio u trajno vlasništvo trofej Žila Rimea"},
    {"pitanje": "Kojim rezultatom je Brazil savladao Švedsku u finalu 1958?",
     "izvor": "koja je u finalu pobedila Švedsku sa rezultatom 5:2"},
    {"pitanje": "Protiv koje reprezentacije je Pele odigrao poslednju utakmicu za Brazil?",
     "izvor": "Od reprezentacije Brazila Pele se oprostio 18. jula 1971. godine na prijateljskoj utakmici protiv Jugoslavije"},
    {"pitanje": "Ko je pored Pelea proglašen za najboljeg igrača prošlog veka?",
     "izvor": "Podelio je titulu najboljeg fudbalera 20. veka s argentinskim fudbalerom Dijegom Armandom Maradonom"},
    {"pitanje": "Ko je doveo Holandiju u vođstvo protiv Jugoslavije 1998?",
     "izvor": "svoju inicijativu su krunisali golom u 38. minutu preko Denisa Bergkampa"},
    {"pitanje": "Zašto su Engleska i Sovjetski Savez morali da igraju dodatnu utakmicu 1958?",
     "izvor": "reprezentacija Engleske i reprezentacija SSSR-a morale da igraju plejof utakmicu"},
    {"pitanje": "Po čemu je stil igre na Svetskom prvenstvu 1970. bio drugačiji od prethodnih?",
     "izvor": "ovo prvenstvo je najavilo povratak lepršavog i napadačkog fudbala"},
    {"pitanje": "Kakve rezultate je Srbija imala u pripremama za Mundijal u Kataru?",
     "izvor": "imala je jedan poraz (Danska 3:0) i dve pobede"},
    {"pitanje": "Ko je doneo vođstvo Bolonji protiv Milana dok je Mihajlović bio trener?",
     "izvor": "iako je njegov tim u 9. minutu poveo preko Marka Di Vaja"},
]

def normalizuj(tekst):
    return " ".join(tekst.lower().split())

def sadrzi_izvor(tekst_fragmenta, izvor):
    reci = normalizuj(izvor).split()
    tekst = normalizuj(tekst_fragmenta)
    duzina = max(1, math.ceil(len(reci) * PRAG_POKLAPANJA))
    for pocetak in range(len(reci) - duzina + 1):
        if " ".join(reci[pocetak:pocetak + duzina]) in tekst:
            return True
    return False

def zlatni_ids(fragmenti, izvor):
    izvori = izvor if isinstance(izvor, list) else [izvor]
    return {f["id"] for f in fragmenti if any(sadrzi_izvor(f["tekst"], i) for i in izvori)}

def rang_zlatnog(rezultati, zlatni):
    for r in rezultati:
        if r["id"] in zlatni:
            return r["rang"]
    return None

def metrike(rangovi):
    n = len(rangovi)
    return {
        "Hit@1": sum(1 for r in rangovi if r and r <= 1) / n,
        "Hit@3": sum(1 for r in rangovi if r and r <= 3) / n,
        "Hit@5": sum(1 for r in rangovi if r and r <= 5) / n,
        "MRR": sum(1 / r for r in rangovi if r) / n,
    }

def llm_odgovor(klijent, pitanje, fragmenti):
    kontekst = "\n\n".join(f"[{i}] {f['tekst']}" for i, f in enumerate(fragmenti, start=1))
    poruke = [
        {"role": "system",
         "content": "Ti si asistent koji odgovara na pitanja o fudbalu na srpskom jeziku (latinica). "
                    "Odgovaraj ISKLJUCIVO na osnovu datih fragmenata. Navedi broj fragmenta iz koga je "
                    "odgovor, npr. [2]. Ako odgovor nije u fragmentima, reci da ga nema u kontekstu. "
                    "Odgovor neka bude kratak, 1-3 recenice."},
        {"role": "user", "content": f"Fragmenti:\n{kontekst}\n\nPitanje: {pitanje}"},
    ]
    odgovor = klijent.chat.completions.create(model=LLM_MODEL, messages=poruke,
                                              temperature=0, max_completion_tokens=2048)
    return odgovor.choices[0].message.content.strip()

if __name__ == "__main__":
    with open("fragmenti_a.json", encoding="utf-8") as f:
        fragmenti_a = json.load(f)
    with open("fragmenti_b.json", encoding="utf-8") as f:
        fragmenti_b = json.load(f)

    print("Provera izvornih tekstova:")
    pitanja = []
    for p in PITANJA:
        p["zlatni_a"] = zlatni_ids(fragmenti_a, p["izvor"])
        p["zlatni_b"] = zlatni_ids(fragmenti_b, p["izvor"])
        ok = p["zlatni_a"] and p["zlatni_b"]
        print(f"  {'OK ' if ok else 'NEMA'}  A:{sorted(p['zlatni_a'])}  B:{sorted(p['zlatni_b'])}  {p['pitanje']}")
        if ok:
            pitanja.append(p)
    print(f"Koristimo {len(pitanja)} od {len(PITANJA)} pitanja\n")

    a = PristupA()
    b = PristupB()
    reranker = b.reranker

    def pun_b():
        b.reranker, b.vrsta_indeksa = reranker, "hnsw"

    def b_bez_rerankera():
        b.reranker, b.vrsta_indeksa = None, "hnsw"

    def b_flat_bez_rerankera():
        b.reranker, b.vrsta_indeksa = None, "flat"

    varijante = [
        ("A (prost)", a, None),
        ("B (pun)", b, pun_b),
        ("B bez rerankera", b, b_bez_rerankera),
        ("B bez rerankera, flat", b, b_flat_bez_rerankera),
    ]

    a.pretrazi("zagrevanje", k=DUBINA)
    pun_b()
    b.pretrazi("zagrevanje", k=DUBINA)

    rezultati = {ime: [] for ime, _, _ in varijante}
    for ime, rag, podesi in varijante:
        if podesi:
            podesi()
        print(f"Pretrazujem: {ime} ...", flush=True)
        for p in pitanja:
            nadjeno, vreme = rag.pretrazi(p["pitanje"], k=DUBINA)
            zlatni = p["zlatni_a"] if rag is a else p["zlatni_b"]
            rezultati[ime].append({"pitanje": p["pitanje"], "rang": rang_zlatnog(nadjeno, zlatni),
                                   "vreme": vreme, "top5": nadjeno[:5]})
    pun_b()

    imena = [ime for ime, _, _ in varijante]
    print("\n" + "=" * 100)
    print("RANG ZLATNOG FRAGMENTA (1 = najbolje, - = nije u prvih 20)")
    print("=" * 100)
    print(f"{'Pitanje':60s}" + "".join(f"{ime[:11]:>12s}" for ime in imena))
    for i, p in enumerate(pitanja):
        oznaka = "* " if p.get("glavno") else "  "
        red = "".join(f"{(rezultati[ime][i]['rang'] or '-'):>12}" for ime in imena)
        print(f"{oznaka + p['pitanje'][:58]:60s}{red}")
    print("(* = glavno pitanje)")

    print("\n" + "=" * 100)
    print("ZBIRNO")
    print("=" * 100)
    print(f"{'Varijanta':28s}{'Hit@1':>8s}{'Hit@3':>8s}{'Hit@5':>8s}{'MRR':>8s}{'vreme (ms)':>13s}")
    zbirno = {}
    for ime in imena:
        m = metrike([r["rang"] for r in rezultati[ime]])
        m["vreme_ms"] = 1000 * sum(r["vreme"] for r in rezultati[ime]) / len(rezultati[ime])
        zbirno[ime] = m
        print(f"{ime:28s}{m['Hit@1']:8.2f}{m['Hit@3']:8.2f}{m['Hit@5']:8.2f}{m['MRR']:8.3f}{m['vreme_ms']:13.0f}")

    llm = []
    if os.environ.get("GROQ_API_KEY"):
        from groq import Groq
        klijent = Groq(api_key=os.environ["GROQ_API_KEY"])
        print("\n" + "=" * 100)
        print(f"ODGOVORI LLM-a ({LLM_MODEL}) NA 3 GLAVNA PITANJA")
        print("=" * 100)
        for i, p in enumerate(pitanja):
            if not p.get("glavno"):
                continue
            print(f"\nPITANJE: {p['pitanje']}")
            izvori = p["izvor"] if isinstance(p["izvor"], list) else [p["izvor"]]
            print("IZVOR:   " + "  |  ".join(izvori))
            for ime in ("A (prost)", "B (pun)"):
                r = rezultati[ime][i]
                start = time.perf_counter()
                odgovor = llm_odgovor(klijent, p["pitanje"], r["top5"])
                trajanje = time.perf_counter() - start
                print(f"\n  {ime}: rang zlatnog = {r['rang'] or '-'}, "
                      f"fragmenti: {[f['id'] for f in r['top5']]}, LLM {trajanje:.1f} s")
                print("  ODGOVOR: " + odgovor.replace("\n", "\n           "))
                llm.append({"pitanje": p["pitanje"], "pristup": ime, "odgovor": odgovor,
                            "vreme_llm": trajanje})
    else:
        print("\nGROQ_API_KEY nije podesen, preskacem odgovore LLM-a.")

    for ime in imena:
        for r in rezultati[ime]:
            r["top5"] = [{"rang": f["rang"], "id": f["id"], "tekst": f["tekst"]} for f in r["top5"]]
    with open(REZULTATI_FAJL, "w", encoding="utf-8") as f:
        json.dump({"pitanja": [{k: (sorted(v) if isinstance(v, set) else v) for k, v in p.items()}
                               for p in pitanja],
                   "rezultati": rezultati, "zbirno": zbirno, "llm": llm},
                  f, ensure_ascii=False, indent=2)
    print(f"\nSve sacuvano u {REZULTATI_FAJL}")