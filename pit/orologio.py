"""L'orologio: parte ogni 15 minuti e fa quello che è previsto a quell'ora.

- storie promozionali (config/promo.yaml) all'orario indicato
- dal giorno di inizio (config/pubblicazione.yaml):
  07:00  genera i contenuti del giorno e manda l'anteprima su Telegram con i tasti
  08:00  (solo lunedì) post "La settimana in TV"
  09:15  carosello del giorno
  10:00  storia animata del mattino
  durante il giorno: i post singoli all'orario scritto nel piano
- tasti Telegram: Blocca tutto oggi / Annulla blocco (storie promo: Blocca questa storia / Annulla blocco)
- controllo del token Instagram una volta al giorno
- pulizia delle immagini più vecchie di una settimana
Ogni azione viene segnata nello stato (ramo "immagini") prima di passare alla successiva,
così un post non esce mai due volte.
"""
from __future__ import annotations

import os
import traceback
from datetime import date, datetime, time as orario, timedelta
from pathlib import Path

import yaml

from pit import app, grafica, instagram, palinsesto, telegram
from pit.deposito import Deposito
from pit.modelli import FUSO

RADICE = Path(__file__).resolve().parents[1]
CONF = yaml.safe_load((RADICE / "config" / "pubblicazione.yaml").read_text(encoding="utf-8"))
PROMO = yaml.safe_load((RADICE / "config" / "promo.yaml").read_text(encoding="utf-8")).get("storie", [])


def _ora(testo: str) -> orario:
    h, m = testo.split(":")
    return orario(int(h), int(m))


def _avvisa(testo: str) -> None:
    if os.environ.get("TELEGRAM_BOT_TOKEN"):
        try:
            telegram.testo(testo)
        except Exception as errore:
            print("Telegram non raggiungibile:", errore)


