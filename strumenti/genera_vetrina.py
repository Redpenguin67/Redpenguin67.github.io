#!/usr/bin/env python3
# ============================================================
#  Vetrina Red-Penguin · generatore del sito
#  Powered by Red-Penguin · Licenza MIT
#
#  Legge i vetrina.json dei programmi (uno per repository, scritto
#  da PROMETEO a ogni pubblicazione) e scrive il sito statico:
#    index.html   Red Penguin Software   (gruppo «software»)
#    suite.html   Red Penguin OSINT Suite (gruppo «suite»)
#    style.css, assets/ (banner, icone e logo di ogni programma)
#  L'aspetto è quello dell'anteprima approvata (fase 1): le parti
#  fisse stanno in strumenti/modelli/, qui si compongono solo le
#  schede dei programmi, le miniature della suite e il conteggio.
#
#  Uso:
#    genera_vetrina.py --github Redpenguin67 _site
#        legge da GitHub tutti i repository pubblici del proprietario
#        che hanno un vetrina.json (token in GH_TOKEN o GITHUB_TOKEN)
#    genera_vetrina.py --dati cartella _site
#        legge <cartella>/*.json e i loghi <cartella>/logo_<id>.png
#  Solo libreria standard di Python.
# ============================================================
import argparse
import html
import json
import os
import re
import shutil
import sys
import urllib.error
import urllib.request
from datetime import date
from pathlib import Path

QUI = Path(__file__).resolve().parent
RADICE = QUI.parent
API = os.environ.get("VETRINA_API", "https://api.github.com")      # le prove usano un GitHub finto
RE_ID = re.compile(r"^[a-z0-9][a-z0-9-]{0,40}$")
RE_REPO = re.compile(r"^[A-Za-z0-9-]+/[A-Za-z0-9._-]+$")
PICCOLE = {"di", "dei", "del", "della", "delle", "degli", "dell", "e", "ed", "in", "per", "il", "lo", "la", "le", "gli",
           "a", "al", "all", "alla", "allo", "ai", "agli", "alle", "of", "and", "the"}


# ------------------------------------------------------------
#  impostazioni
# ------------------------------------------------------------
def impostazioni():
    return json.loads((QUI / "impostazioni.json").read_text(encoding="utf-8"))


# ------------------------------------------------------------
#  testi
# ------------------------------------------------------------
def esc(t):
    return html.escape(t or "", quote=True)


def in_linea(t):
    """Markdown in linea, quanto basta per le descrizioni: `codice` e **grassetto**."""
    t = esc(t)
    t = re.sub(r"`([^`]+)`", r"<code>\1</code>", t)
    return re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", t)


def iniziali(nome, testo):
    """Come in PROMETEO: le posizioni delle lettere del nome se il testo ne è l'acronimo, altrimenti None."""
    lettere = [c for c in (nome or "").upper() if c.isalpha()]
    if len(lettere) < 3 or not testo:
        return None
    pos, i = [], 0
    for m in re.finditer(r"[^\W\d_]+", testo):
        w = m.group(0)
        if i < len(lettere) and w[0].upper() == lettere[i] and w.lower() not in PICCOLE:
            pos.append(m.start())
            i += 1
    return pos if i == len(lettere) else None


def acronimo(testo, pos):
    r, ultimo = [], 0
    for p in pos:
        r.append(esc(testo[ultimo:p]) + f'<b class="ini">{esc(testo[p])}</b>')
        ultimo = p + 1
    return "".join(r) + esc(testo[ultimo:])


def data_it(iso):
    try:
        a, m, g = iso.split("-")
        return f"{g}/{m}/{a}"
    except ValueError:
        return iso


