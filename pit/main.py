"""Genera i contenuti del giorno: carosello, post singoli, storia del mattino, didascalia e piano orari.

Uso:
  python -m pit.main                      # oggi, dati veri
  python -m pit.main --data 2026-12-13    # un giorno preciso
  python -m pit.main --demo --data 2026-12-13   # solo calendari di esempio, nessuna chiamata esterna

Per ora non pubblica nulla: salva tutto in uscita/<data>/.
"""
from __future__ import annotations

import argparse
import json
from datetime import date, datetime, timedelta
from pathlib import Path

import yaml

from pit import curiosita, diritti, grafica
from pit.riassunto import riassumi
from pit.fonti import calendari_manuali, football_data, openf1
from pit.modelli import FUSO, Evento
from pit.ordinamento import SPORT, chiave_sport, raggruppa

CONF_PUBBLICAZIONE = yaml.safe_load((Path(__file__).resolve().parents[1] / "config" / "pubblicazione.yaml").read_text(encoding="utf-8"))
MAX_POST_SINGOLI = 5
ANTICIPO_POST_SINGOLO = timedelta(minutes=90)
ORA_MINIMA_POST = 8  # nessun post singolo prima delle 8:00


def raccogli(giorno: date, demo: bool) -> list[Evento]:
    eventi = calendari_manuali.eventi_del_giorno(giorno, demo=demo)
    if demo:
        return eventi
    for nome, fonte in [("football-data", football_data), ("OpenF1", openf1)]:
        try:
            eventi += fonte.eventi_del_giorno(giorno)
        except Exception as errore:  # una fonte giù non deve fermare il post del giorno
            print(f"{nome}: errore, fonte saltata ({errore})")
    return eventi


def riga_testo(e: Evento) -> str:
    """Una riga della didascalia; per i tornei aggiunge quante partite ci sono."""
    tv = ", ".join(e.piattaforme) or "piattaforma da verificare"
    extra = f" ({e.dettaglio.split(' · ')[0]})" if e.titolo == e.competizione and e.dettaglio else ""
    return f"{e.ora} {e.titolo}{extra} · {tv}"


def didascalia(gruppi, giorno: date) -> str:
    testi = grafica.date_testo(giorno)
    righe = [f"Lo sport di oggi in TV · {testi['data_breve']}", ""]
    for sport, eventi in gruppi:
        righe.append(grafica.nome_sport(sport).upper())
        for e in eventi:
            righe.append(riga_testo(e))
        righe.append("")
    righe.append("Orari italiani. Ogni mattina il palinsesto dello sport su @postointribuna")
    righe.append(" ".join(hashtag([s for s, _ in gruppi])))
    return "\n".join(righe)


def hashtag(sport: list[str], massimo: int = 5) -> list[str]:
    """Instagram accetta al massimo 5 hashtag per post: quelli della pagina + uno per i primi sport."""
    from pit.ordinamento import CONFIG

    tag = list(CONFIG.get("hashtag_pagina", []))
    for s in sport:
        for t in SPORT.get(s, {}).get("hashtag", [])[:1]:
            if t not in tag and len(tag) < massimo:
                tag.append(t)
    return tag[:massimo]


def scegli_storia(eventi: list[Evento], giorno: date) -> list[Evento]:
    """Tre eventi da non perdere, possibilmente di sport diversi: prima gli sport meno seguiti,
    il calcio solo per ultimo. Esclusi gli eventi della notte, già finiti quando esce la storia."""
    da_ora = datetime(giorno.year, giorno.month, giorno.day, ORA_MINIMA_POST, tzinfo=FUSO)
    futuri = [e for e in eventi if e.inizio >= da_ora and e.piattaforme]
    per_merito = sorted(futuri, key=lambda e: (chiave_sport(e.sport, giorno)[0], -e.importanza, e.inizio))
    scelti, sport_visti = [], set()
    for e in per_merito:  # il migliore di ogni sport
        if e.sport not in sport_visti and len(scelti) < 3:
            scelti.append(e)
            sport_visti.add(e.sport)
    for e in per_merito:  # se gli sport sono meno di tre, completo
        if e not in scelti and len(scelti) < 3:
            scelti.append(e)
    # In ordine di orario, ma il calcio resta comunque in fondo
    return sorted(scelti, key=lambda e: (chiave_sport(e.sport, giorno)[0], e.inizio))


