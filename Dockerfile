FROM python:3.12.7-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PYTHONPATH=/app/src
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
# End-to-end demo: tests -> price sample term sheets -> quick benchmark (well under 3 min)
CMD ["sh", "-c", "python -m pytest -q && python -m bondengine.cli --input data/sample_bonds.json --output out/results.json && python benchmarks/bench.py --quick"]
