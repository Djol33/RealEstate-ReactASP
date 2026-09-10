"""
Generise .docx prilog sa izvornim kodom projekta.

Pokretanje:
    python generisi_prilog.py

Zahtevi:
    pip install python-docx
"""

import sys
from pathlib import Path

try:
    from docx import Document
    from docx.enum.style import WD_STYLE_TYPE
    from docx.oxml.ns import qn
    from docx.shared import Pt, RGBColor
except ImportError:
    sys.exit("Nedostaje python-docx. Pokreni:  pip install python-docx")


# ---------------------------------------------------------------------------
# PODESAVANJA
# ---------------------------------------------------------------------------

KOREN = Path(__file__).resolve().parent
IZLAZ = KOREN / "Poglavlje_3_Kodovi.docx"

# Postojeci rad iz kog se preuzimaju stilovi (Title, Heading 2/3/4, margine,
# fontovi). Rad se NE menja - koristi se samo kao sablon. Ako se postavi na
# None, dokument se pravi sa podrazumevanim Word stilovima.
SABLON = KOREN / "front-end" / "nemanja_djokovic_36_22.docx"

NASLOV_POGLAVLJA = "3 Kodovi"

# Struktura poglavlja: (broj, naslov, [putanje]).
#
# Fajlovi se numerisu redom unutar celine (3.1.1, 3.1.2, ...) i kao naslov
# nose svoju putanju od korena projekta.
#
# Putanje su relativne u odnosu na KOREN i obradjuju se navedenim redom, pa
# se ranije uzet fajl ne ponavlja. Zvezdica na kraju ("front-end/*") znaci
# samo fajlove iz tog foldera, bez ulaska u podfoldere - tako ulazne tacke
# dolaze pre ostatka aplikacije.
STRUKTURA = [
    ("3.1", "Front-end", [
        "front-end/*",
        "front-end/src/*",
        "front-end/src/core",
        "front-end/src/shared",
        "front-end/src/features",
        "front-end",
    ]),
    ("3.2", "Backend", [
        "nekretnineapi/DataDomain",
        "nekretnineapi/Application",
        "nekretnineapi/Implementation",
        "nekretnineapi/nekretnineapi",
        "nekretnineapi",
    ]),
]

# Word stilovi iz sablona. Nivo naslova prati broj tacaka u numeraciji.
STIL_POGLAVLJA = "Title"      # 3 Kodovi
STIL_CELINE = "Heading 2"     # 3.1 Front-end
STIL_FAJLA = "Heading 3"      # 3.1.1 front-end/src/main.jsx

# Ekstenzije koje ulaze u dokument.
EKSTENZIJE = {
    ".cs", ".ts", ".tsx", ".js", ".jsx",
    ".scss", ".css", ".html", ".json",
}

# Folderi koji se preskacu u celosti.
PRESKOCI_FOLDERE = {
    "node_modules", "obj", "bin", "dist", "build", ".git", ".vs", ".vscode",
    "uploads", "wwwroot", "Migrations", "Properties", "__pycache__", ".idea",
    ".claude", ".config",
}

# Konkretni fajlovi koji se preskacu.
PRESKOCI_FAJLOVE = {
    "package-lock.json", "yarn.lock", "appsettings.Development.json",
    "launchSettings.json", "vite.config.js.timestamp", "global.json",
}

# Fajlovi veci od ovoga se preskacu (generisani/minifikovani sadrzaj).
MAX_LINIJA = 1500

# Izgled koda - preuzeto iz postojeceg rada (Courier New 12pt).
FONT_KODA = "Courier New"
VELICINA_KODA = Pt(12)

# Stil pod kojim se kod pojavljuje u Word-ovom Styles panelu. Promenom tog
# stila u Word-u menja se izgled svih blokova koda odjednom.
STIL_KODA = "Izvorni kod"

# Prikaz rednih brojeva linija ispred koda.
BROJEVI_LINIJA = False

# Prelom strane posle svakog fajla.
PRELOM_POSLE_FAJLA = True


# ---------------------------------------------------------------------------
# POMOCNE FUNKCIJE
# ---------------------------------------------------------------------------

