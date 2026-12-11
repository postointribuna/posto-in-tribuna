"""Pagina "Palinsesto": cosa è uscito e cosa uscirà, con le anteprime.

Viene rigenerata a ogni salvataggio dell'orologio e pubblicata con GitHub Pages insieme alle immagini
(ramo "immagini"): https://postointribuna.github.io/posto-in-tribuna/
"""
from __future__ import annotations

import html
import json
from datetime import date, datetime, timedelta
from pathlib import Path

import yaml

from pit.modelli import FUSO

RADICE = Path(__file__).resolve().parents[1]
GIORNI = ["lunedì", "martedì", "mercoledì", "giovedì", "venerdì", "sabato", "domenica"]
MESI = ["gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio", "agosto",
        "settembre", "ottobre", "novembre", "dicembre"]
TIPI_PROMO = {"lancio": "Lancio della pagina", "orario": "Ogni mattina alle 9:15",
              "venerdi": "Da venerdì si parte", "calcio": "E il calcio?"}


def _conf(nome: str) -> dict:
    return yaml.safe_load((RADICE / "config" / nome).read_text(encoding="utf-8")) or {}


def _leggi(percorso: Path) -> dict:
    try:
        return json.loads(percorso.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _data(g: date) -> str:
    return f"{GIORNI[g.weekday()].capitalize()} {g.day} {MESI[g.month - 1]}"


def _stato(valore) -> tuple[str, str]:
    """(testo, classe colore) per uno stato salvato dall'orologio."""
    v = str(valore or "")
    if v.startswith("pubblicat"):
        return "Pubblicato", "ok"
    if v.startswith("errore"):
        return "Errore", "ko"
    if v.startswith("saltato"):
        return "Saltato", "ko"
    return {
        "pronta": ("In programma", "prog"),
        "bloccata": ("Bloccata", "spento"),
        "in_attesa": ("In programma", "prog"),
        "approvata": ("In programma", "prog"),
        "in_corso": ("In pubblicazione", "attesa"),
        "scartata": ("Scartata", "spento"),
        "scaduta": ("Non uscita", "spento"),
    }.get(v, ("In programma", "prog"))


def _badge(valore, testo_fisso: str | None = None) -> str:
    testo, classe = _stato(valore)
    return f'<span class="badge {classe}">{html.escape(testo_fisso or testo)}</span>'


def _riga(ora: str, cosa: str, badge: str) -> str:
    return f'<li><span class="ora">{ora}</span><span class="cosa">{html.escape(cosa)}</span>{badge}</li>'


def scrivi(cartella: Path, adesso: datetime) -> None:
    conf, promo = _conf("pubblicazione.yaml"), _conf("promo.yaml").get("storie", [])
    oggi = adesso.date()
    inizio = date.fromisoformat(str(conf["inizio"]))
    stato_promo = _leggi(cartella / "promo" / "stato.json")

    # ---------------------------------------------------------------- prossime uscite
    uscite: list[tuple[datetime, str]] = []
    for p in promo:
        quando = datetime.strptime(p["quando"], "%Y-%m-%d %H:%M").replace(tzinfo=FUSO)
        st = stato_promo.get(p["id"])
        if quando.date() >= oggi and not str(st or "").startswith(("pubblicat", "scartat", "scadut")):
            uscite.append((quando, _riga(f"{quando:%H:%M}", f"Storia promo · {TIPI_PROMO.get(p['tipo'], p['tipo'])}",
                                         _badge(st))))
    for n in range(4):  # oggi e i prossimi 3 giorni
        g = oggi + timedelta(days=n)
        if g < inizio:
            continue
        stato = _leggi(cartella / g.isoformat() / "stato.json")
        piano = _leggi(cartella / g.isoformat() / "piano.json")
        bloccato = stato.get("blocca_tutto")

        def aggiungi(ora: str, cosa: str, valore, chiave_blocco=None):
            h, m = map(int, ora.split(":"))
            quando = datetime(g.year, g.month, g.day, h, m, tzinfo=FUSO)
            if str(valore or "").startswith("pubblicat"):
                return
            if bloccato or (chiave_blocco and stato.get(chiave_blocco)):
                uscite.append((quando, _riga(ora, cosa, '<span class="badge spento">Bloccato</span>')))
            else:
                uscite.append((quando, _riga(ora, cosa, _badge(valore))))

        if g.weekday() == 0:
            aggiungi(conf["ora_settimanale"], "Post «La settimana in TV»", stato.get("settimanale"))
        if piano or not stato.get("vuoto"):
            aggiungi(conf["ora_carosello"], "Carosello del giorno", stato.get("carosello"), "blocca_carosello")
            aggiungi(conf.get("ora_storia", conf["ora_carosello"]), "Storia animata del mattino", stato.get("storia"),
                     "blocca_carosello")
        for p in piano.get("post_singoli", []):
            from pit.grafica import nome_sport
            tipo = "Curiosità" if p.get("tipo") == "curiosita" else "Post singolo"
            aggiungi(p["pubblica_alle"], f"{tipo} · {nome_sport(p['sport'])}", stato.get("post", {}).get(p["file"]))
        if not piano and g >= oggi:
            uscite.append((datetime(g.year, g.month, g.day, 7, 0, tzinfo=FUSO),
                           _riga(conf["ora_anteprima"], "Preparazione contenuti e anteprima su Telegram",
                                 '<span class="badge prog">In programma</span>')))
    uscite = [u for u in uscite if u[0] >= adesso - timedelta(hours=2)]
    uscite.sort(key=lambda u: u[0])
    blocchi_uscite, giorno_corrente = [], None
    for quando, riga in uscite[:30]:
        if quando.date() != giorno_corrente:
            if giorno_corrente is not None:
                blocchi_uscite.append("</ul>")
            giorno_corrente = quando.date()
            etichetta = "Oggi" if giorno_corrente == oggi else ("Domani" if giorno_corrente == oggi + timedelta(days=1)
                                                                  else _data(giorno_corrente))
            blocchi_uscite.append(f'<h3>{etichetta}</h3><ul class="elenco">')
        blocchi_uscite.append(riga)
    if blocchi_uscite:
        blocchi_uscite.append("</ul>")
    else:
        blocchi_uscite.append('<p class="tenue">Nessuna uscita in programma.</p>')

    # ---------------------------------------------------------------- giorni già preparati
    giorni = []
    for d in sorted((x for x in cartella.iterdir() if x.is_dir() and x.name[:2] == "20"), reverse=True):
        g = date.fromisoformat(d.name)
        piano, stato = _leggi(d / "piano.json"), _leggi(d / "stato.json")
        carosello = [Path(n).with_suffix(".jpg").name for n in piano.get("carosello", [])] or \
            sorted(f.name for f in d.glob("carosello_*.jpg"))
        prova = g < inizio
        parti = [f'<section class="giorno"><h3>{_data(g)}{" · prova, non viene pubblicato" if prova else ""}</h3>']

        def _badge_giorno(valore, _prova=prova, _passato=g < oggi):
            if _prova:
                return ""
            if _passato and not valore:
                return '<span class="badge spento">Non pubblicato</span>'
            return _badge(valore)

        if carosello:
            parti.append(f'<div class="riga-titolo">Carosello {_badge_giorno(stato.get("carosello"))}</div>')
            parti.append('<div class="scorri">' + "".join(
                f'<a href="{d.name}/{n}"><img loading="lazy" src="{d.name}/{n}" alt=""></a>' for n in carosello
                if (d / n).exists()) + "</div>")
        singoli = piano.get("post_singoli", [])
        if singoli:
            parti.append('<div class="riga-titolo">Post singoli</div><div class="scorri">')
            for p in sorted(singoli, key=lambda p: p["pubblica_alle"]):
                n = Path(p["file"]).with_suffix(".jpg").name
                if (d / n).exists():
                    parti.append(f'<figure><a href="{d.name}/{n}"><img loading="lazy" src="{d.name}/{n}" alt=""></a>'
                                 f'<figcaption>{p["pubblica_alle"]} {_badge_giorno(stato.get("post", {}).get(p["file"]))}'
                                 f'</figcaption></figure>')
            parti.append("</div>")
        for s in piano.get("storie", []):
            if (d / s["video"]).exists():
                parti.append(f'<div class="riga-titolo">Storia del mattino {_badge_giorno(stato.get("storia"))}</div>'
                             f'<video class="storia" src="{d.name}/{s["video"]}" controls muted playsinline preload="none"'
                             f' poster="{d.name}/{Path(s["immagine"]).with_suffix(".jpg").name}"></video>')
        imm = sorted(f.name for f in d.glob("settimana_*.jpg"))
        if imm:
            parti.append(f'<div class="riga-titolo">La settimana in TV {_badge_giorno(stato.get("settimanale"))}</div>'
                         '<div class="scorri">' + "".join(
                             f'<a href="{d.name}/{n}"><img loading="lazy" src="{d.name}/{n}" alt=""></a>' for n in imm)
                         + "</div>")
        if len(parti) == 1:
            parti.append('<p class="tenue">Nessun contenuto.</p>')
        parti.append("</section>")
        giorni.append("".join(parti))

    # ---------------------------------------------------------------- storie promo
    promo_html = []
    for p in promo:
        video = cartella / "promo" / f"{p['id']}.mp4"
        quando = datetime.strptime(p["quando"], "%Y-%m-%d %H:%M")
        anteprima = (f'<video class="storia" src="promo/{video.name}" controls muted playsinline preload="none"'
                     f' poster="promo/{p["id"]}.jpg"></video>') if video.exists() else \
            '<div class="segnaposto">Il video viene creato fino a 3 ore prima</div>'
        promo_html.append(f'<figure class="promo">{anteprima}<figcaption>{_data(quando.date())} · {quando:%H:%M}<br>'
                          f'{html.escape(TIPI_PROMO.get(p["tipo"], p["tipo"]))}<br>{_badge(stato_promo.get(p["id"]))}'
                          f'</figcaption></figure>')

    pagina = f"""<!DOCTYPE html>
<html lang="it"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex">
<title>Palinsesto · Posto in Tribuna</title>
<style>
:root {{ --fondo:#0E0F12; --carta:#16171C; --linea:#2A2B31; --oro:#C9A45C; --crema:#EDE6D6; --tenue:#9A968C; }}
* {{ box-sizing:border-box; }}
body {{ margin:0; background:var(--fondo); color:var(--crema); font:15px/1.45 -apple-system, "Segoe UI", Inter, sans-serif; }}
main {{ max-width:720px; margin:0 auto; padding:20px 16px 60px; }}
header {{ border-bottom:1px solid var(--linea); padding-bottom:14px; margin-bottom:8px; }}
.marchio {{ color:var(--oro); letter-spacing:.25em; font-size:12px; font-weight:600; }}
h1 {{ font-family:"Playfair Display", Georgia, serif; font-size:30px; margin:6px 0 2px; }}
h2 {{ font-family:"Playfair Display", Georgia, serif; font-size:21px; margin:28px 0 6px; color:var(--oro); }}
h3 {{ font-size:13px; text-transform:uppercase; letter-spacing:.12em; color:var(--tenue); margin:18px 0 6px; }}
.tenue {{ color:var(--tenue); }}
.elenco {{ list-style:none; margin:0; padding:0; }}
.elenco li {{ display:flex; align-items:center; gap:12px; padding:10px 12px; background:var(--carta);
  border:1px solid var(--linea); border-radius:10px; margin-bottom:6px; }}
.ora {{ font-variant-numeric:tabular-nums; color:var(--oro); font-weight:600; min-width:44px; }}
.cosa {{ flex:1; }}
.badge {{ font-size:11px; font-weight:600; padding:3px 8px; border-radius:999px; white-space:nowrap; }}
.ok {{ background:#1f3a2a; color:#8fd1a5; }} .ko {{ background:#45201f; color:#f0a39b; }}
.attesa {{ background:#41351c; color:#e8c77c; }} .prog {{ background:#24252b; color:#c9c3b5; }}
.spento {{ background:#24252b; color:#77736b; }}
.giorno {{ background:var(--carta); border:1px solid var(--linea); border-radius:12px; padding:4px 12px 14px; margin:12px 0; }}
.riga-titolo {{ margin:12px 0 6px; display:flex; gap:8px; align-items:center; font-weight:600; }}
.scorri {{ display:flex; gap:8px; overflow-x:auto; padding-bottom:4px; }}
.scorri img {{ height:200px; border-radius:6px; display:block; }}
figure {{ margin:0; }} figcaption {{ font-size:12px; color:var(--tenue); margin-top:4px; }}
.storia {{ width:160px; aspect-ratio:9/16; border-radius:8px; background:#000; display:block; }}
.griglia {{ display:flex; gap:12px; flex-wrap:wrap; }}
.promo {{ width:160px; }}
.segnaposto {{ width:160px; aspect-ratio:9/16; border:1px dashed var(--linea); border-radius:8px; display:flex;
  align-items:center; justify-content:center; text-align:center; padding:12px; font-size:12px; color:var(--tenue); }}
footer {{ margin-top:30px; font-size:12px; color:var(--tenue); }}
</style></head><body><main>
<header><div class="marchio">POSTO IN TRIBUNA</div><h1>Palinsesto</h1>
<div class="tenue">Aggiornato {_data(oggi).lower()} alle {adesso:%H:%M} · si aggiorna a ogni giro dell'orologio</div></header>
<h2>Prossime uscite</h2>{''.join(blocchi_uscite)}
<h2>Storie promo</h2><div class="griglia">{''.join(promo_html) or '<p class="tenue">Nessuna.</p>'}</div>
<h2>Contenuti preparati</h2>{''.join(giorni) or '<p class="tenue">Ancora niente: i contenuti di ogni giorno si preparano alle 07:00.</p>'}
<footer>Orari italiani. I contenuti di un giorno vengono creati la mattina stessa alle 07:00; le storie promo fino a 3 ore prima.
Gli ultimi 7 giorni restano visibili, poi si cancellano.</footer>
</main></body></html>"""
    (cartella / "index.html").write_text(pagina, encoding="utf-8")
