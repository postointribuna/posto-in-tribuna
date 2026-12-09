"""Messaggi Telegram: anteprima del mattino e avvisi (nuovo calendario da approvare).

Variabili d'ambiente:
  TELEGRAM_BOT_TOKEN  (secret)   token dato da @BotFather
  TELEGRAM_CHAT_ID    (variable) la chat dove scrivere; se manca, la cerca tra gli ultimi messaggi
                                 ricevuti dal bot (Telegram li conserva solo 24 ore) e la stampa nel registro.

Uso:
  python -m pit.telegram anteprima uscita/2026-12-13
  python -m pit.telegram testo "Messaggio"
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import requests

API = "https://api.telegram.org/bot{token}/{metodo}"


def _chiama(metodo: str, dati: dict | None = None, file: dict | None = None) -> dict:
    token = os.environ["TELEGRAM_BOT_TOKEN"]
    r = requests.post(API.format(token=token, metodo=metodo), data=dati, files=file, timeout=60)
    risposta = r.json()
    if not risposta.get("ok"):
        raise RuntimeError(f"Telegram {metodo}: {risposta.get('description')}")
    return risposta["result"]


def chat_id() -> str | None:
    if os.environ.get("TELEGRAM_CHAT_ID"):
        return os.environ["TELEGRAM_CHAT_ID"]
    for agg in reversed(_chiama("getUpdates")):
        chat = (agg.get("message") or {}).get("chat") or {}
        if chat.get("type") == "private":
            print(f"TELEGRAM_CHAT_ID trovato: {chat['id']} (salvalo come variabile su GitHub)")
            return str(chat["id"])
    print("Nessuna chat trovata: scrivi un messaggio al bot su Telegram e riprova entro 24 ore.")
    return None


def testo(messaggio: str) -> None:
    cid = chat_id()
    if cid:
        _chiama("sendMessage", {"chat_id": cid, "text": messaggio, "disable_web_page_preview": "true"})


def anteprima(cartella: Path) -> None:
    """Manda le immagini del carosello (album) e un riepilogo con orari dei post singoli e avvisi."""
    cid = chat_id()
    if not cid:
        return
    piano = json.loads((cartella / "piano.json").read_text(encoding="utf-8"))
    immagini = [cartella / nome for nome in piano["carosello"]][:10]  # Telegram: massimo 10 per album
    if immagini:
        media = [{"type": "photo", "media": f"attach://foto{i}"} for i in range(len(immagini))]
        media[0]["caption"] = f"Anteprima carosello · {piano['giorno']}"
        file = {f"foto{i}": (p.name, p.read_bytes(), "image/png") for i, p in enumerate(immagini)}
        _chiama("sendMediaGroup", {"chat_id": cid, "media": json.dumps(media)}, file)
    righe = [f"Posto in Tribuna · {piano['giorno']}", ""]
    if piano["post_singoli"]:
        righe.append("Post singoli previsti:")
        from pit.grafica import nome_sport
        for p in sorted(piano["post_singoli"], key=lambda p: p["pubblica_alle"]):
            righe.append(f"• {p['pubblica_alle']} {nome_sport(p['sport'])}")
    if piano["avvisi"]:
        righe += ["", "Da verificare:"] + [f"• {a}" for a in piano["avvisi"]]
    righe += ["", "Per ora è solo un'anteprima: la pubblicazione su Instagram non è ancora attiva."]
    _chiama("sendMessage", {"chat_id": cid, "text": "\n".join(righe)})


def main() -> None:
    if not os.environ.get("TELEGRAM_BOT_TOKEN"):
        print("TELEGRAM_BOT_TOKEN mancante: niente messaggi Telegram.")
        return
    comando, argomento = sys.argv[1], sys.argv[2]
    if comando == "anteprima":
        cartelle = sorted(Path(argomento).glob("*/piano.json")) if not (Path(argomento) / "piano.json").exists() else [Path(argomento) / "piano.json"]
        for p in cartelle:
            anteprima(p.parent)
    elif comando == "testo":
        testo(argomento)


if __name__ == "__main__":
    main()