def uzima_se(putanja: Path) -> bool:
    """Da li fajl ulazi u dokument."""
    return (
        putanja.is_file()
        and putanja.suffix.lower() in EKSTENZIJE
        and putanja.name not in PRESKOCI_FAJLOVE
        and not any(deo in PRESKOCI_FOLDERE for deo in putanja.parts)
    )


def prikupi_fajlove(osnova: Path, samo_nivo: bool = False) -> list[Path]:
    """Vraca fajlove redom kojim se prirodno nailazi na njih.

    Prvo svi fajlovi na tekucem nivou, pa se ulazi u podfoldere - tako
    citalac prvo vidi ulazne tacke (main.jsx, config.ts), a tek onda
    dublje delove aplikacije.

    Uz samo_nivo=True vraca samo fajlove iz zadatog foldera, bez podfoldera.
    """
    if not osnova.exists():
        return []

    redosled: list[Path] = []
    red: list[Path] = [osnova]

    while red:
        folder = red.pop(0)

        try:
            stavke = list(folder.iterdir())
        except OSError:
            continue

        fajlovi = sorted(
            (s for s in stavke if uzima_se(s)),
            key=lambda p: p.name.lower(),
        )
        redosled.extend(fajlovi)

        if samo_nivo:
            break

        podfolderi = sorted(
            (s for s in stavke if s.is_dir() and s.name not in PRESKOCI_FOLDERE),
            key=lambda p: p.name.lower(),
        )
        red.extend(podfolderi)

    return redosled


def fajlovi_za_putanju(zapis: str) -> list[Path]:
    """Razresava zapis putanje iz STRUKTURE u listu fajlova.

    Vise putanja se razdvaja znakom |, a zvezdica na kraju ogranicava
    pretragu na sam folder, bez podfoldera.
    """
    nadjeni: list[Path] = []

    for deo in zapis.split("|"):
        deo = deo.strip()
        if not deo:
            continue

        samo_nivo = deo.endswith("/*")
        if samo_nivo:
            deo = deo[:-2]

        nadjeni.extend(prikupi_fajlove(KOREN / deo, samo_nivo))

    return nadjeni


def ucitaj(putanja: Path) -> list[str] | None:
    """Cita fajl i vraca linije, ili None ako fajl treba preskociti."""
    try:
        tekst = putanja.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        try:
            tekst = putanja.read_text(encoding="utf-8-sig")
        except Exception:
            return None
    except Exception:
        return None

    linije = tekst.replace("\t", "    ").splitlines()

    if not linije or not any(l.strip() for l in linije):
        return None
    if len(linije) > MAX_LINIJA:
        return None
    return linije


def drzi_uz_sledeci(paragraf) -> None:
    """Sprecava da se zaglavlje odvoji od koda na prelomu strane."""
    paragraf.paragraph_format.keep_with_next = True


def napravi_stil_koda(dokument: Document):
    """Registruje stil za blokove koda i vraca ga.

    Definisan je kao pravi Word stil da bi se izgled svih blokova koda mogao
    promeniti na jednom mestu, iz Styles panela.
    """
    stilovi = dokument.styles

    if STIL_KODA in [s.name for s in stilovi]:
        return stilovi[STIL_KODA]

    kod = stilovi.add_style(STIL_KODA, WD_STYLE_TYPE.PARAGRAPH)
    kod.base_style = stilovi["Normal"]
    kod.font.name = FONT_KODA
    kod.font.size = VELICINA_KODA
    kod.quick_style = True

    pf = kod.paragraph_format
    pf.space_before = Pt(0)
    pf.space_after = Pt(0)
    pf.line_spacing = 1.0

    # Font mora i eksplicitno, inace ga Word ume zameniti za neke znakove.
    kod.element.rPr.rFonts.set(qn("w:eastAsia"), FONT_KODA)
    kod.element.rPr.rFonts.set(qn("w:cs"), FONT_KODA)

    return kod


# ---------------------------------------------------------------------------
# GRADNJA DOKUMENTA
# ---------------------------------------------------------------------------

