PY := .venv/bin/python

.PHONY: pipeline pipeline-full clean-outputs
# Stage 1 only: cleaning waterfall + base dashboard aggregates.
pipeline:
	$(PY) scripts/run_pipeline.py

# Complete safe re-run: every stage that refreshes metrics, dashboard
# extras, charts and PDFs, in dependency order. This is the documented
# re-run; `make pipeline` alone does not refresh margin/experiment/bonus.
pipeline-full:
	$(PY) scripts/run_pipeline.py
	$(PY) -m zippto.answers
	$(PY) -m zippto.margin
	$(PY) -m zippto.experiment
	$(PY) -m zippto.bonus
	$(PY) scripts/finalise.py
	$(PY) scripts/export_dashboard_extras.py
	$(PY) scripts/build_report_pdf.py

# Remove generated row-level outputs (aggregates in outputs/ are kept).
clean-outputs:
	rm -f outputs/cleaned_orders.parquet outputs/refunds.parquet
