FROM python:3.12-slim

WORKDIR /app
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PYTHONUTF8=1

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

RUN groupadd --system bot && useradd --system --gid bot --home-dir /app bot
COPY --chown=bot:bot main.py main_vk.py ./
COPY --chown=bot:bot database/ database/
COPY --chown=bot:bot handlers/ handlers/
COPY --chown=bot:bot forms/ forms/
COPY --chown=bot:bot utils/ utils/
COPY --chown=bot:bot vk_bot/ vk_bot/
COPY --chown=bot:bot scripts/ scripts/
COPY --chown=bot:bot data/ data/
COPY --chown=bot:bot tests/ tests/
COPY --chown=bot:bot files/ files/
USER bot
CMD ["python", "main.py"]