def genera(giorno: date, cartella: Path, demo: bool = False) -> dict | None:
    """Prepara tutti i contenuti del giorno nella cartella e restituisce il piano (None se non ci sono eventi)."""
    tutti = riassumi(diritti.applica(raccogli(giorno, demo), giorno), giorno)
    # Mai "da verificare" sulla pagina: gli eventi senza piattaforma certa restano fuori e finiscono negli avvisi
    eventi = [e for e in tutti if e.piattaforme]
    esclusi = [e for e in tutti if not e.piattaforme]
    if not eventi:
        print(f"Nessun evento per il {giorno}: niente da pubblicare.")
        return None
    gruppi = raggruppa(eventi, giorno)

    piano = {"giorno": giorno.isoformat(), "carosello": [], "post_singoli": [], "storie": [], "avvisi": []}
    with grafica.Fotografo() as f:
        piano["carosello"] = [p.name for p in grafica.carosello(f, gruppi, giorno, cartella)]

        # Post singoli: solo sport con eventi importanti ancora da giocare dopo l'ora minima + anticipo.
        # (Gli eventi della notte, come l'NBA, andranno annunciati la sera prima: da fare in seguito.)
        soglia = datetime(giorno.year, giorno.month, giorno.day, ORA_MINIMA_POST, tzinfo=FUSO) + ANTICIPO_POST_SINGOLO
        importanti = []
        for s, ev in gruppi:
            futuri = [e for e in ev if e.inizio >= soglia]
            if futuri and max(e.importanza for e in futuri) >= 2:
                importanti.append((s, futuri))
        for sport, ev in importanti[:MAX_POST_SINGOLI]:
            orario = max(min(e.inizio for e in ev) - ANTICIPO_POST_SINGOLO,
                         datetime(giorno.year, giorno.month, giorno.day, ORA_MINIMA_POST, tzinfo=FUSO))
            file = grafica.post_singolo(f, sport, ev, giorno, cartella)
            testo = (f"{grafica.nome_sport(sport)} oggi in TV · {grafica.date_testo(giorno)['data_breve']}\n\n"
                     + "\n".join(riga_testo(e) for e in ev)
                     + "\n\nOrari italiani. Il palinsesto completo ogni mattina su @postointribuna\n"
                     + " ".join(hashtag([sport])))
            piano["post_singoli"].append({"file": file.name, "sport": sport, "pubblica_alle": orario.strftime("%H:%M"),
                                          "didascalia": testo})

        c = curiosita.del_giorno(giorno)
        if c and c.get("sport") in SPORT:
            file = grafica.post_curiosita(f, c, cartella)
            testo = (f"{c['titolo']}\n\n{c['testo']}\n\n"
                     "Gli orari di tutti gli sport in TV ogni mattina su @postointribuna\n"
                     + " ".join(hashtag([c["sport"]])))
            piano["post_singoli"].append({"file": file.name, "sport": c["sport"], "tipo": "curiosita",
                                          "pubblica_alle": CONF_PUBBLICAZIONE.get("ora_curiosita", "13:00"),
                                          "didascalia": testo})

        storia = grafica.storia_mattino(f, scegli_storia(eventi, giorno), giorno, cartella)
        piano["storie"].append({"video": storia.name, "immagine": storia.with_suffix(".png").name,
                                "pubblica_alle": CONF_PUBBLICAZIONE.get("ora_storia", "10:00")})

    piano["avvisi"] = [f"{e.ora} {e.titolo} ({e.competizione}): non pubblicato, manca chi lo trasmette"
                       for e in esclusi]
    (cartella / "didascalia.txt").write_text(didascalia(gruppi, giorno), encoding="utf-8")
    (cartella / "piano.json").write_text(json.dumps(piano, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"Fatto: {len(eventi)} eventi, {len(gruppi)} sport. Risultati in {cartella}/")
    for avviso in piano["avvisi"]:
        print("ATTENZIONE:", avviso)

    return piano


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--data", help="giorno nel formato AAAA-MM-GG (predefinito: oggi)")
    parser.add_argument("--demo", action="store_true", help="usa solo i calendari di esempio")
    parser.add_argument("--uscita", default="uscita", help="cartella dei risultati")
    args = parser.parse_args()

    if args.data:
        giorno = date.fromisoformat(args.data)
    elif args.demo:
        giorno = calendari_manuali.data_demo()  # l'esempio ha una data fissa
    else:
        giorno = datetime.now(FUSO).date()
    cartella = Path(args.uscita) / giorno.isoformat()

    genera(giorno, cartella, args.demo)

if __name__ == "__main__":
    main()
