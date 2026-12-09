# Posto in Tribuna · il palinsesto dello sport

Programma che ogni mattina prepara i contenuti della pagina Instagram **@postointribuna**:
gli eventi sportivi del giorno e la piattaforma italiana dove vederli.

La pagina è dedicata soprattutto agli **sport meno seguiti in Italia**: il calcio va sempre per ultimo,
e in inverno gli sport invernali vengono per primi.

## Cosa produce (fase 1: prototipo, nessuna pubblicazione)

Per ogni giorno, nella cartella `uscita/<data>/`:

| File | Contenuto |
| --- | --- |
| `carosello_01_copertina.png` … | Carosello del mattino: copertina + una slide per sport (4:5) |
| `post_<sport>.png` | Post singoli per gli sport con eventi importanti (massimo 5) |
| `storia_mattino.png` / `.html` | Storia "Oggi in tribuna" (l'HTML è animato: servirà per il video) |
| `didascalia.txt` | Testo del post con tutti gli eventi |
| `piano.json` | Orari di pubblicazione previsti e avvisi (eventi senza piattaforma) |

## Come funziona

1. **Calendari** (`pit/fonti/`): calcio da football-data.org, Formula 1 da OpenF1,
   gli altri sport da file YAML caricati a inizio stagione in `dati/calendari/`.
2. **Diritti TV** (`pit/diritti.py`): ogni competizione è abbinata alle piattaforme italiane con la tabella
   `config/diritti_tv.csv` (oppure un Google Sheet pubblicato come CSV) e le eccezioni per singolo evento.
3. **Ordine** (`pit/ordinamento.py`, `config/sport.yaml`): sport meno seguiti prima, calcio per ultimo.
4. **Grafica** (`templates/`, `pit/grafica.py`): modelli HTML fotografati in PNG con un browser senza finestra.

Tutto è gratuito: GitHub Actions su repository pubblico, football-data.org piano Free
(solo uso non commerciale), OpenF1 senza registrazione.

## Prova

```bash
pip install -r requirements.txt
python -m playwright install chromium
python -m pit.main --demo --data 2026-12-13   # calendario di esempio, nessuna chiamata esterna
python -m pit.main                            # oggi, dati veri
```

Su GitHub: scheda **Actions → Genera i contenuti del giorno → Run workflow**.
Le immagini si scaricano dal riquadro "Artifacts" in fondo all'esecuzione.

## Impostazioni (Settings → Secrets and variables → Actions)

| Nome | Tipo | A cosa serve |
| --- | --- | --- |
| `FOOTBALL_DATA_TOKEN` | Secret | Chiave gratuita di football-data.org |
| `DIRITTI_TV_CSV_URL` | Variable | (facoltativo) Google Sheet della tabella diritti, pubblicato come CSV |
| `DIRITTI_ECCEZIONI_CSV_URL` | Variable | (facoltativo) Google Sheet delle eccezioni, pubblicato come CSV |

## Da fare nelle prossime fasi

- Compilare la tabella diritti TV vera (le righe attuali sono **di esempio**).
- Caricare i calendari di stagione (sci, biathlon, NBA, NFL, tennis, vela, triathlon…).
- Eventi della notte (NBA, NFL): annunciarli la sera prima.
- Anteprima su Telegram con tasto "Blocca".
- Pubblicazione su Instagram (API ufficiale, account Business) e storie come video.
