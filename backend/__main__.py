"""Lance le serveur :  python3 -m backend   (port : variable PORT, défaut 8000)."""

import logging
import os

import uvicorn

from .app import creer_app

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
# Pas de journal d'accès : il contiendrait l'IP des visiteurs, dont on n'a pas besoin.
uvicorn.run(creer_app(), host=os.environ.get("HOTE", "0.0.0.0"), port=int(os.environ.get("PORT", "8000")),
            access_log=False, proxy_headers=False)
