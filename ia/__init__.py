"""IA de VigiBénin : classification des messages suspects (#7)."""

from .classifieur import analyser
from .fournisseurs import FournisseurIndisponible

__all__ = ["analyser", "FournisseurIndisponible"]
