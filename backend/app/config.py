from pathlib import Path

# app/config.py → parents[0]=app, [1]=backend, [2]=DataMiner
STORAGE_DIR = Path(__file__).resolve().parents[2] / "storage" / "documents"
STORAGE_DIR.mkdir(parents=True, exist_ok=True)
