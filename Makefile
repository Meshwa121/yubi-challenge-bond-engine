IMAGE=yubi-bond-engine
.PHONY: run run-local test bench
run:            ## one command: build + run end-to-end in Docker
	docker build -t $(IMAGE) . && docker run --rm $(IMAGE)
run-local:      ## same pipeline without Docker (pip install -r requirements.txt first)
	PYTHONPATH=src python -m pytest -q && PYTHONPATH=src python -m bondengine.cli --input data/sample_bonds.json --output out/results.json && PYTHONPATH=src python benchmarks/bench.py --quick
test:
	PYTHONPATH=src python -m pytest -q
bench:
	PYTHONPATH=src python benchmarks/bench.py
