import json
import os
import time
import requests

API = "https://sr.wikipedia.org/w/api.php"

HEADERS = {"User-Agent": "NBP-RAG-studentski-projekat/1.0 (python requests)"}

GODINE_SP = [1930, 1934, 1938, 1950, 1954, 1958, 1962, 1966, 1970, 1974, 1978,
             1982, 1986, 1990, 1994, 1998, 2002, 2006, 2010, 2014, 2018, 2022]

CLANCI = [f"Светско првенство у фудбалу {g}." for g in GODINE_SP] + [
    "Светско првенство у фудбалу",
    "Историја Светског првенства у фудбалу",
    "Списак финала Светског првенства у фудбалу",
    "Фудбалска репрезентација Србије",
    "Фудбалска репрезентација Југославије",
    "Фудбалски савез Србије",
    "Суперлига Србије у фудбалу",
    "ФК Црвена звезда",
    "ФК Партизан",
    "Европско првенство у фудбалу",
    "УЕФА Лига шампиона",
    "Фудбал",
    "Вечити дерби",
    "Стадион Рајко Митић",
    "Стадион Партизана",
    "Драган Џајић", "Драган Стојковић", "Дејан Савићевић", "Синиша Михајловић",
    "Дејан Станковић", "Бранислав Ивановић", "Александар Митровић", "Душан Влаховић",
    "Душан Тадић", "Немања Видић", "Предраг Мијатовић", "Рајко Митић",
    "Драгослав Шекуларац", "Милош Милутиновић", "Владимир Петровић Пижон", "Сава Милошевић",
    "Матеја Кежман", "Никола Жигић", "Александар Коларов", "Немања Матић",
    "Сергеј Милинковић-Савић", "Владимир Стојковић", "Миљан Миљанић", "Бора Милутиновић",
    "Пеле", "Дијего Марадона", "Лионел Меси", "Кристијано Роналдо", "Јохан Кројф",
    "Франц Бекенбауер", "Зинедин Зидан", "Роналдо (фудбалер, 1976)", "Килијан Мбапе",
    "ФК Војводина", "ФК Раднички Ниш", "ФК Чукарички", "ОФК Београд",
    "ФК Реал Мадрид", "ФК Барселона", "ФК Манчестер јунајтед", "ФК Ливерпул",
    "ФК Бајерн Минхен", "ФК Јувентус", "ФК Милан", "ФК Интер",
    "Куп Србије у фудбалу", "Прва лига Југославије у фудбалу", "ФИФА", "УЕФА",
    "Златна лопта", "Копа Америка", "Лига нација УЕФА",
    "Европско првенство у фудбалу 1960.", "Европско првенство у фудбалу 1968.",
    "Европско првенство у фудбалу 1976.", "Европско првенство у фудбалу 1984.",
    "Европско првенство у фудбалу 2000.", "Европско првенство у фудбалу 2016.",
    "Европско првенство у фудбалу 2020.", "Европско првенство у фудбалу 2024.",
    "Офсајд", "Пенал (фудбал)", "Правила фудбала",
]


CIR_LAT = {
    "А": "A", "Б": "B", "В": "V", "Г": "G", "Д": "D", "Ђ": "Đ", "Е": "E", "Ж": "Ž",
    "З": "Z", "И": "I", "Ј": "J", "К": "K", "Л": "L", "Љ": "Lj", "М": "M", "Н": "N",
    "Њ": "Nj", "О": "O", "П": "P", "Р": "R", "С": "S", "Т": "T", "Ћ": "Ć", "У": "U",
    "Ф": "F", "Х": "H", "Ц": "C", "Ч": "Č", "Џ": "Dž", "Ш": "Š",
    "а": "a", "б": "b", "в": "v", "г": "g", "д": "d", "ђ": "đ", "е": "e", "ж": "ž",
    "з": "z", "и": "i", "ј": "j", "к": "k", "л": "l", "љ": "lj", "м": "m", "н": "n",
    "њ": "nj", "о": "o", "п": "p", "р": "r", "с": "s", "т": "t", "ћ": "ć", "у": "u",
    "ф": "f", "х": "h", "ц": "c", "ч": "č", "џ": "dž", "ш": "š",
}


def u_latinicu(tekst):
    return "".join(CIR_LAT.get(slovo, slovo) for slovo in tekst)


def preuzmi_clanak(naslov):
    params = {
        "action": "query",
        "prop": "extracts",   
        "explaintext": 1,   
        "redirects": 1,    
        "titles": naslov,
        "format": "json",
        "formatversion": 2,
    }

    for pokusaj in range(1, 6):
        odgovor = requests.get(API, params=params, headers=HEADERS, timeout=30)

        if odgovor.status_code == 429:
            cekaj = int(odgovor.headers.get("Retry-After", 10 * pokusaj))
            print(f"   Previse zahteva, cekam {cekaj} s (pokusaj {pokusaj}/5)...")
            time.sleep(cekaj)
            continue

        odgovor.raise_for_status()
        strana = odgovor.json()["query"]["pages"][0]

        if strana.get("missing") or not strana.get("extract"):
            return None
        return {"izvorni_naslov": naslov,
                "naslov": u_latinicu(strana["title"]),
                "tekst": u_latinicu(strana["extract"])}

    print(f"   Odustajem od clanka posle 5 pokusaja: {naslov}")
    return None


FAJL = "fudbal_wiki.json"


def sacuvaj(clanci):
    with open(FAJL, "w", encoding="utf-8") as f:
        json.dump(clanci, f, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    if os.path.exists(FAJL):
        with open(FAJL, encoding="utf-8") as f:
            clanci = json.load(f)
    else:
        clanci = []
    vec_preuzeti = {c.get("izvorni_naslov") for c in clanci}

    for naslov in CLANCI:
        if naslov in vec_preuzeti:
            print(f"VEC IMAM     {u_latinicu(naslov)}")
            continue

        clanak = preuzmi_clanak(naslov)
        if clanak is None:
            print(f"NEMA CLANKA:  {naslov}")
        else:
            clanci.append(clanak)
            sacuvaj(clanci)
            print(f"OK  {len(clanak['tekst']):>7} karaktera   {clanak['naslov']}")
        time.sleep(2)

    ukupno = sum(len(c["tekst"]) for c in clanci)
    pasusa = sum(len([p for p in c["tekst"].split("\n") if len(p.strip()) > 40]) for c in clanci)
    print(f"\nSacuvano {len(clanci)} clanaka, ukupno {ukupno} karaktera, oko {pasusa} pasusa")
    print(f"Fajl: {FAJL}")