"""Génère un sel et une clé de chiffrement à coller dans .env :  python3 -m backend.cles"""

import secrets

from cryptography.fernet import Fernet

print(f"VIGI_SEL={secrets.token_urlsafe(32)}")
print(f"VIGI_CLE_CHIFFREMENT={Fernet.generate_key().decode()}")
print(f"WA_JETON_VERIFICATION={secrets.token_urlsafe(24)}")
print(f"TG_SECRET={secrets.token_urlsafe(24)}")
