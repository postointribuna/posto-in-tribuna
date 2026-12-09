"""Trasforma gli eventi del giorno in immagini (PNG) partendo dai modelli HTML in templates/."""
from __future__ import annotations

import os
from datetime import date
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape
from playwright.sync_api import sync_playwright

from pit.modelli import Evento
from pit.ordinamento import SPORT

RADICE = Path(__file__).resolve().parents[1]
AMBIENTE = Environment(loader=FileSystemLoader(RADICE / "templates"), autoescape=select_autoescape(["html"]))
LOGO = (RADICE / "templates" / "logo_tv.svgfrag").read_text(encoding="utf-8")

GIORNI = ["Lunedì", "Martedì", "Mercoledì", "Giovedì", "Venerdì", "Sabato", "Domenica"]
MESI = ["gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio",
        "agosto", "settembre", "ottobre", "novembre", "dicembre"]

POST = (1080, 1350)       # formato 4:5 di Instagram
STORIA = (1080, 1920)     # formato 9:16
RIGHE_PER_SLIDE = 5


def colore(sport: str) -> str:
    return SPORT.get(sport, {}).get("colore", "#C9A45C")


def nome_sport(sport: str) -> str:
    return SPORT.get(sport, {}).get("nome", sport.replace("_", " ").capitalize())


def tinta(hex_colore: str, alfa: float = 0.16) -> str:
    n = int(hex_colore[1:], 16)
    return f"rgba({n >> 16},{(n >> 8) & 255},{n & 255},{alfa})"


def date_testo(giorno: date) -> dict:
    return {
        "giorno_settimana": GIORNI[giorno.weekday()],
        "giorno_mese": f"{giorno.day} {MESI[giorno.month - 1]}",
        "data_breve": f"{GIORNI[giorno.weekday()]} {giorno.day} {MESI[giorno.month - 1]}",
    }


def scegli_per_slide(eventi: list[Evento]) -> tuple[list[Evento], int]:
    """Se gli eventi non stanno in una slide restano i più importanti; gli altri vanno in didascalia."""
    if len(eventi) <= RIGHE_PER_SLIDE:
        return eventi, 0
    scelti = sorted(eventi, key=lambda e: (-e.importanza, e.inizio))[:RIGHE_PER_SLIDE]
    return sorted(scelti, key=lambda e: e.inizio), len(eventi) - RIGHE_PER_SLIDE


class Fotografo:
    """Apre un browser senza finestra e fotografa le pagine HTML."""

    def __enter__(self):
        self._pw = sync_playwright().start()
        canale = os.environ.get("PIT_BROWSER_CHANNEL")  # es. "chrome" se Chromium di Playwright non c'è
        self._browser = self._pw.chromium.launch(channel=canale) if canale else self._pw.chromium.launch()
        return self

    def __exit__(self, *_):
        self._browser.close()
        self._pw.stop()

    def scatta(self, modello: str, dati: dict, dimensioni: tuple[int, int], file: Path,
               attesa_ms: int = 300) -> Path:
        larghezza, altezza = dimensioni
        html = AMBIENTE.get_template(modello).render(larghezza=larghezza, altezza=altezza, logo=LOGO, **dati)
        pagina = self._browser.new_page(viewport={"width": larghezza, "height": altezza})
        pagina.set_content(html, wait_until="load")
        pagina.wait_for_timeout(attesa_ms)  # font e animazioni
        file.parent.mkdir(parents=True, exist_ok=True)
        pagina.screenshot(path=str(file))
        file.with_suffix(".html").write_text(html, encoding="utf-8")  # utile per controllare e per i video
        pagina.close()
        return file


def carosello(f: Fotografo, gruppi: list[tuple[str, list[Evento]]], giorno: date, cartella: Path) -> list[Path]:
    testi = date_testo(giorno)
    gruppi = gruppi[:19]  # Instagram: massimo 20 immagini per carosello, la prima è la copertina
    file = [f.scatta("copertina.html", {
        **testi,
        "gruppi": [{"nome": nome_sport(s), "colore": colore(s), "numero": len(ev)} for s, ev in gruppi],
    }, POST, cartella / "carosello_01_copertina.png")]
    pagine = len(gruppi) + 1
    for i, (sport, eventi) in enumerate(gruppi, start=2):
        scelti, altri = scegli_per_slide(eventi)
        file.append(f.scatta("slide.html", dati_slide(sport, scelti, testi) | {
            "altri": altri, "pagina": i, "pagine": pagine, "singolo": False,
        }, POST, cartella / f"carosello_{i:02d}_{sport}.png"))
    return file


def riassunto_competizioni(nomi: list[str]) -> str:
    """Riga sotto il titolo: "Coppa del Mondo · sci di fondo, salto" invece di ripetere il prefisso."""
    prefisso = "Coppa del Mondo "
    if len(nomi) > 1 and all(n.startswith(prefisso) for n in nomi):
        nomi = [n[len(prefisso):] for n in nomi]
        testo = "Coppa del Mondo · " + ", ".join(nomi[:3])
    else:
        testo = ", ".join(nomi[:2])
    altri = len(nomi) - (3 if testo.startswith("Coppa del Mondo · ") else 2)
    return testo + (" e altre" if altri > 0 else "")


def dati_slide(sport: str, eventi: list[Evento], testi: dict) -> dict:
    competizioni = list(dict.fromkeys(e.competizione for e in eventi))
    return {
        **testi,
        "nome": nome_sport(sport),
        "colore": colore(sport),
        "tinta": tinta(colore(sport)),
        "competizioni": riassunto_competizioni(competizioni),
        "eventi": eventi,
    }


def post_singolo(f: Fotografo, sport: str, eventi: list[Evento], giorno: date, cartella: Path) -> Path:
    scelti, _ = scegli_per_slide(eventi)
    return f.scatta("slide.html", dati_slide(sport, scelti, date_testo(giorno)) | {"singolo": True},
                    POST, cartella / f"post_{sport}.png")


def storia_mattino(f: Fotografo, eventi: list[Evento], giorno: date, cartella: Path) -> Path:
    punta = max(eventi, key=lambda e: e.importanza) if eventi else None
    dati = [{"ora": e.ora, "titolo": e.titolo, "dettaglio": e.dettaglio, "competizione": e.competizione,
             "piattaforme": e.piattaforme, "colore": colore(e.sport), "punta": e is punta} for e in eventi]
    return f.scatta("storia.html", {**date_testo(giorno), "eventi": dati}, STORIA,
                    cartella / "storia_mattino.png", attesa_ms=3500)
