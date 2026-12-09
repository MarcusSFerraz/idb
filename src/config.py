"""
Leitura e escrita do arquivo .env de configuração.
"""
import os
from pathlib import Path
from dotenv import dotenv_values, set_key

from src.paths import APP_DIR

_ENV_PATH = APP_DIR / ".env"

# Garante que o arquivo exista (primeira execução em máquina nova)
if not _ENV_PATH.exists():
    _ENV_PATH.touch()


def load() -> dict:
    """Retorna todas as variáveis do .env como dicionário."""
    return dotenv_values(_ENV_PATH)


def get(key: str, default: str = "") -> str:
    return load().get(key, default) or default


def save(key: str, value: str) -> None:
    """Persiste uma chave no .env (cria o arquivo se não existir)."""
    _ENV_PATH.touch(exist_ok=True)
    set_key(str(_ENV_PATH), key, value)


def save_all(values: dict) -> None:
    """Persiste múltiplos pares chave/valor no .env."""
    for k, v in values.items():
        save(k, v)


# Atalhos para as variáveis usadas no projeto
def pg_user() -> str:     return get("PG_USER", "postgres")
def pg_password() -> str: return get("PG_PASSWORD", "")
def ssh_host() -> str:    return get("SSH_HOST", "")
def ssh_user() -> str:    return get("SSH_USER", "")
def ssh_pass() -> str:    return get("SSH_PASS", "")
def plink_path() -> str:  return get("PLINK_PATH", "plink")
def pscp_path() -> str:   return get("PSCP_PATH", "pscp")
def standalone_gfsis() -> str:    return get("STANDALONE_GFSIS_WIN", "")
def standalone_controle() -> str: return get("STANDALONE_CONTROLE_WIN", "")
def gfsis_dir() -> str:    return get("GFSIS_DIR", "")
def controle_dir() -> str: return get("CONTROLE_DIR", "")
def homolog_gfsis() -> str:    return get("HOMOLOG_FILE_GFSIS", "")
def homolog_controle() -> str: return get("HOMOLOG_FILE_CONTROLE", "")
def excel_path() -> str:   return get("EXCEL_PATH", "")
def theme() -> str:        return get("THEME", "dark")


KNOWN_KEYS = [
    ("PG_USER",                 "Usuário PostgreSQL"),
    ("PG_PASSWORD",             "Senha PostgreSQL"),
    ("SSH_HOST",                "Host SSH (servidor de backups)"),
    ("SSH_USER",                "Usuário SSH"),
    ("SSH_PASS",                "Senha SSH"),
    ("PLINK_PATH",              "Caminho do plink.exe (PuTTY)"),
    ("PSCP_PATH",               "Caminho do pscp.exe (PuTTY)"),
    ("STANDALONE_GFSIS_WIN",    "standalone.xml — GFSIS (formato Windows)"),
    ("STANDALONE_CONTROLE_WIN", "standalone.xml — Controle (formato Windows)"),
    ("GFSIS_DIR",               "Diretório raiz GFSIS (formato Git Bash)"),
    ("CONTROLE_DIR",            "Diretório raiz Controle (formato Git Bash)"),
    ("HOMOLOG_FILE_GFSIS",      "Arquivo de homologação GFSIS"),
    ("HOMOLOG_FILE_CONTROLE",   "Arquivo de homologação Controle"),
    ("EXCEL_PATH",              "Planilha de alocação (formato Windows)"),
]
