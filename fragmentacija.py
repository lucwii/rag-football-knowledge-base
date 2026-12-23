import json
import random
import re

ULAZ = "fudbal_wiki.json"

NEBITNE_SEKCIJE = {"reference", "literatura", "spoljašnje veze", "spoljne veze", "vidi još",
                   "vidi takođe", "napomene", "izvori", "bibliografija", "galerija"}

SKRACENICE = {"npr", "tzv", "tj", "dr", "g", "god", "br", "st", "sv", "itd", "sl", "min", "mr", "prof"}


def ocisti(red):
    red = re.sub(r"\(\s*[,;:]?\s*\)", "", red)
    red = re.sub(r"\(\s*[,;:]\s*", "(", red)
    red = re.sub(r"\s+", " ", red)
    return red.strip()


def podeli_na_sekcije(tekst):
    """
    Wikipedija oznacava naslove ovako:  == Sekcija ==   === Podsekcija ===   ==== ... ====
    Vraca listu (putanja, [pasusi]), npr. ("Finalni turnir › Finale", [...]).
    Tekst pre prvog naslova dobija putanju "Uvod".
    """
    sekcije = []
    putanja = [] 
    pasusi = []

    def zavrsi_sekciju():
        if pasusi:
            sekcije.append((" › ".join(putanja) if putanja else "Uvod", list(pasusi)))

    for red in tekst.split("\n"):
        red = red.strip()
        naslov = re.fullmatch(r"(=+)\s*(.*?)\s*\1", red) 
        if naslov:
            zavrsi_sekciju()
            pasusi = []
            nivo = len(naslov.group(1)) - 2  
            putanja = putanja[:nivo] + [naslov.group(2)]
        elif red:
            red = ocisti(red)
            if red:
                pasusi.append(red)
    zavrsi_sekciju()

    return [(p, ps) for p, ps in sekcije
            if p.split(" › ")[0].lower() not in NEBITNE_SEKCIJE]


# Pristup A: fiksna duzina sa preklapanjem
def fragmenti_fiksni(clanci, velicina=500, preklapanje=100):
    fragmenti = []
    for clanak in clanci:
        tekst = " ".join(p for _, pasusi in podeli_na_sekcije(clanak["tekst"]) for p in pasusi)

        pocetak = 0
        while pocetak < len(tekst):
            kraj = min(pocetak + velicina, len(tekst))
            if kraj < len(tekst):
                razmak = tekst.rfind(" ", pocetak, kraj)
                if razmak > pocetak:
                    kraj = razmak

            deo = tekst[pocetak:kraj].strip()
            if len(deo) > 50:
                fragmenti.append({"id": f"A_{len(fragmenti)}",
                                  "tekst": deo,
                                  "naslov": clanak["naslov"]})
            if kraj >= len(tekst):
                break
    
            novi = kraj - preklapanje
            razmak = tekst.find(" ", novi, kraj)
            pocetak = razmak + 1 if razmak != -1 else kraj
    return fragmenti


# Pristup B: po sekcijama i pasusima, sa kontekstom
def podeli_na_recenice(tekst):
    delovi = re.split(r"(?<=[.!?])\s+(?=[A-ZČĆŽŠĐ0-9„\"])", tekst)
    recenice = []
    for deo in delovi:
        poslednja_rec = recenice[-1].split()[-1].rstrip(".").lower() if recenice else ""
        if recenice and (poslednja_rec in SKRACENICE or len(poslednja_rec) == 1):
            recenice[-1] += " " + deo
        else:
            recenice.append(deo)
    return recenice


def fragmenti_po_sekcijama(clanci, max_duzina=800, min_duzina=150):
    fragmenti = []
    for clanak in clanci:
        for putanja, pasusi in podeli_na_sekcije(clanak["tekst"]):
            kontekst = f"{clanak['naslov']} › {putanja}: "

            delovi = []
            for pasus in pasusi:
                if len(pasus) <= max_duzina:
                    delovi.append(pasus)
                    continue
                trenutni = ""
                for recenica in podeli_na_recenice(pasus):
                    if trenutni and len(trenutni) + len(recenica) > max_duzina:
                        delovi.append(trenutni.strip())
                        trenutni = ""
                    trenutni += recenica + " "
                if trenutni.strip():
                    delovi.append(trenutni.strip())

            spojeni = []
            u_spisku = False
            for deo in delovi:
                stane = spojeni and len(spojeni[-1]) + len(deo) <= max_duzina
                if stane and (len(spojeni[-1]) < min_duzina or (u_spisku and len(deo) < min_duzina)):
                    spojeni[-1] += " " + deo
                else:
                    spojeni.append(deo)
                    u_spisku = False
                if deo.endswith(":"):
                    u_spisku = True

            for deo in spojeni:
                if len(deo) > 50:
                    fragmenti.append({"id": f"B_{len(fragmenti)}",
                                      "tekst": kontekst + deo,
                                      "naslov": clanak["naslov"],
                                      "sekcija": putanja})
    return fragmenti



def statistika(ime, fragmenti):
    duzine = [len(f["tekst"]) for f in fragmenti]
    kratki = sum(1 for d in duzine if d < 150)
    print(f"{ime}: {len(fragmenti)} fragmenata, prosecno {sum(duzine) // len(duzine)} karaktera "
          f"(najkraci {min(duzine)}, najduzi {max(duzine)}, kracih od 150: {kratki})")


if __name__ == "__main__":
    with open(ULAZ, encoding="utf-8") as f:
        clanci = json.load(f)
    print(f"Ucitano {len(clanci)} clanaka\n")

    frag_a = fragmenti_fiksni(clanci)
    frag_b = fragmenti_po_sekcijama(clanci)

    statistika("Pristup A (fiksna duzina)", frag_a)
    statistika("Pristup B (po sekcijama) ", frag_b)

    for ime, frag in (("fragmenti_a.json", frag_a), ("fragmenti_b.json", frag_b)):
        with open(ime, "w", encoding="utf-8") as f:
            json.dump(frag, f, ensure_ascii=False, indent=2)
    print("\nSacuvano u fragmenti_a.json i fragmenti_b.json")

    random.seed(42)
    for ime, frag in (("A", frag_a), ("B", frag_b)):
        print(f"\n===== Primeri fragmenata {ime} =====")
        for f in random.sample(frag, min(3, len(frag))):
            print(f"\n[{f['id']}] {f['tekst']}")