"""Post del lunedì "La settimana in TV": copertina + una slide per ogni giorno con gli eventi da non perdere."""
from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path

from pit import diritti, grafica
from pit.main import hashtag, raccogli
from pit.riassunto import riassumi
from pit.ordinamento import chiave_sport

GIORNI = ["Lunedì", "Martedì", "Mercoledì", "Giovedì", "Venerdì", "Sabato", "Domenica"]
PER_GIORNO = 5


def scegli(eventi, giorno: date):
    """I migliori del giorno: sport meno seguiti prima, calcio solo se resta posto, poi in ordine di orario."""
    per_merito = sorted(eventi, key=lambda e: (chiave_sport(e.sport, giorno)[0], -e.importanza, e.inizio))
    scelti, visti = [], set()
    for e in per_merito:  # prima il migliore di ogni sport, per avere varietà
        if e.sport not in visti and len(scelti) < PER_GIORNO:
            scelti.append(e)
            visti.add(e.sport)
    for e in per_merito:
        if e not in scelti and len(scelti) < PER_GIORNO:
            scelti.append(e)
    return sorted(scelti, key=lambda e: (chiave_sport(e.sport, giorno)[0], e.inizio))


def genera_settimana(lunedi: date, cartella: Path) -> dict | None:
    giorni = []
    tutti = []
    for i in range(7):
        g = lunedi + timedelta(days=i)
        eventi = [e for e in riassumi(diritti.applica(raccogli(g, demo=False), g), g) if e.piattaforme]
        if eventi:
            giorni.append((g, scegli(eventi, g)))
            tutti += eventi
    if not giorni:
        return None
    domenica = lunedi + timedelta(days=6)
    mesi = grafica.MESI
    periodo = (f"{lunedi.day}–{domenica.day} {mesi[domenica.month - 1]}" if lunedi.month == domenica.month
               else f"{lunedi.day} {mesi[lunedi.month - 1]} – {domenica.day} {mesi[domenica.month - 1]}")
    conteggio: dict[str, int] = {}
    for e in tutti:
        conteggio[e.sport] = conteggio.get(e.sport, 0) + 1
    ordine = sorted(conteggio, key=lambda s: chiave_sport(s, lunedi))
    file = []
    with grafica.Fotografo() as f:
        file.append(f.scatta("copertina.html", {
            "giorno_settimana": "La settimana in TV", "giorno_mese": periodo,
            "sottotitolo": "Gli eventi da non perdere, giorno per giorno",
            "gruppi": [{"nome": grafica.nome_sport(s), "colore": grafica.colore(s), "numero": conteggio[s]} for s in ordine],
        }, grafica.POST, cartella / "settimana_01_copertina.png"))
        for n, (g, eventi) in enumerate(giorni, start=2):
            righe = [{"ora": e.ora, "titolo": e.titolo, "dettaglio": e.dettaglio, "competizione": e.competizione,
                      "piattaforme": e.piattaforme, "importanza": 1, "colore": grafica.colore(e.sport),
                      "sport_nome": grafica.nome_sport(e.sport)} for e in eventi]
            file.append(f.scatta("slide.html", {
                "data_breve": f"La settimana in TV · {periodo}", "nome": f"{GIORNI[g.weekday()]} {g.day}",
                "colore": "#C9A45C", "tinta": grafica.tinta("#C9A45C", 0.10), "competizioni": "Da non perdere",
                "eventi": righe, "filigrana": grafica.filigrana("podio"), "singolo": False, "altri": 0,
                "pagina": n, "pagine": len(giorni) + 1,
            }, grafica.POST, cartella / f"settimana_{n:02d}_{g.isoformat()}.png"))
    testo = [f"La settimana in TV · {periodo}", ""]
    for g, eventi in giorni:
        testo.append(f"{GIORNI[g.weekday()].upper()} {g.day}")
        testo += [f"{e.ora} {e.titolo} · {', '.join(e.piattaforme) or 'da verificare'}" for e in eventi]
        testo.append("")
    testo.append("Orari italiani. Ogni mattina alle 9:15 il palinsesto del giorno su @postointribuna")
    testo.append(" ".join(hashtag(ordine)))
    didascalia = "\n".join(testo)
    (cartella / "settimana_didascalia.txt").write_text(didascalia, encoding="utf-8")
    return {"file": [p.name for p in file], "didascalia": didascalia}
