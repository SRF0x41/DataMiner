from pathlib import Path

# app/config.py → parents[0]=app, [1]=backend, [2]=DataMiner
STORAGE_DIR = Path(__file__).resolve().parents[2] / "storage" / "documents"
STORAGE_DIR.mkdir(parents=True, exist_ok=True)

# Files produced by analysis runs (e.g. the search index). Created on demand by
# the code that writes there, so deleting the folder never breaks anything.
ANALYSIS_DIR = STORAGE_DIR.parent / "analysis"
