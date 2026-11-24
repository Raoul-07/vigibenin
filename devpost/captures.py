"""Captures d'écran pour Devpost (#21), refaites en une commande.

    pip install playwright && playwright install chromium     # une seule fois, hors requirements.txt
    .venv/bin/python -m backend &                              # ou utiliser --url sur le site en ligne
    python devpost/captures.py --url http://localhost:8000 --verdicts https://vigibenin.onrender.com

Écrit dans devpost/images/ :
  00-couverture.png        image de couverture (devpost/couverture.html)
  01-verdict-rouge.png     page web : faux service client -> 🔴 et la question à poser
  02-verdict-vert.png      page web : message normal -> 🟢
  03-signalement-alerte.png  simulateur du bot : signalement, alerte reçue par un abonné, STOP
  04-maquette-ussd.png     maquette du « coupe-circuit » : la pause avant le code secret (#43)
  05-carte.png             carte des signalements par commune

Règles (devpost/captures.md) : uniquement les exemples inventés de la page et de data/, jamais le
bandeau « Maquette » du mode ?maquette=1. Les verdicts viennent du vrai vérificateur : prendre
--verdicts sur un serveur qui a la clé d'IA (sinon le verdict affiche « Analyse simplifiée »).
Format 3:2, 1800 × 1200 px, pour toutes les images.
"""

from __future__ import annotations

import argparse
import html
import os
import re
import subprocess
import sys
import threading
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

RACINE = Path(__file__).resolve().parent.parent
SORTIE = RACINE / "devpost" / "images"
LARGEUR, HAUTEUR, ECHELLE = 1200, 800, 1.5     # 1800 × 1200 px

# Message inventé (exemple « Faux service client » de la page, data/ pour le reste).
MESSAGE = ("Bonjour, ici le service client Mobile Money. Votre compte sera bloqué aujourd'hui. "
           "Envoyez-nous votre code secret par retour de message. Urgent.")
# Scénario du simulateur (backend/README.md) : 1 s'abonne, 2 et 3 signalent, 1 reçoit l'alerte, STOP.
SCENARIO = ["alertes", "1", "/personne 2", MESSAGE, "1", "1",
            "/personne 3", MESSAGE, "1", "1", "/personne 1", "STOP"]


def page(navigateur):
    # Sans animation : sinon les bulles sont capturées en plein fondu.
    return navigateur.new_page(viewport={"width": LARGEUR, "height": HAUTEUR},
                               device_scale_factor=ECHELLE, reduced_motion="reduce")


def verdict(navigateur, url: str, exemple: str, fichier: str) -> None:
    p = page(navigateur)
    p.goto(url + "/#verifier", wait_until="networkidle")
    p.get_by_role("button", name=exemple).click()
    p.locator(".bulle.verdict").wait_for(timeout=30_000)
    p.wait_for_timeout(600)
    if p.locator(".degrade").count():
        print(f"  ⚠ {fichier} : verdict en mode dégradé (pas de clé d'IA sur {url})")
    p.locator("#verifier").scroll_into_view_if_needed()
    p.evaluate("document.getElementById('verifier').scrollIntoView()")
    p.screenshot(path=SORTIE / fichier)
    p.close()


