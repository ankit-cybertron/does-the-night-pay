PY := .venv/bin/python

.PHONY: pipeline clean-outputs
pipeline:
	$(PY) scripts/run_pipeline.py

# Remove generated row-level outputs (aggregates in outputs/ are kept).
clean-outputs:
	rm -f outputs/cleaned_orders.parquet outputs/refunds.parquet
