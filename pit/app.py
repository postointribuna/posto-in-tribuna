"""Web app "Posto in Tribuna": file statici in web/app/ più i dati dei prossimi 7 giorni (app/dati.json).

Viene pubblicata con GitHub Pages insieme alle immagini: https://postointribuna.github.io/posto-in-tribuna/app/
I dati si rigenerano una volta al giorno (al primo giro dell'orologio dopo le 6) e i file statici a ogni salvataggio.
"""
from __future__ import annotations

import json
import shutil
from datetime import date, datetime, timedelta
from pathlib import Path

from pit import diritti
from pit.modelli import FUSO
from pit.ordinamento import SPORT
from pit.riassunto import riassumi

RADICE = Path(__file__).resolve().parents[1]
STATICI = RADICE / "web" / "app"


def copia_statici(cartella_app: Path) -> None:
    cartella_app.mkdir(parents=True, exist_ok=True)
    for f in STATICI.iterdir():
        if f.is_file():
            shutil.copy2(f, cartella_app / f.name)


def da_aggiornare(cartella_app: Path, oggi: date) -> bool:
    try:
        return json.loads((cartella_app / "dati.json").read_text(encoding="utf-8")).get("oggi") != oggi.isoformat()
    except (OSError, ValueError):
        return True


def scrivi_dati(cartella_app: Path, oggi: date, giorni: int = 7) -> int:
    from pit.main import raccogli
    uscita = {"oggi": oggi.isoformat(), "aggiornato": datetime.now(FUSO).isoformat(timespec="minutes"),
              "sport": {k: {"nome": v["nome"], "colore": v["colore"]} for k, v in SPORT.items()},
              "giorni": []}
    totale = 0
    for n in range(giorni):
        g = oggi + timedelta(days=n)
        eventi = [e for e in riassumi(diritti.applica(raccogli(g, demo=False), g), g) if e.piattaforme]
        eventi.sort(key=lambda e: (e.inizio, SPORT.get(e.sport, {}).get("priorita", 500)))
        uscita["giorni"].append({"data": g.isoformat(), "eventi": [
            {"ora": e.ora, "inizio": e.inizio.isoformat(), "sport": e.sport, "competizione": e.competizione,
             "titolo": e.titolo, "dettaglio": e.dettaglio, "piattaforme": e.piattaforme,
             "importanza": e.importanza} for e in eventi]})
        totale += len(eventi)
    cartella_app.mkdir(parents=True, exist_ok=True)
    (cartella_app / "dati.json").write_text(json.dumps(uscita, ensure_ascii=False), encoding="utf-8")
    return totale


if __name__ == "__main__":  # prova locale: python -m pit.app uscita/app
    import sys
    destinazione = Path(sys.argv[1] if len(sys.argv) > 1 else "uscita/app")
    copia_statici(destinazione)
    print(scrivi_dati(destinazione, date.fromisoformat(sys.argv[2]) if len(sys.argv) > 2 else datetime.now(FUSO).date()),
          "eventi")
