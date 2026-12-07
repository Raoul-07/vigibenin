"""Signalements anonymes (#13) et abonnements aux alertes (#14), dans SQLite.

Ce qui est gardé, et rien d'autre (règles 2 et 3 du README, PR #27) :

- signalements      catégorie, commune, heure (arrondie à l'heure). Ni message, ni numéro.
- doublons          empreinte salée (utilisateur + catégorie + commune), effacée après 24 h :
                    elle empêche une même personne de compter deux fois.
- abonnements       numéro CHIFFRÉ (Fernet, clé dans .env), seulement pour envoyer les
                    alertes ; empreinte salée pour le retrouver ; commune ; canal.
                    STOP efface la ligne.
- alertes_envoyees  commune, catégorie, heure : pour ne pas renvoyer la même alerte.

Le numéro n'est jamais écrit en clair, ni ici ni dans les journaux.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import sqlite3
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path

from cryptography.fernet import Fernet

SCHEMA = """
CREATE TABLE IF NOT EXISTS signalements (
    id INTEGER PRIMARY KEY,
    categorie TEXT NOT NULL,
    commune TEXT NOT NULL,
    heure TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS signalements_commune ON signalements (commune, categorie, heure);
CREATE TABLE IF NOT EXISTS doublons (
    empreinte TEXT PRIMARY KEY,
    expire TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS abonnements (
    empreinte TEXT PRIMARY KEY,
    canal TEXT NOT NULL,
    numero_chiffre TEXT NOT NULL,
    commune TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS abonnements_commune ON abonnements (commune);
CREATE TABLE IF NOT EXISTS alertes_envoyees (
    commune TEXT NOT NULL,
    categorie TEXT NOT NULL,
    heure TEXT NOT NULL
);
"""


def fernet(cle: str) -> Fernet:
    """Clé Fernet (python3 -m backend.cles), ou n'importe quel secret long dont on dérive
    une clé Fernet (cas des valeurs générées par l'hébergeur)."""
    try:
        return Fernet(cle.encode())
    except ValueError:
        if len(cle) < 32:
            raise ValueError("VIGI_CLE_CHIFFREMENT trop courte") from None
        return Fernet(base64.urlsafe_b64encode(hashlib.sha256(cle.encode()).digest()))


def maintenant() -> datetime:
    return datetime.now(timezone.utc)


def _heure(t: datetime) -> str:
    """Heure arrondie : on n'a pas besoin de plus précis pour une fenêtre de 24 h."""
    return t.replace(minute=0, second=0, microsecond=0).isoformat()


class Donnees:
    def __init__(self, chemin: Path | str, sel: str, cle_chiffrement: str):
        if len(sel) < 16:
            raise ValueError("VIGI_SEL manquant ou trop court")
        self._sel = sel.encode()
        self._fernet = fernet(cle_chiffrement)
        if str(chemin) != ":memory:":
            Path(chemin).parent.mkdir(parents=True, exist_ok=True)
        self._db = sqlite3.connect(str(chemin), check_same_thread=False, isolation_level=None)
        self._verrou = threading.Lock()
        with self._verrou:
            self._db.executescript(SCHEMA)

    # ---------- Empreintes et chiffrement ----------

    def empreinte(self, *parties: str) -> str:
        return hmac.new(self._sel, "\x1f".join(parties).encode(), hashlib.sha256).hexdigest()

    def _chiffrer(self, numero: str) -> str:
        return self._fernet.encrypt(numero.encode()).decode()

    def _dechiffrer(self, jeton: str) -> str:
        return self._fernet.decrypt(jeton.encode()).decode()

    # ---------- Signalements (#13) ----------

    def signaler(self, canal: str, utilisateur: str, categorie: str, commune: str,
                 quand: datetime | None = None) -> bool:
        """Enregistre un signalement. Renvoie False si cette personne l'a déjà fait dans les 24 h."""
        quand = quand or maintenant()
        jour_suivant = (quand + timedelta(hours=24)).isoformat()
        cle = self.empreinte("signalement", canal, utilisateur, categorie, commune)
        with self._verrou:
            self._db.execute("DELETE FROM doublons WHERE expire <= ?", (quand.isoformat(),))
            try:
                self._db.execute("BEGIN")
                self._db.execute("INSERT INTO doublons VALUES (?, ?)", (cle, jour_suivant))
                self._db.execute("INSERT INTO signalements (categorie, commune, heure) VALUES (?, ?, ?)",
                                 (categorie, commune, _heure(quand)))
                self._db.execute("COMMIT")
            except sqlite3.IntegrityError:
                self._db.execute("ROLLBACK")
                return False
        return True

    def compter(self, commune: str, categorie: str, heures: int, quand: datetime | None = None) -> int:
        depuis = _heure((quand or maintenant()) - timedelta(hours=heures))
        with self._verrou:
            (n,) = self._db.execute(
                "SELECT COUNT(*) FROM signalements WHERE commune = ? AND categorie = ? AND heure >= ?",
                (commune, categorie, depuis)).fetchone()
        return n

    def resume(self, jours: int = 7, quand: datetime | None = None) -> dict:
        """Signalements par commune et par catégorie : format de web/donnees-demo.json (#15)."""
        depuis = _heure((quand or maintenant()) - timedelta(days=jours))
        with self._verrou:
            lignes = self._db.execute(
                "SELECT commune, categorie, COUNT(*) FROM signalements WHERE heure >= ? "
                "GROUP BY commune, categorie", (depuis,)).fetchall()
        par_commune: dict[str, dict[str, int]] = {}
        for commune, categorie, n in lignes:
            par_commune.setdefault(commune, {})[categorie] = n
        communes = sorted(par_commune.items(), key=lambda kv: -sum(kv[1].values()))
        return {"periode_jours": jours, "communes": [{"id": c, "signalements": s} for c, s in communes]}

    # ---------- Abonnements (#14) ----------

    def abonner(self, canal: str, utilisateur: str, commune: str) -> None:
        """Un abonnement par personne : se réabonner change la commune."""
        with self._verrou:
            self._db.execute(
                "INSERT INTO abonnements VALUES (?, ?, ?, ?) ON CONFLICT (empreinte) DO UPDATE "
                "SET commune = excluded.commune, numero_chiffre = excluded.numero_chiffre",
                (self.empreinte("abonnement", canal, utilisateur), canal, self._chiffrer(utilisateur), commune))

    def desabonner(self, canal: str, utilisateur: str) -> bool:
        """STOP : efface le numéro chiffré. Renvoie False si la personne n'était pas abonnée."""
        with self._verrou:
            c = self._db.execute("DELETE FROM abonnements WHERE empreinte = ?",
                                 (self.empreinte("abonnement", canal, utilisateur),))
        return c.rowcount > 0

    def abonnes(self, commune: str) -> list[tuple[str, str]]:
        """(canal, numéro en clair) des abonnés d'une commune, seulement pour envoyer l'alerte."""
        with self._verrou:
            lignes = self._db.execute(
                "SELECT canal, numero_chiffre FROM abonnements WHERE commune = ?", (commune,)).fetchall()
        return [(canal, self._dechiffrer(n)) for canal, n in lignes]

    # ---------- Alertes (#14) ----------

    def alerte_a_envoyer(self, commune: str, categorie: str, seuil: int, heures: int,
                         quand: datetime | None = None) -> bool:
        """Vrai (et noté) si le seuil est atteint et qu'aucune alerte identique n'est partie dans la fenêtre."""
        quand = quand or maintenant()
        if self.compter(commune, categorie, heures, quand) < seuil:
            return False
        depuis = (quand - timedelta(hours=heures)).isoformat()
        with self._verrou:
            deja = self._db.execute(
                "SELECT 1 FROM alertes_envoyees WHERE commune = ? AND categorie = ? AND heure > ?",
                (commune, categorie, depuis)).fetchone()
            if deja:
                return False
            self._db.execute("INSERT INTO alertes_envoyees VALUES (?, ?, ?)",
                             (commune, categorie, quand.isoformat()))
        return True
