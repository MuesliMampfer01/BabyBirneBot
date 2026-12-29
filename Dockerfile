FROM python:3.10-slim

RUN groupadd --gid 10001 botuser \
    && useradd --uid 10001 --gid 10001 --create-home --shell /usr/sbin/nologin botuser \
    && mkdir -p /app/data \
    && chown -R botuser:botuser /app

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY --chown=botuser:botuser . .

USER 10001:10001

CMD ["python", "-u", "Main.py"]
