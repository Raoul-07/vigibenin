"""Essai du classifieur : python3 -m ia "texte du message" (fournisseur choisi par VIGI_*)."""

import json
import sys

from . import FournisseurIndisponible, analyser

if len(sys.argv) != 2:
    sys.exit('Usage : python3 -m ia "texte du message"')
try:
    print(json.dumps(analyser(sys.argv[1]), ensure_ascii=False, indent=2))
except FournisseurIndisponible as e:
    sys.exit(f"LLM indisponible : {e}")
