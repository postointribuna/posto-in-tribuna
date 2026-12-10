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


def filigrana(sport: str) -> str:
    """Disegno di sfondo dello sport (templates/filigrane/<nome>.svg), vuoto se non c'è."""
    nome = SPORT.get(sport, {}).get("filigrana", "podio")
    file = RADICE / "templates" / "filigrane" / f"{nome}.svg"
    return file.read_text(encoding="utf-8") if file.exists() else ""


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


    def registra(self, modello: str, dati: dict, dimensioni: tuple[int, int], file_mp4: Path,
                 durata_s: float = 7.0) -> Path:
        """Registra la pagina animata e la salva come video MP4 per le storie (H.264, audio muto)."""
        import shutil
        import subprocess
        import tempfile

        larghezza, altezza = dimensioni
        html = AMBIENTE.get_template(modello).render(larghezza=larghezza, altezza=altezza, logo=LOGO, **dati)
        file_mp4.parent.mkdir(parents=True, exist_ok=True)
        file_mp4.with_suffix(".html").write_text(html, encoding="utf-8")
        cartella_tmp = Path(tempfile.mkdtemp())
        contesto = self._browser.new_context(viewport={"width": larghezza, "height": altezza},
                                             record_video_dir=str(cartella_tmp),
                                             record_video_size={"width": larghezza, "height": altezza})
        pagina = contesto.new_page()
        pagina.set_content(html, wait_until="load")
        pagina.wait_for_timeout(int(durata_s * 1000))
        pagina.screenshot(path=str(file_mp4.with_suffix(".png")))  # ultimo fotogramma, di riserva
        video = pagina.video.path()
        contesto.close()
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", "0.4", "-i", str(video),
                        "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo", "-shortest",
                        "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
                        "-r", "30", "-c:a", "aac", "-b:a", "64k", "-movflags", "+faststart", str(file_mp4)],
                       check=True)
        shutil.rmtree(cartella_tmp, ignore_errors=True)
        return file_mp4


def carosello(f: Fotografo, gruppi: list[tuple[str, list[Evento]]], giorno: date, cartella: Path) -> list[Path]:
    testi = date_testo(giorno)
    gruppi = gruppi[:9]  # API di Instagram: massimo 10 immagini per carosello, la prima è la copertina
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
        "filigrana": filigrana(sport),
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
    return f.registra("storia.html", {**date_testo(giorno), "eventi": dati}, STORIA,
                      cartella / "storia_mattino.mp4")


def storia_promo(f: Fotografo, tipo: str, cartella: Path, nome: str) -> Path:
    """Storie animate per far conoscere la pagina (testi in templates/promo.html)."""
    sport = [(s, info) for s, info in SPORT.items() if s not in ("sport_invernali",)]
    icone = []
    for s, info in sport:
        svg = filigrana(s)
        if svg and info.get("filigrana") not in [i["nome"] for i in icone]:
            icone.append({"nome": info.get("filigrana"), "svg": svg, "colore": info["colore"]})
    return f.registra("promo.html", {"tipo": tipo, "icone": icone[:12]}, STORIA, cartella / f"{nome}.mp4")


ETICHETTE_CURIOSITA = {"regola": "Come funziona", "storia": "Leggende", "oggi": "Protagonisti",
                       "record": "Record", "losapevi": "Lo sapevi?"}


def post_curiosita(f: Fotografo, c: dict, cartella: Path) -> Path:
    sport = c["sport"]
    dati = {"colore": colore(sport), "tinta": tinta(colore(sport)), "filigrana": filigrana(sport),
            "nome_sport": nome_sport(sport), "etichetta": ETICHETTE_CURIOSITA.get(c.get("tipo"), "Curiosità"),
            "titolo": c["titolo"], "testo": c["testo"]}
    return f.scatta("curiosita.html", dati, POST, cartella / f"curiosita_{sport}.png")
