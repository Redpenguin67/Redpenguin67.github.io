#!/usr/bin/env python3
# ============================================================
#  Vetrina Red-Penguin · prove
#  Uso, dalla cartella del repository:  python3 -I tests/prova_vetrina.py
#  1) con i dati dell'anteprima approvata il sito esce identico,
#     byte per byte, alle pagine approvate (tests/approvata/);
#  2) con un GitHub finto: legge solo i repository giusti, scarica
#     il logo, scarta dati sbagliati o pericolosi.
# ============================================================
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

QUI = Path(__file__).resolve().parent
RADICE = QUI.parent
GENERA = RADICE / "strumenti" / "genera_vetrina.py"
F = QUI / "github_finto"


def lancia(*arg, env=None):
    r = subprocess.run([sys.executable, "-I", str(GENERA), *arg], capture_output=True, text=True,
                       env={**os.environ, **(env or {})})
    assert r.returncode == 0, r.stderr
    return r.stdout


class Anteprima(unittest.TestCase):
    def test_uguale_alla_approvata(self):
        with tempfile.TemporaryDirectory() as t:
            lancia("--dati", str(QUI / "dati_anteprima"), "--senza-trasloco", t + "/sito")
            for f in ("index.html", "suite.html", "style.css"):
                self.assertEqual((Path(t) / "sito" / f).read_bytes(), (QUI / "approvata" / f).read_bytes(), f)
            for f in ("banner_software.jpg", "banner_suite.jpg", "logo_arianna.png", "logo_varco.png", "favicon.png"):
                self.assertTrue((Path(t) / "sito" / "assets" / f).exists(), f)


class GitHubFinto(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        prometeo = json.loads((F / "prometeo_vetrina.json").read_text(encoding="utf-8"))
        cattivo = dict(prometeo, id="cattivo", nome="<script>alert(1)</script>", repository="Redpenguin67/CATTIVO",
                       deb="https://esempio.invalid/virus.deb", gruppo="suite", logo="../../segreto")
        repos = [{"name": n, "full_name": "Redpenguin67/" + n, "fork": fork, "archived": False, "private": False}
                 for n, fork in (("PROMETEO", False), ("ARIANNA", False), ("CATTIVO", False), ("ROTTO", False),
                                 ("prometeo-prove", False), ("Redpenguin67.github.io", False), ("COPIA", True))]
        file = {"/repos/Redpenguin67/PROMETEO/contents/vetrina.json": json.dumps(prometeo).encode(),
                "/repos/Redpenguin67/PROMETEO/contents/assets/logo.png": (F / "prometeo_logo.png").read_bytes(),
                "/repos/Redpenguin67/CATTIVO/contents/vetrina.json": json.dumps(cattivo).encode(),
                "/repos/Redpenguin67/ROTTO/contents/vetrina.json": b"{non e' json",
                "/repos/Redpenguin67/prometeo-prove/contents/vetrina.json": json.dumps(prometeo).encode(),
                "/repos/Redpenguin67/COPIA/contents/vetrina.json": json.dumps(prometeo).encode()}
        cls.chiesti = []

        class G(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_GET(self):
                cls.chiesti.append((self.path, self.headers.get("Authorization")))
                p = self.path.split("?")[0]
                corpo = json.dumps(repos).encode() if p == "/users/Redpenguin67/repos" else file.get(p)
                self.send_response(200 if corpo is not None else 404)
                self.end_headers()
                self.wfile.write(corpo or b'{"message":"Not Found"}')
        cls.srv = ThreadingHTTPServer(("127.0.0.1", 0), G)
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        cls.tmp = Path(tempfile.mkdtemp())
        cls.uscita = lancia("--github", "Redpenguin67", str(cls.tmp / "sito"),
                            env={"VETRINA_API": f"http://127.0.0.1:{cls.srv.server_address[1]}", "GH_TOKEN": "PROVA"})
        cls.sw = (cls.tmp / "sito" / "index.html").read_text(encoding="utf-8")
        cls.su = (cls.tmp / "sito" / "suite.html").read_text(encoding="utf-8")

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_prometeo_in_software(self):
        self.assertIn('<article class="scheda" id="prometeo">', self.sw)
        self.assertIn("https://github.com/Redpenguin67/PROMETEO/releases/download/v2.0.3/rp-prometeo_2.0.3_all.deb",
                      self.sw)
        self.assertIn("<span>v2.0.3</span><span>Solo Linux</span><span>Sviluppo</span>", self.sw)
        self.assertIn("1 programma · aggiornato il 02/12/2026", self.sw)
        self.assertEqual((self.tmp / "sito" / "assets" / "logo_prometeo.png").read_bytes(),
                         (F / "prometeo_logo.png").read_bytes())

    def test_repository_esclusi(self):
        letti = {p for p, _ in self.chiesti}
        for nome in ("prometeo-prove", "Redpenguin67.github.io", "COPIA"):
            self.assertNotIn(f"/repos/Redpenguin67/{nome}/contents/vetrina.json", letti)
        self.assertTrue(all(a == "Bearer PROVA" for _, a in self.chiesti))

    def test_dati_pericolosi(self):
        self.assertNotIn("<script>", self.su)
        self.assertIn("&lt;script&gt;", self.su)
        self.assertNotIn("esempio.invalid", self.su)
        self.assertNotIn("segreto", " ".join(p for p, _ in self.chiesti))
        self.assertIn('src="assets/red_penguin.png"', self.su)          # niente logo: il pinguino
        self.assertIn("vetrina.json non valido", self.uscita)           # ROTTO

    def test_trasloco_e_miniature(self):
        self.assertNotIn("Trasloco in corso", self.sw)
        self.assertNotIn('href="https://github.com/Redpenguin67/RP-Software"', self.sw)
        self.assertIn('<a class="mini" href="suite.html#cattivo">', self.sw)


if __name__ == "__main__":
    unittest.main(verbosity=2)