def otvori_sablon() -> Document:
    """Otvara postojeci rad i brise mu sadrzaj, zadrzavajuci stilove.

    Rezultat je prazan dokument koji nasledjuje fontove, margine i izgled
    naslova iz rada, pa se generisano poglavlje uklapa u ostatak teksta.
    """
    if SABLON is None or not SABLON.exists():
        if SABLON is not None:
            print(f"UPOZORENJE: sablon nije nadjen - {SABLON}")
            print("            Koriste se podrazumevani Word stilovi.\n")
        return Document()

    print(f"Sablon: {SABLON.name}")
    dokument = Document(str(SABLON))

    telo = dokument.element.body
    for cvor in list(telo):
        # Poslednji element (w:sectPr) nosi margine i format strane.
        if cvor.tag == qn("w:sectPr"):
            continue
        telo.remove(cvor)

    return dokument


def proveri_stilove(dokument: Document) -> None:
    """Upozorava ako sablon nema neki od ocekivanih stilova."""
    postojeci = {s.name for s in dokument.styles}
    trazeni = [STIL_POGLAVLJA, STIL_CELINE, STIL_FAJLA]

    nedostaju = [s for s in trazeni if s not in postojeci]
    if nedostaju:
        print(f"UPOZORENJE: sablon nema stilove: {', '.join(nedostaju)}")
        print("            Word ce ih napraviti sa podrazumevanim izgledom.\n")


def naslov(dokument: Document, stil: str, tekst: str, drzi: bool = True):
    """Dodaje naslov u zadatom stilu iz sablona."""
    try:
        p = dokument.add_paragraph(tekst, style=stil)
    except KeyError:
        p = dokument.add_paragraph(tekst)
    if drzi:
        drzi_uz_sledeci(p)
    return p


def zaglavlje_fajla(dokument: Document, broj: str, relativna: str) -> None:
    naslov(dokument, STIL_FAJLA, f"{broj} {relativna}")


def blok_koda(dokument: Document, linije: list[str]) -> None:
    sirina_broja = len(str(len(linije)))

    for redni, linija in enumerate(linije, start=1):
        p = dokument.add_paragraph(style=STIL_KODA)

        if BROJEVI_LINIJA:
            r = p.add_run(str(redni).rjust(sirina_broja) + "  ")
            r.font.color.rgb = RGBColor(0x99, 0x99, 0x99)

        p.add_run(linija if linija else " ")


def main() -> None:
    print(f"Koren projekta: {KOREN}\n")

    dokument = otvori_sablon()
    proveri_stilove(dokument)
    napravi_stil_koda(dokument)

    naslov(dokument, STIL_POGLAVLJA, NASLOV_POGLAVLJA)

    ukupno_fajlova = 0
    ukupno_linija = 0

    for broj_celine, naziv_celine, putanje in STRUKTURA:
        naslov(dokument, STIL_CELINE, f"{broj_celine} {naziv_celine}")

        # Putanje se obradjuju navedenim redom, a vec uzet fajl se preskace.
        fajlovi: list[Path] = []
        vec_uzeti: set[Path] = set()

        for putanja_grupe in putanje:
            for fajl in fajlovi_za_putanju(putanja_grupe):
                if fajl not in vec_uzeti:
                    fajlovi.append(fajl)
                    vec_uzeti.add(fajl)

        u_celini = 0
        for putanja in fajlovi:
            linije = ucitaj(putanja)
            if linije is None:
                continue

            u_celini += 1
            relativna = putanja.relative_to(KOREN).as_posix()

            zaglavlje_fajla(dokument, f"{broj_celine}.{u_celini}", relativna)
            blok_koda(dokument, linije)

            if PRELOM_POSLE_FAJLA:
                dokument.add_page_break()

            ukupno_linija += len(linije)

        ukupno_fajlova += u_celini
        print(f"{broj_celine} {naziv_celine}: {u_celini} fajlova")

    dokument.save(IZLAZ)

    print("-" * 50)
    print(f"Fajlova:  {ukupno_fajlova}")
    print(f"Linija:   {ukupno_linija}")
    print(f"Sacuvano: {IZLAZ}")


if __name__ == "__main__":
    main()