# ------------------------------------------------------------
#  i pezzi della pagina
# ------------------------------------------------------------
def scheda(p):
    repo = f"https://github.com/{p['repository']}"
    r = [f'<article class="scheda" id="{p["id"]}">',
         f'<a href="{repo}" tabindex="-1" aria-hidden="true"><img src="{p["_logo"]}" alt="" width="112" height="112" '
         'loading="lazy"></a>',
         "<div>",
         f'<h3 class="nome"><a href="{repo}">{esc(p["nome"])}</a></h3>']
    sotto = p.get("sottotitolo", "")
    pos = iniziali(p["nome"], sotto)
    if pos:
        r.append(f'<div class="sotto acr" title="Il nome è un acronimo">{acronimo(sotto, pos)}</div>')
    elif sotto:
        r.append(f'<div class="sotto">{esc(sotto)}</div>')
    nome_sig = p.get("nome_significato", "")
    if nome_sig and not pos:
        pn = iniziali(p["nome"], nome_sig)
        if pn:
            r.append(f'<p class="perche acr"><span>Il nome</span> {acronimo(nome_sig, pn)}</p>')
        else:
            r.append(f'<p class="perche"><span>Il nome</span> {esc(nome_sig)}</p>')
    if p.get("a_cosa_serve"):
        r.append(f'<p class="descr">{in_linea(p["a_cosa_serve"])}</p>')
    if p.get("avviso"):
        r.append(f'<p class="avviso">⚠ {in_linea(p["avviso"])}</p>')
    dati = [f"v{esc(p['versione'])}" if p.get("versione") else "",
            "Linux · Windows" if p.get("_setup") else "Solo Linux", esc(p.get("categoria", ""))]
    r.append('<div class="dati">' + "".join(f"<span>{x}</span>" for x in dati if x) + "</div>")
    r.append('<div class="azioni">')
    if p.get("_deb"):
        r.append(f'<a class="btn pieno" href="{esc(p["_deb"])}">⬇ Scarica il .deb</a>')
    if p.get("_setup"):
        r.append(f'<a class="btn" href="{esc(p["_setup"])}">Setup per Windows</a>')
    r.append(f'<a class="btn" href="{repo}">Pagina del programma →</a>')
    r += ["</div>", "</div>", "</article>"]
    return "\n".join(r)


def mini(p):
    return (f'<a class="mini" href="suite.html#{p["id"]}"><img src="{p["_logo"]}" alt="" width="72" height="72" '
            f'loading="lazy"><b>{esc(p["nome"])}</b><span>{esc(p.get("categoria", ""))}</span></a>')


def conteggio(progs):
    if not progs:
        return "trasloco in corso"
    quando = max((p.get("aggiornato", "") for p in progs), default="") or date.today().isoformat()
    return f"{len(progs)} programm{'a' if len(progs) == 1 else 'i'} · aggiornato il {data_it(quando)}"


def trasloco(imp, gruppo, progs):
    t = imp.get("trasloco") or {}
    if not t.get("attivo"):
        return ""
    raccolta = t.get("software" if gruppo == "software" else "suite", "")
    link = f'<a href="{esc(raccolta)}">{esc(raccolta.rsplit("/", 1)[-1])}</a>'
    if progs:
        testo = ("Trasloco in corso: ogni programma passa nel suo repository e compare qui quando è pronto. "
                 f"Gli altri, per ora, sono ancora nella raccolta {link}.")
    else:
        testo = f"I programmi stanno traslocando ciascuno nel suo repository: per ora sono ancora nella raccolta {link}."
    return f'\n<p class="testo" style="margin-top:18px">{testo}</p>'


def pagina(modello, progs, imp, gruppo, suite=()):
    s = (QUI / "modelli" / modello).read_text(encoding="utf-8")
    s = s.replace("{{CONTEGGIO}}", esc(conteggio(progs)))
    s = s.replace("{{SCHEDE}}", "\n".join(scheda(p) for p in progs))
    s = s.replace("{{TRASLOCO}}", trasloco(imp, gruppo, progs))
    s = s.replace("{{MINIS}}", "".join(mini(p) for p in suite))
    return s


# ------------------------------------------------------------
#  controllo dei dati di un programma (vengono da altri repository)
# ------------------------------------------------------------
def pulisci(d, repository):
    """Il vetrina.json di un programma, controllato; None se non è utilizzabile."""
    if not isinstance(d, dict) or not RE_ID.match(str(d.get("id", ""))) or not d.get("nome"):
        return None
    repo = d.get("repository") if RE_REPO.match(str(d.get("repository", ""))) else repository
    if not repo or not RE_REPO.match(repo):
        return None
    p = {k: d[k] for k in ("id", "nome", "versione", "categoria", "sottotitolo", "nome_significato", "a_cosa_serve",
                           "avviso", "aggiornato", "logo") if isinstance(d.get(k), str)}
    p["repository"] = repo
    p["gruppo"] = "suite" if d.get("gruppo") == "suite" else "software"
    base = f"https://github.com/{repo}/"
    p["_deb"] = d["deb"] if str(d.get("deb", "")).startswith(base) else ""
    p["_setup"] = d["setup"] if str(d.get("setup", "")).startswith(base) and d.get("windows", True) else ""
    if not re.match(r"^\d{4}-\d{2}-\d{2}$", p.get("aggiornato", "")):
        p["aggiornato"] = ""
    return p


