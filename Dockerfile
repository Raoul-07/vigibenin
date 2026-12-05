# Image du back + page web (#18). La base SQLite est dans /donnees : monter un volume
# pour garder les signalements et abonnements entre deux déploiements.
FROM python:3.12-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY ia ia
COPY data data
COPY contenu contenu
COPY web web
COPY backend backend
# Audios fongbé (#17), s'ils existent.
COPY audio audio

ENV VIGI_BASE=/donnees/vigibenin.db \
    VIGI_DERRIERE_PROXY=1 \
    PORT=8000 \
    PYTHONUNBUFFERED=1
RUN useradd --create-home vigi && mkdir -p /donnees && chown vigi /donnees
USER vigi
EXPOSE 8000
CMD ["python", "-m", "backend"]