def simulateur() -> str:
    """Rejoue le scénario dans le vrai simulateur, et note chaque saisie au moment où elle est tapée.

    Les saisies arrivent une par une, avec une pause, comme une vraie personne. L'alerte part dans un
    fil à part : elle s'affiche donc après l'invite suivante. On remet alors l'invite sous l'alerte,
    avec la saisie, comme le ferait un terminal."""
    python = RACINE / ".venv" / "bin" / "python"      # le back (FastAPI) est dans .venv
    python = str(python) if python.exists() else sys.executable
    # Sans tampon, comme dans un vrai terminal : sinon l'alerte n'apparaît qu'à la saisie suivante.
    env = {**os.environ, "PYTHONUNBUFFERED": "1"}
    proc = subprocess.Popen([python, "-m", "backend.simulateur"], cwd=RACINE, text=True, bufsize=1, env=env,
                            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    lu: list[str] = []
    lecteur = threading.Thread(target=lambda: lu.extend(iter(lambda: proc.stdout.read(1), "")), daemon=True)
    lecteur.start()
    texte, vu = "", 0          # transcription, et nombre de caractères déjà repris de `lu`

    def reprendre() -> None:
        nonlocal texte, vu
        nouveau = "".join(lu[vu:])
        vu += len(nouveau)
        texte += nouveau

    for saisie in SCENARIO:
        time.sleep(2)
        reprendre()
        invites = list(re.finditer(r"personne \w+ > ", texte))
        if invites:  # l'invite en attente, avec la saisie, en dernière ligne
            m = invites[-1]  # les invites déjà remplies finissent par une espace insécable : jamais reprises
            texte = texte[:m.start()] + texte[m.end():].lstrip("\n") + "\n" + m.group(0)[:-1] + "\u00a0" + saisie + "\n"
        proc.stdin.write(saisie + "\n")
        proc.stdin.flush()
    time.sleep(2)
    proc.stdin.close()
    proc.wait(timeout=30)
    lecteur.join(timeout=5)
    reprendre()
    sortie = texte.replace("\u00a0", " ")
    # On garde la fin : la personne 3 signale, la personne 1 reçoit l'alerte puis écrit STOP.
    debut = sortie.rfind("personne 3 > 1\n", 0, sortie.rfind("personne 3 > 1\n"))
    sortie = sortie[debut:].rstrip().removesuffix("personne 1 >").rstrip()
    return re.sub(r"\n{2,}", "\n", sortie)


def terminal(navigateur, texte: str, fichier: str) -> None:
    lignes = []
    for ligne in html.escape(texte).splitlines():
        if re.match(r"personne \w+ &gt; ", ligne):
            ligne = f'<b class="invite">{ligne}</b>'
        elif ligne.startswith("[sur le téléphone"):
            ligne = f'<span class="autre">{ligne}</span>'
        lignes.append(ligne)
    doc = f"""<!doctype html><meta charset="utf-8"><style>
      body {{ margin: 0; height: 100vh; display: grid; place-items: center; background: #0d4f3c;
             font-family: system-ui, sans-serif; }}
      .fenetre {{ width: 1080px; border-radius: 10px; overflow: hidden; background: #15211c;
                 box-shadow: 0 10px 40px rgba(0,0,0,.35); }}
      .barre {{ padding: 10px 16px; background: #26332d; color: #cfe3d7; font-size: 15px; }}
      .barre b {{ color: #f7cf3c; }}
      pre {{ margin: 0; padding: 14px 20px 18px; color: #e8efe9; white-space: pre-wrap;
            font: 14.5px/1.42 "DejaVu Sans Mono", "Noto Sans Mono", monospace; }}
      .invite {{ color: #8fcfab; }} .autre {{ color: #f7cf3c; font-weight: 700; }}
    </style><div class="fenetre"><div class="barre"><b>Simulateur du bot</b> · terminal ·
    même moteur, mêmes textes que Telegram et WhatsApp · messages inventés</div>
    <pre>{chr(10).join(lignes)}</pre></div>"""
    p = page(navigateur)
    p.set_content(doc)
    p.screenshot(path=SORTIE / fichier)
    p.close()


def section(navigateur, url: str, ancre: str, fichier: str, avant=None) -> None:
    p = page(navigateur)
    p.goto(f"{url}/#{ancre}", wait_until="networkidle")
    p.wait_for_timeout(500)
    if avant:
        avant(p)
    p.evaluate(f"document.getElementById('{ancre}').scrollIntoView()")
    p.wait_for_timeout(300)
    p.screenshot(path=SORTIE / fichier)
    p.close()


def jusqu_a_la_pause(p) -> None:
    for touche in ["*", "0", "0", "0", "#", "ok", "1", "ok", "ok"]:
        p.click(f'[data-touche="{touche}"]')
    assert "numéro inconnu" in p.inner_text("#ussd-texte")


def main() -> None:
    args = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    args.add_argument("--url", default="http://localhost:8000", help="page web pour la maquette et la carte")
    args.add_argument("--verdicts", help="serveur avec la clé d'IA pour les verdicts (défaut : --url)")
    args.add_argument("--chrome", help="chemin d'un Chromium déjà installé (facultatif)")
    a = args.parse_args()
    url, url_verdicts = a.url.rstrip("/"), (a.verdicts or a.url).rstrip("/")
    SORTIE.mkdir(parents=True, exist_ok=True)

    with sync_playwright() as pw:
        nav = pw.chromium.launch(executable_path=a.chrome) if a.chrome else pw.chromium.launch()
        p = page(nav)
        p.goto((RACINE / "devpost" / "couverture.html").as_uri())
        p.screenshot(path=SORTIE / "00-couverture.png")
        p.close()
        verdict(nav, url_verdicts, "Faux service client", "01-verdict-rouge.png")
        verdict(nav, url_verdicts, "Message normal", "02-verdict-vert.png")
        terminal(nav, simulateur(), "03-signalement-alerte.png")
        section(nav, url, "vision", "04-maquette-ussd.png", avant=jusqu_a_la_pause)
        section(nav, url, "carte", "05-carte.png")
        nav.close()
    for f in sorted(SORTIE.glob("*.png")):
        print(f"  {f.relative_to(RACINE)}")


if __name__ == "__main__":
    main()
