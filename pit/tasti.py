"""Risposta rapida ai tasti di Telegram (gira ogni 2 minuti, avviato da cron-job.org).

Per ogni tasto premuto da quando ha controllato l'ultima volta:
  1. scrive la conferma direttamente nel messaggio su Telegram ("✅ 07:12 ricevuto «Blocca tutto oggi»: ...");
  2. avvia subito l'orologio, che applica la scelta (blocca, annulla blocco).
Inoltre avvia l'orologio ogni 15 minuti, così basta un solo timer su cron-job.org.

Ricorda l'ultimo tasto letto nel file .tasti/stato.json (conservato tra un giro e l'altro dalla cache di GitHub).
"""
from __future__ import annotations

import json
import os
from datetime import datetime, timedelta
from pathlib import Path

import requests

from pit.modelli import FUSO
from pit.telegram import _chiama

STATO = Path(".tasti/stato.json")
OGNI = timedelta(minutes=14)  # l'orologio "normale" ogni 15 minuti circa

ETICHETTE = {
    "blocca_tutto": ("Blocca tutto oggi", "oggi non esce più niente"),
    "sblocca": ("Annulla blocco", "la pubblicazione riprende normalmente"),
    # tasti dei messaggi vecchi, ancora validi
    "pubblica": ("Pubblica ora", "il carosello esce entro pochi minuti"),
    "blocca": ("Blocca carosello", "il carosello di oggi non esce"),
    "approva": ("Approva e pubblica", "la storia esce all'orario previsto"),
    "scarta": ("Scarta", "la storia non esce"),
}
ETICHETTE_PROMO = {
    "blocca": ("Blocca questa storia", "la storia non esce"),
    "sblocca": ("Annulla blocco", "la storia esce all'orario previsto (subito, se è già passato)"),
}


def _leggi() -> dict:
    try:
        return json.loads(STATO.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _conferma(cb: dict, azione: str, adesso: datetime, promo: bool = False) -> None:
    """Aggiunge una riga di conferma al messaggio dove è stato premuto il tasto, lasciando i tasti."""
    try:  # la notifica a comparsa funziona solo se la risposta arriva in fretta: tentativo
        _chiama("answerCallbackQuery", {"callback_query_id": cb["id"], "text": "✅ Ricevuto"})
    except RuntimeError:
        pass
    msg = cb.get("message") or {}
    if not msg:
        return
    nome, effetto = (ETICHETTE_PROMO if promo and azione in ETICHETTE_PROMO else ETICHETTE).get(azione, (azione, ""))
    riga = f"✅ {adesso:%H:%M} ricevuto «{nome}»: {effetto}."
    dati = {"chat_id": msg["chat"]["id"], "message_id": msg["message_id"]}
    if msg.get("reply_markup"):
        dati["reply_markup"] = json.dumps(msg["reply_markup"])
    try:
        if "caption" in msg or msg.get("video") or msg.get("photo"):
            _chiama("editMessageCaption", {**dati, "caption": (msg.get("caption", "") + "\n\n" + riga)[-1024:]})
        else:
            _chiama("editMessageText", {**dati, "text": (msg.get("text", "") + "\n\n" + riga)[-4096:]})
    except RuntimeError as errore:
        print(f"Conferma non scritta nel messaggio: {errore}")
        _chiama("sendMessage", {"chat_id": msg["chat"]["id"], "text": riga,
                                "reply_to_message_id": msg["message_id"]})


def _avvia_orologio() -> None:
    repo = os.environ["GITHUB_REPOSITORY"]
    r = requests.post(f"https://api.github.com/repos/{repo}/actions/workflows/orologio.yml/dispatches",
                      headers={"Authorization": f"Bearer {os.environ['GH_TOKEN']}",
                               "Accept": "application/vnd.github+json"},
                      json={"ref": "main"}, timeout=30)
    print(f"Avvio orologio: HTTP {r.status_code}")
    r.raise_for_status()


def main(adesso: datetime | None = None) -> None:
    adesso = adesso or datetime.now(FUSO)
    stato = _leggi()
    ultimo = int(stato.get("ultimo_update", 0))
    nuovi = []
    for agg in _chiama("getUpdates", {"allowed_updates": json.dumps(["message", "callback_query"])}):
        cb = agg.get("callback_query")
        if agg["update_id"] <= ultimo or not cb:
            continue
        parti = (cb.get("data") or "").split("|")
        if len(parti) == 3 and parti[0] == "pit":
            nuovi.append((agg["update_id"], cb, parti[2], parti[1].startswith("promo")))
    for _, cb, azione, promo in nuovi:
        _conferma(cb, azione, adesso, promo)
    stato["ultimo_update"] = max([ultimo] + [n[0] for n in nuovi])

    precedente = stato.get("ultimo_avvio")
    scaduto = not precedente or adesso - datetime.fromisoformat(precedente) >= OGNI
    if nuovi or (scaduto and 6 <= adesso.hour <= 23):
        _avvia_orologio()
        stato["ultimo_avvio"] = adesso.isoformat()
    STATO.parent.mkdir(exist_ok=True)
    STATO.write_text(json.dumps(stato), encoding="utf-8")
    print(f"Tasti nuovi: {len(nuovi)}")


if __name__ == "__main__":
    main()
