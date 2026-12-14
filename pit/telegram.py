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
import time
from pathlib import Path

import requests

API = "https://api.telegram.org/bot{token}/{metodo}"


def _chiama(metodo: str, dati: dict | None = None, file: dict | None = None) -> dict:
    token = os.environ["TELEGRAM_BOT_TOKEN"]
    for tentativo in range(4):  # la rete a volte cade per un attimo: riprova prima di arrendersi
        try:
            r = requests.post(API.format(token=token, metodo=metodo), data=dati, files=file, timeout=60)
            break
        except requests.RequestException:
            if tentativo == 3:
                raise
            time.sleep(5 * (tentativo + 1))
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


TASTI = [[("Blocca tutto oggi", "blocca_tutto"), ("Annulla blocco", "sblocca")]]


def tastiera(giorno: str) -> str:
    return json.dumps({"inline_keyboard": [[{"text": t, "callback_data": f"pit|{giorno}|{a}"} for t, a in riga]
                                           for riga in TASTI]})


TASTI_PROMO = [[("Blocca questa storia", "blocca"), ("Annulla blocco", "sblocca")]]


def anteprima_promo(video: Path, id_promo: str, quando: str) -> None:
    """Manda il video della storia promozionale con il tasto per bloccarla."""
    cid = chat_id()
    if not cid:
        return
    tasti = json.dumps({"inline_keyboard": [[{"text": t, "callback_data": f"pit|{id_promo}|{a}"} for t, a in riga]
                                            for riga in TASTI_PROMO]})
    didascalia = (f"Storia promozionale ({id_promo}), prevista alle {quando}.\n"
                  "Esce da sola all'orario previsto. Se non vuoi che esca, premi «Blocca questa storia».\n"
                  "Dopo il tocco, entro 2-3 minuti la conferma compare qui sotto.")
    _chiama("sendVideo", {"chat_id": cid, "caption": didascalia, "reply_markup": tasti, "supports_streaming": "true"},
            {"video": (video.name, video.read_bytes(), "video/mp4")})


def leggi_tasti(giorno: str) -> list[tuple[str, str]]:
    """Tasti premuti per quel giorno: [(id, azione)] in ordine. Telegram li conserva 24 ore."""
    premuti = []
    for agg in _chiama("getUpdates", {"allowed_updates": json.dumps(["message", "callback_query"])}):
        cb = agg.get("callback_query")
        if not cb:
            continue
        parti = (cb.get("data") or "").split("|")
        if len(parti) == 3 and parti[0] == "pit" and parti[1] == giorno:
            premuti.append((cb["id"], parti[2]))
            try:
                _chiama("answerCallbackQuery", {"callback_query_id": cb["id"], "text": "Ricevuto"})
            except RuntimeError:
                pass  # troppo tardi per rispondere: non importa
    return premuti


def anteprima(cartella: Path, con_tasti: bool = False) -> None:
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
    for p in piano["post_singoli"]:
        immagine = cartella / p["file"]
        if p.get("tipo") == "curiosita" and immagine.exists():
            didascalia = f"Anteprima curiosità · esce alle {p['pubblica_alle']}\n\n{p.get('didascalia', '')}"
            _chiama("sendPhoto", {"chat_id": cid, "caption": didascalia[:1024]},  # Telegram: massimo 1024 caratteri
                    {"photo": (immagine.name, immagine.read_bytes(), "image/png")})
    righe =[f"Posto in Tribuna · {piano['giorno']}", ""]
    if piano["post_singoli"]:
        righe.append("Post singoli previsti:")
        from pit.grafica import nome_sport
        for p in sorted(piano["post_singoli"], key=lambda p: p["pubblica_alle"]):
            tipo = "curiosità " if p.get("tipo") == "curiosita" else ""
            righe.append(f"• {p['pubblica_alle']} {tipo}{nome_sport(p['sport'])}")
    if piano["avvisi"]:
        righe += ["", "Esclusi perché manca chi li trasmette (aggiungili alla tabella diritti):"] + [f"• {a}" for a in piano["avvisi"]]
    dati = {"chat_id": cid}
    if con_tasti:
        righe += ["", "Tutto esce da solo agli orari previsti. Se qualcosa non va, premi «Blocca tutto oggi»: oggi non esce più niente finché non premi «Annulla blocco».",
                  "Dopo il tocco, entro 2-3 minuti la conferma compare in fondo a questo messaggio."]
        dati["reply_markup"] = tastiera(piano["giorno"])
    else:
        righe += ["", "Anteprima di prova: niente viene pubblicato."]
    dati["text"] = "\n".join(righe)
    _chiama("sendMessage", dati)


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