class Orologio:
    def __init__(self, adesso: datetime | None = None, cartella: Path = Path("pubblico")):
        self.adesso = adesso or datetime.now(FUSO)
        self.oggi = self.adesso.date()
        self.dep = Deposito(cartella, CONF.get("giorni_conservazione", 7))
        self.cartella_oggi = self.dep.cartella / self.oggi.isoformat()
        self.nome_stato = f"{self.oggi.isoformat()}/stato.json"

    def _salva(self, messaggio: str) -> None:
        try:  # pagina "Palinsesto" e web app non devono mai bloccare la pubblicazione
            palinsesto.scrivi(self.dep.cartella, datetime.now(FUSO))
            app.copia_statici(self.dep.cartella / "app")
        except Exception:
            traceback.print_exc()
        self.dep.salva(messaggio, self.oggi)

    def _è_ora(self, testo: str) -> bool:
        return self.adesso.time() >= _ora(testo)

    # ------------------------------------------------------------------ storie promo
    def storie_promo(self) -> None:
        """Ogni storia promo esce da sola all'orario previsto. Su Telegram arriva l'anteprima 3 ore prima,
        con il tasto «Blocca questa storia»: si pubblica solo se non è bloccata.

        Il blocco si ricalcola ogni volta dai tasti premuti (Telegram li conserva 24 ore): l'ultimo tocco
        vale, anche se un salvataggio precedente non è riuscito."""
        stato = self.dep.leggi_stato("promo/stato.json")
        cambiato = False
        for p in PROMO:
            quando = datetime.strptime(p["quando"], "%Y-%m-%d %H:%M").replace(tzinfo=FUSO)
            fase = stato.get(p["id"])
            if fase in ("pubblicata", "scartata", "scaduta", "in_corso") or (fase or "").startswith("errore"):
                continue
            if not (quando - timedelta(hours=3) <= self.adesso):
                continue
            if self.adesso > quando + timedelta(hours=6):
                if fase in ("pronta", "in_attesa", "approvata"):
                    stato[p["id"]] = "scaduta"
                    cambiato = True
                    _avvisa(f"Storia promo {p['id']} non pubblicata: orario passato da oltre 6 ore.")
                continue
            cartella = self.dep.cartella / "promo"
            video = cartella / f"{p['id']}.mp4"
            if fase is None:  # prepara e manda l'anteprima con il tasto di blocco
                with grafica.Fotografo() as f:
                    video = grafica.storia_promo(f, p["tipo"], cartella, p["id"])
                instagram.converti_jpeg(cartella)
                stato[p["id"]] = fase = "pronta"
                self.dep.scrivi_stato("promo/stato.json", stato)
                self._salva(f"Storia promo {p['id']}")
                telegram.anteprima_promo(video, p["id"], quando.strftime("%H:%M"))
            # tasti: l'ultimo tocco decide (anche i vecchi «Approva» / «Scarta»)
            try:
                premuti = telegram.leggi_tasti(p["id"])
            except Exception as errore:  # Telegram irraggiungibile: vale lo stato salvato
                print(f"Tasti non letti: {errore}")
                premuti = []
            nuova = fase
            for _, azione in premuti:
                if azione in ("blocca", "scarta"):
                    nuova = "bloccata"
                elif azione in ("sblocca", "approva"):
                    nuova = "pronta"
            if nuova in ("in_attesa", "approvata"):  # stati del vecchio sistema ad approvazione
                nuova = "pronta"
            if nuova != fase:
                stato[p["id"]] = fase = nuova
                cambiato = True
            if fase == "pronta" and self.adesso >= quando:
                stato[p["id"]] = "in_corso"
                self.dep.scrivi_stato("promo/stato.json", stato)
                self._salva(f"Pubblico storia promo {p['id']}")
                url_video = self.dep.aspetta_online(f"promo/{video.name}")
                url_img = self.dep.url(f"promo/{p['id']}.jpg")
                try:
                    instagram.pubblica_storia(url_video, url_img)
                    stato[p["id"]] = "pubblicata"
                    _avvisa(f"Storia promo {p['id']} pubblicata su Instagram.")
                except RuntimeError as errore:
                    stato[p["id"]] = f"errore: {errore}"
                    _avvisa(f"Storia promo {p['id']} NON pubblicata: {errore}")
                cambiato = True
        if cambiato:
            self.dep.scrivi_stato("promo/stato.json", stato)
            self._salva("Stato storie promo")

    # ------------------------------------------------------------------ web app
    def web_app(self) -> None:
        """Dati della web app per oggi e i prossimi 6 giorni: una volta al giorno, dalle 6."""
        cartella = self.dep.cartella / "app"
        if self.adesso.hour < 6 or not app.da_aggiornare(cartella, self.oggi):
            return
        quanti = app.scrivi_dati(cartella, self.oggi)
        self._salva(f"Web app: {quanti} eventi nei prossimi 7 giorni")

    # ------------------------------------------------------------------ giornata
    def giornata(self) -> None:
        if self.oggi < date.fromisoformat(CONF["inizio"]) or not self._è_ora(CONF["ora_anteprima"]):
            return
        stato = self.dep.leggi_stato(self.nome_stato)
        piano_file = self.cartella_oggi / "piano.json"

        # 1. genera e manda l'anteprima
        if not stato.get("generato"):
            from pit.main import genera
            piano = genera(self.oggi, self.cartella_oggi)
            stato["generato"] = True
            stato["vuoto"] = piano is None
            if piano:
                instagram.converti_jpeg(self.cartella_oggi)
            self.dep.scrivi_stato(self.nome_stato, stato)
            self._salva(f"Contenuti del {self.oggi}")
            if piano:
                telegram.anteprima(self.cartella_oggi, con_tasti=True)
            else:
                _avvisa(f"{self.oggi}: nessun evento trovato, oggi non esce il carosello.")
            avviso = instagram.controlla_token()
            if avviso:
                _avvisa(avviso)

        # 2. tasti premuti su Telegram
        gestiti = set(stato.get("tasti_gestiti", []))
        try:
            premuti = telegram.leggi_tasti(self.oggi.isoformat())
        except Exception as errore:  # Telegram irraggiungibile: si leggono al prossimo giro, si pubblica lo stesso
            print(f"Tasti non letti: {errore}")
            premuti = []
        for id_tasto, azione in premuti:
            if id_tasto in gestiti:
                continue
            gestiti.add(id_tasto)
            if azione == "pubblica":
                stato["pubblica_ora"] = True
                stato.pop("blocca_carosello", None)
                pass  # la conferma la scrive pit.tasti nel messaggio
            elif azione == "blocca":
                stato["blocca_carosello"] = True
                pass
            elif azione == "blocca_tutto":
                stato["blocca_tutto"] = True
                pass
            elif azione == "sblocca":
                stato.pop("blocca_carosello", None)
                stato.pop("blocca_tutto", None)
                pass
        stato["tasti_gestiti"] = sorted(gestiti)
        self.dep.scrivi_stato(self.nome_stato, stato)
        if stato.get("vuoto") or not piano_file.exists():
            self._salva(f"Stato del {self.oggi}")
            return
        import json
        piano = json.loads(piano_file.read_text(encoding="utf-8"))
        bloccato_tutto = stato.get("blocca_tutto")

        # 3. post settimanale del lunedì
        if self.oggi.weekday() == 0 and self._è_ora(CONF["ora_settimanale"]) and not stato.get("settimanale") \
                and not bloccato_tutto:
            self._esegui(stato, "settimanale", self._pubblica_settimanale)

        # 4. carosello + storia del mattino
        if not stato.get("carosello") and not bloccato_tutto and not stato.get("blocca_carosello") \
                and (self._è_ora(CONF["ora_carosello"]) or stato.get("pubblica_ora")):
            self._esegui(stato, "carosello", lambda: self._pubblica_carosello(piano))
        if stato.get("carosello") == "pubblicato" and not stato.get("storia") and not bloccato_tutto \
                and not stato.get("blocca_carosello") \
                and (self._è_ora(CONF.get("ora_storia", CONF["ora_carosello"])) or stato.get("pubblica_ora")):
            self._esegui(stato, "storia", lambda: self._pubblica_storia(piano))

        # 5. post singoli
        post = stato.setdefault("post", {})
        for p in piano.get("post_singoli", []):
            if p["file"] in post or bloccato_tutto:
                continue
            quando = datetime.combine(self.oggi, _ora(p["pubblica_alle"]), tzinfo=FUSO)
            if self.adesso < quando:
                continue
            if self.adesso > quando + timedelta(minutes=CONF.get("ritardo_massimo_min", 80)):
                post[p["file"]] = "saltato (troppo tardi)"
                continue
            post[p["file"]] = "in_corso"
            self.dep.scrivi_stato(self.nome_stato, stato)
            self._salva(f"Post {p['file']}")
            try:
                url = self.dep.aspetta_online(f"{self.oggi.isoformat()}/{Path(p['file']).with_suffix('.jpg').name}")
                instagram.pubblica_singolo(None, url.rsplit("/", 1)[1], p.get("didascalia", ""), url=url)
                post[p["file"]] = "pubblicato"
            except Exception as errore:
                post[p["file"]] = f"errore: {errore}"
                _avvisa(f"Post {p['sport']} NON pubblicato: {errore}")
        self.dep.scrivi_stato(self.nome_stato, stato)
        self._salva(f"Stato del {self.oggi}")

    def _esegui(self, stato: dict, chiave: str, azione) -> None:
        stato[chiave] = "in_corso"  # segnato prima: se qualcosa si interrompe non si ripubblica
        self.dep.scrivi_stato(self.nome_stato, stato)
        self._salva(f"{chiave} del {self.oggi}")
        try:
            azione()
            stato[chiave] = "pubblicato"
        except Exception as errore:
            traceback.print_exc()
            stato[chiave] = f"errore: {errore}"
            _avvisa(f"{chiave.capitalize()} del {self.oggi} NON pubblicato: {errore}")
        self.dep.scrivi_stato(self.nome_stato, stato)
        self._salva(f"Stato {chiave} del {self.oggi}")

    def _url_cartella(self) -> str:
        return self.dep.url(self.oggi.isoformat())

    def _pubblica_carosello(self, piano: dict) -> None:
        primo = Path(piano["carosello"][0]).with_suffix(".jpg").name
        self.dep.aspetta_online(f"{self.oggi.isoformat()}/{primo}")
        os.environ["URL_IMMAGINI"] = self._url_cartella()
        instagram.pubblica_carosello(self.cartella_oggi)
        _avvisa(f"Carosello del {self.oggi} pubblicato su @postointribuna")

    def _pubblica_storia(self, piano: dict) -> None:
        storia = piano["storie"][0]
        url_video = self.dep.aspetta_online(f"{self.oggi.isoformat()}/{storia['video']}")
        url_img = self.dep.url(f"{self.oggi.isoformat()}/{Path(storia['immagine']).with_suffix('.jpg').name}")
        instagram.pubblica_storia(url_video, url_img)

    def _pubblica_settimanale(self) -> None:
        from pit.settimana import genera_settimana

        risultato = genera_settimana(self.oggi, self.cartella_oggi)
        if not risultato:
            raise RuntimeError("nessun evento in calendario per la settimana")
        instagram.converti_jpeg(self.cartella_oggi)
        self._salva(f"Post settimanale del {self.oggi}")
        nomi = [Path(n).with_suffix(".jpg").name for n in risultato["file"]]
        self.dep.aspetta_online(f"{self.oggi.isoformat()}/{nomi[0]}")
        os.environ["URL_IMMAGINI"] = self._url_cartella()
        instagram.pubblica_carosello_file(nomi, risultato["didascalia"])
        _avvisa("Post settimanale pubblicato su @postointribuna")


def main() -> None:
    o = Orologio()
    o.dep.apri()
    print(f"Orologio: {o.adesso:%Y-%m-%d %H:%M}")
    for passo in (o.storie_promo, o.giornata, o.web_app):
        try:
            passo()
        except Exception as errore:  # un errore in un passo non deve fermare gli altri
            traceback.print_exc()
            _avvisa(f"Errore nell'orologio ({passo.__name__}): {errore}")
    if not (o.dep.cartella / "index.html").exists():  # prima volta: crea la pagina Palinsesto
        o._salva("Pagina Palinsesto")


if __name__ == "__main__":
    main()
