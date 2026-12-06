"""IA de VigiBénin : classification des messages suspects (#7), analyse des liens (#10)
et garde-fous contre l'injection de prompt (#11)."""

from .classifieur import analyser, verifications
from .fournisseurs import FournisseurIndisponible
from .liens import analyser_liens

__all__ = ["analyser", "verifications", "analyser_liens", "FournisseurIndisponible"]
