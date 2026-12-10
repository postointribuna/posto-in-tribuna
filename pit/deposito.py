"""Cartella pubblica delle immagini e dei video (ramo "immagini" del repository).

Instagram scarica foto e video da un indirizzo pubblico: il programma li mette nel ramo "immagini",
servito da GitHub Pages (variabile URL_PUBBLICO) o, in mancanza, da raw.githubusercontent.com.
Nel ramo ci sono anche i file di stato (cosa è già stato pubblicato, cosa è bloccato).
Ogni salvataggio riscrive il ramo da zero tenendo solo gli ultimi giorni: le immagini della settimana
precedente spariscono anche dalla cronologia, così il repository non cresce.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import time
from datetime import date, timedelta
from pathlib import Path

import requests

RAMO = "immagini"


def _git(cartella: Path, *argomenti: str, controlla: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *argomenti], cwd=cartella, check=controlla, capture_output=True, text=True)


class Deposito:
    def __init__(self, cartella: Path = Path("pubblico"), conservazione_giorni: int = 7):
        self.cartella = cartella
        self.conservazione = conservazione_giorni
        self.remoto = bool(os.environ.get("GH_TOKEN") and os.environ.get("GITHUB_REPOSITORY"))

    # --- apertura e salvataggio ---
    def apri(self) -> None:
        self.cartella.mkdir(parents=True, exist_ok=True)
        if not self.remoto:
            return
        repo = os.environ["GITHUB_REPOSITORY"]
        _git(self.cartella, "init", "-q")
        _git(self.cartella, "config", "user.name", "posto-in-tribuna")
        _git(self.cartella, "config", "user.email", "actions@users.noreply.github.com")
        _git(self.cartella, "remote", "add", "origin",
             f"https://x-access-token:{os.environ['GH_TOKEN']}@github.com/{repo}.git", controlla=False)
        if _git(self.cartella, "fetch", "-q", "--depth=1", "origin", RAMO, controlla=False).returncode == 0:
            _git(self.cartella, "checkout", "-q", "-B", RAMO, "FETCH_HEAD")

    def pulisci(self, oggi: date) -> None:
        """Cancella le cartelle dei giorni più vecchi del periodo di conservazione."""
        limite = oggi - timedelta(days=self.conservazione)
        for d in self.cartella.iterdir():
            if d.is_dir() and re.fullmatch(r"\d{4}-\d{2}-\d{2}", d.name) and date.fromisoformat(d.name) < limite:
                shutil.rmtree(d)

    def salva(self, messaggio: str, oggi: date) -> None:
        self.pulisci(oggi)
        (self.cartella / ".nojekyll").touch()  # GitHub Pages: servi i file così come sono
        if not self.remoto:
            return
        _git(self.cartella, "checkout", "-q", "--orphan", "nuovo")
        _git(self.cartella, "add", "-A")
        _git(self.cartella, "commit", "-q", "-m", messaggio, controlla=False)
        _git(self.cartella, "branch", "-D", RAMO, controlla=False)
        _git(self.cartella, "branch", "-m", RAMO)
        for tentativo in range(4):  # la rete o GitHub a volte rifiutano per un attimo: riprova
            esito = _git(self.cartella, "push", "-q", "-f", "origin", RAMO, controlla=False)
            if esito.returncode == 0:
                return
            print(f"Push non riuscito (tentativo {tentativo + 1}): {esito.stderr.strip()[-300:]}")
            time.sleep(10 * (tentativo + 1))
        raise RuntimeError(f"Salvataggio sul ramo {RAMO} non riuscito: {esito.stderr.strip()[-300:]}")

    # --- indirizzi pubblici ---
    def url(self, percorso: str) -> str:
        base = os.environ.get("URL_PUBBLICO") or \
            f"https://raw.githubusercontent.com/{os.environ.get('GITHUB_REPOSITORY', 'postointribuna/posto-in-tribuna')}/{RAMO}"
        return f"{base.rstrip('/')}/{percorso}"

    def aspetta_online(self, percorso: str, massimo_s: int = 240) -> str:
        """Aspetta che il file sia raggiungibile (GitHub Pages impiega un minuto o due) e restituisce l'indirizzo."""
        url = self.url(percorso)
        inizio = time.time()
        while time.time() - inizio < massimo_s:
            try:
                if requests.head(url, timeout=20, allow_redirects=True).status_code == 200:
                    return url
            except requests.RequestException:
                pass
            time.sleep(10)
        print(f"Attenzione: {url} non ancora raggiungibile, provo comunque")
        return url

    # --- stato ---
    def leggi_stato(self, nome: str) -> dict:
        file = self.cartella / nome
        return json.loads(file.read_text(encoding="utf-8")) if file.exists() else {}

    def scrivi_stato(self, nome: str, stato: dict) -> None:
        file = self.cartella / nome
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(json.dumps(stato, ensure_ascii=False, indent=2), encoding="utf-8")
