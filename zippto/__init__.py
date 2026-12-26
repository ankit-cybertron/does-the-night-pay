"""Zippto Night Owl analysis package.

Flat package at the repo root (not src/) on purpose: the Streamlit app
imports ``zippto.config`` etc. directly, and a src/ layout is a classic
Streamlit Cloud import trap.

Module map (one owner per file, see docs/architecture.md):
    config      -- definitions.yaml loaded once; paths, constants, helpers
    cleaning    -- raw -> cleaned delivered orders + linked refunds
    margin      -- contribution margin, dual track, store-night grid
    experiment  -- free-delivery ITT readout
    answers     -- pandas implementation of the 12 questions
    bonus       -- halo / forecast / chat support analyses
    charts      -- shared chart style
    pipeline    -- end-to-end run producing outputs/

This __init__ stays empty of imports so ``import zippto`` is always cheap
and cannot fail because of a downstream module; import submodules
explicitly, e.g. ``from zippto import config``.
"""

__all__: list[str] = []