# ------------------------------------------------------------
#  da dove si leggono i programmi
# ------------------------------------------------------------
def da_cartella(cartella, sito):
    progs = []
    for f in sorted(Path(cartella).glob("*.json")):
        p = pulisci(json.loads(f.read_text(encoding="utf-8")), "")
        if p is None:
            print(f"  ignorato {f.name}: dati non validi")
            continue
        logo = Path(cartella) / f"logo_{p['id']}.png"
        p["_logo"] = "assets/red_penguin.png"
        if logo.exists():
            shutil.copy(logo, sito / "assets" / logo.name)
            p["_logo"] = f"assets/{logo.name}"
        progs.append(p)
    return progs


def _chiedi(percorso, grezzo=False):
    req = urllib.request.Request(API + percorso, headers={
        "Accept": "application/vnd.github.raw" if grezzo else "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "vetrina-red-penguin"})
    token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(req, timeout=30) as r:
        dati = r.read()
    return dati if grezzo else json.loads(dati)


def da_github(proprietario, sito, imp):
    escludi = {x.lower() for x in imp.get("escludi", [])} | {f"{proprietario}.github.io".lower()}
    repos, pagina_n = [], 1
    while True:
        blocco = _chiedi(f"/users/{proprietario}/repos?per_page=100&type=owner&page={pagina_n}")
        repos += blocco
        if len(blocco) < 100:
            break
        pagina_n += 1
    progs = []
    for r in sorted(repos, key=lambda x: x["name"].lower()):
        if r.get("fork") or r.get("archived") or r.get("private") or r["name"].lower() in escludi:
            continue
        full = r["full_name"]
        try:
            d = json.loads(_chiedi(f"/repos/{full}/contents/vetrina.json", grezzo=True))
        except urllib.error.HTTPError as e:
            if e.code != 404:
                print(f"  {full}: vetrina.json non letto ({e.code})")
            continue
        except (ValueError, urllib.error.URLError) as e:
            print(f"  {full}: vetrina.json non valido ({e})")
            continue
        p = pulisci(d, full)
        if p is None:
            print(f"  {full}: vetrina.json senza i dati essenziali, ignorato")
            continue
        if any(x["id"] == p["id"] for x in progs):
            print(f"  {full}: id «{p['id']}» già usato da un altro repository, ignorato")
            continue
        p["_logo"] = "assets/red_penguin.png"
        logo = p.get("logo", "")
        if logo and ".." not in logo and not logo.startswith("/"):
            try:
                (sito / "assets" / f"logo_{p['id']}.png").write_bytes(_chiedi(f"/repos/{full}/contents/{logo}", True))
                p["_logo"] = f"assets/logo_{p['id']}.png"
            except (urllib.error.HTTPError, urllib.error.URLError) as e:
                print(f"  {full}: logo non letto ({e}), uso il pinguino")
        print(f"  {full}: {p['nome']} {p.get('versione', '')} ({p['gruppo']})")
        progs.append(p)
    return progs


# ------------------------------------------------------------
def genera(progs, sito, imp):
    progs = sorted(progs, key=lambda p: p["id"])
    sw = [p for p in progs if p["gruppo"] == "software"]
    su = [p for p in progs if p["gruppo"] == "suite"]
    (sito / "index.html").write_text(pagina("software.html", sw, imp, "software", su), encoding="utf-8")
    (sito / "suite.html").write_text(pagina("suite.html", su, imp, "suite"), encoding="utf-8")
    shutil.copy(QUI / "stile.css", sito / "style.css")
    print(f"vetrina: {len(sw)} programmi in Software, {len(su)} nella suite → {sito}")


def main(argv=None):
    ap = argparse.ArgumentParser(description="Genera la vetrina Red-Penguin")
    fonte = ap.add_mutually_exclusive_group(required=True)
    fonte.add_argument("--github", metavar="PROPRIETARIO", help="legge i vetrina.json dai repository su GitHub")
    fonte.add_argument("--dati", metavar="CARTELLA", help="legge i vetrina.json da una cartella (prove)")
    ap.add_argument("--senza-trasloco", action="store_true", help="niente riga sul trasloco (prove)")
    ap.add_argument("sito", help="cartella in cui scrivere il sito")
    a = ap.parse_args(argv)
    imp = impostazioni()
    if a.senza_trasloco:
        imp["trasloco"] = {"attivo": False}
    sito = Path(a.sito)
    if sito.exists():
        shutil.rmtree(sito)
    shutil.copytree(RADICE / "assets", sito / "assets")
    progs = da_github(a.github, sito, imp) if a.github else da_cartella(a.dati, sito)
    genera(progs, sito, imp)
    return 0


if __name__ == "__main__":
    sys.exit(main())
