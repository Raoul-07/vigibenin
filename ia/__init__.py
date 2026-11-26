"""IA de VigiBénin : classification des messages suspects (#7) et analyse des liens (#10)."""

from .classifieur import analyser
from .fournisseurs import FournisseurIndisponible
from .liens import analyser_liens

__all__ = ["analyser", "analyser_liens", "FournisseurIndisponible"]
