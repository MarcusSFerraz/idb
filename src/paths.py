"""
Resolve o diretório raiz da aplicação em modo frozen (PyInstaller EXE)
e em desenvolvimento (python -m src).

  Frozen  → diretório que contém o idb.exe  (dados persistem ao lado do EXE)
  Dev     → raiz do repositório git          (pai de src/)
"""
import sys
from pathlib import Path

if getattr(sys, "frozen", False):
    APP_DIR = Path(sys.executable).parent
else:
    APP_DIR = Path(__file__).parent.parent
