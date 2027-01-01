FROM python:3.11-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PORT=8000
WORKDIR /app
COPY requirements*.txt ./
RUN pip install --no-cache-dir -r requirements-pg.txt && useradd --uid 10001 --create-home market
COPY *.py *.sql *.html *.js *.css ./
RUN mkdir var && chown market:market var
USER market
EXPOSE 8000
HEALTHCHECK --interval=20s --timeout=5s --retries=3 CMD python -c "import os,urllib.request;urllib.request.urlopen('http://127.0.0.1:'+os.environ['PORT']+'/ready',timeout=4)"
CMD ["sh", "-c", "exec python -m uvicorn server:app --host 0.0.0.0 --port ${PORT} --workers 1"]
