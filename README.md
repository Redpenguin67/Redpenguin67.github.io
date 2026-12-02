# Vetrina Red-Penguin

Il sito **https://redpenguin67.github.io/**: le pagine *Red Penguin Software* e *Red Penguin OSINT Suite*.

Non si scrive a mano. Ogni programma ha il suo repository (`Redpenguin67/ARIANNA`, `Redpenguin67/PROMETEO`…) con un
file `vetrina.json`, scritto da PROMETEO a ogni pubblicazione. L'azione **Vetrina** legge quei file, rifà le due pagine
e le pubblica su GitHub Pages:
- quando PROMETEO avvisa (`repository_dispatch`, evento `prometeo`);
- a mano: **Actions → Vetrina → Run workflow**;
- una volta al giorno, e a ogni modifica di questo repository.

| Percorso | Cosa |
|---|---|
| `.github/workflows/vetrina.yml` | l'azione: prove, generazione, pubblicazione |
| `strumenti/genera_vetrina.py` | il generatore (solo libreria standard di Python) |
| `strumenti/modelli/` | le due pagine con le parti fisse (aspetto approvato) |
| `strumenti/stile.css` | lo stile comune |
| `strumenti/impostazioni.json` | repository da escludere, riga del trasloco |
| `assets/` | banner, pinguino e icona; i loghi dei programmi arrivano dai loro repository |
| `tests/` | prove: con i dati dell'anteprima il sito esce identico a quello approvato; GitHub finto |

Prova in locale: `python3 -I tests/prova_vetrina.py`, poi
`python3 -I strumenti/genera_vetrina.py --dati tests/dati_anteprima /tmp/sito` e apri `/tmp/sito/index.html`.

---
Powered by Red-Penguin 🐧 · Antonio Mazzeo · IamRedPenguin@proton.me · codice MIT, loghi e grafica: tutti i diritti riservati
