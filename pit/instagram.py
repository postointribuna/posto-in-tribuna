"""Pubblicazione su Instagram con la Instagram API con Unified Login (host graph.facebook.com).

Variabili d'ambiente:
  INSTAGRAM_ACCESS_TOKEN  (secret)   token generato nella dashboard Meta (Unified login)
  INSTAGRAM_ACCOUNT_ID    (variable, facoltativa) ID dell'account; se manca lo chiede all'API
  URL_IMMAGINI            indirizzo pubblico della cartella con le immagini JPEG del giorno

Uso:
  python -m pit.instagram verifica
  python -m pit.instagram carosello uscita/2026-12-13
  python -m pit.instagram singolo uscita/2026-12-13 post_sci_alpino.jpg
"""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

import requests

API = "https://graph.facebook.com/v26.0"
LIMITE_DIDASCALIA = 2200


def _token() -> str:
    return os.environ["INSTAGRAM_ACCESS_TOKEN"]


def _get(percorso: str, **params) -> dict:
    r = requests.get(f"{API}/{percorso}", params={**params, "access_token": _token()}, timeout=60)
    dati = r.json()
    if "error" in dati:
        raise RuntimeError(f"Instagram GET {percorso}: {dati['error'].get('message')}")
    return dati


def _post(percorso: str, **params) -> dict:
    r = requests.post(f"{API}/{percorso}", data={**params, "access_token": _token()}, timeout=120)
    dati = r.json()
    if "error" in dati:
        raise RuntimeError(f"Instagram POST {percorso}: {dati['error'].get('message')}")
    return dati


def account_id() -> str:
    if os.environ.get("INSTAGRAM_ACCOUNT_ID"):
        return os.environ["INSTAGRAM_ACCOUNT_ID"]
    account = _get("me/assigned_instagram_accounts").get("data", [])
    if not account:
        raise RuntimeError("Nessun account Instagram condiviso con l'app: controlla la configurazione Unified login")
    return account[0]["id"]


def verifica() -> None:
    """Controlla token, account e limite di pubblicazione senza pubblicare nulla."""
    ig = account_id()
    profilo = _get(ig, fields="username,media_count")
    print(f"Account collegato: @{profilo.get('username')} (ID {ig}), post pubblicati: {profilo.get('media_count')}")
    try:
        limite = _get(f"{ig}/content_publishing_limit", fields="config,quota_usage")
        print("Limite di pubblicazione:", json.dumps(limite.get("data", limite), ensure_ascii=False))
    except RuntimeError as errore:
        print("Limite di pubblicazione non leggibile:", errore)
    print("Verifica completata: il collegamento con Instagram funziona.")


def _attendi(contenitore: str, massimo_s: int = 300) -> None:
    """Aspetta che Instagram abbia scaricato e preparato il contenuto."""
    inizio = time.time()
    while time.time() - inizio < massimo_s:
        stato = _get(contenitore, fields="status_code").get("status_code")
        if stato == "FINISHED":
            return
        if stato in ("ERROR", "EXPIRED"):
            raise RuntimeError(f"Contenitore {contenitore} in stato {stato}")
        time.sleep(5)
    raise RuntimeError(f"Contenitore {contenitore} non pronto dopo {massimo_s} secondi")


def _url(nome: str) -> str:
    return f"{os.environ['URL_IMMAGINI'].rstrip('/')}/{nome}"


def _didascalia(cartella: Path) -> str:
    testo = (cartella / "didascalia.txt").read_text(encoding="utf-8")
    return testo if len(testo) <= LIMITE_DIDASCALIA else testo[: LIMITE_DIDASCALIA - 1] + "…"


def pubblica_carosello(cartella: Path) -> str:
    piano = json.loads((cartella / "piano.json").read_text(encoding="utf-8"))
    ig = account_id()
    nomi = [Path(n).with_suffix(".jpg").name for n in piano["carosello"]][:20]  # massimo 20 per carosello
    figli = []
    for nome in nomi:
        c = _post(f"{ig}/media", image_url=_url(nome), is_carousel_item="true")["id"]
        _attendi(c)
        figli.append(c)
    contenitore = _post(f"{ig}/media", media_type="CAROUSEL", children=",".join(figli),
                        caption=_didascalia(cartella))["id"]
    _attendi(contenitore)
    pubblicato = _post(f"{ig}/media_publish", creation_id=contenitore)["id"]
    print(f"Carosello pubblicato: {pubblicato} ({len(figli)} immagini)")
    return pubblicato


def pubblica_singolo(cartella: Path, nome: str, didascalia: str = "") -> str:
    ig = account_id()
    contenitore = _post(f"{ig}/media", image_url=_url(nome), caption=didascalia)["id"]
    _attendi(contenitore)
    pubblicato = _post(f"{ig}/media_publish", creation_id=contenitore)["id"]
    print(f"Post pubblicato: {pubblicato} ({nome})")
    return pubblicato


def converti_jpeg(cartella: Path) -> list[Path]:
    """Instagram accetta solo JPEG: converte i PNG della cartella."""
    from PIL import Image

    creati = []
    for png in sorted(cartella.glob("*.png")):
        jpg = png.with_suffix(".jpg")
        Image.open(png).convert("RGB").save(jpg, "JPEG", quality=92, optimize=True)
        creati.append(jpg)
    return creati


def main() -> None:
    comando = sys.argv[1]
    if comando == "verifica":
        verifica()
    elif comando == "jpeg":
        for p in converti_jpeg(Path(sys.argv[2])):
            print("JPEG:", p)
    elif comando == "carosello":
        pubblica_carosello(Path(sys.argv[2]))
    elif comando == "singolo":
        pubblica_singolo(Path(sys.argv[2]), sys.argv[3], sys.argv[4] if len(sys.argv) > 4 else "")


if __name__ == "__main__":
    main()
