"""
SQLite — schema, inicialização e helpers de acesso.

Substitui:
  - data/last-db.txt
  - data/migrations/*/database-version.txt
  - data/planilha-banco-cache.txt
"""
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from src.paths import APP_DIR

_DB_PATH = APP_DIR / "data" / "idb.db"

_SCHEMA = """
CREATE TABLE IF NOT EXISTS estado (
    chave TEXT PRIMARY KEY,
    valor TEXT
);

CREATE TABLE IF NOT EXISTS versoes_banco (
    banco           TEXT NOT NULL,
    sistema         TEXT NOT NULL CHECK(sistema IN ('gfsis', 'controle')),
    ultima_migracao TEXT,
    atualizado_em   TEXT,
    PRIMARY KEY (banco, sistema)
);

CREATE TABLE IF NOT EXISTS cache_planilha (
    instancia TEXT NOT NULL,
    banco     TEXT NOT NULL,
    sistema   TEXT NOT NULL,
    gerado_em TEXT
);

CREATE INDEX IF NOT EXISTS idx_cache_instancia ON cache_planilha(instancia);

CREATE TABLE IF NOT EXISTS jobs (
    id            TEXT PRIMARY KEY,
    nome          TEXT NOT NULL,
    ativo         INTEGER DEFAULT 1,
    sistemas      TEXT NOT NULL,
    modalidades   TEXT NOT NULL,
    periodicidade TEXT NOT NULL,
    dia_semana    INTEGER,
    hora          INTEGER NOT NULL,
    minuto        INTEGER NOT NULL,
    bancos_modo   TEXT NOT NULL,
    bancos_lista  TEXT,
    criado_em     TEXT,
    atualizado_em TEXT
);
"""


@contextmanager
def _conn():
    _DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(_DB_PATH)
    con.row_factory = sqlite3.Row
    try:
        yield con
        con.commit()
    finally:
        con.close()


def init():
    """Cria tabelas se não existirem e executa migração one-shot dos .txt."""
    with _conn() as con:
        con.executescript(_SCHEMA)
    _migrate_from_txt()


# ── estado (last-db) ──────────────────────────────────────────────────────────

def get_estado(chave: str, default: str = "") -> str:
    with _conn() as con:
        row = con.execute("SELECT valor FROM estado WHERE chave=?", (chave,)).fetchone()
    return row["valor"] if row else default


def set_estado(chave: str, valor: str) -> None:
    with _conn() as con:
        con.execute(
            "INSERT INTO estado(chave,valor) VALUES(?,?) ON CONFLICT(chave) DO UPDATE SET valor=excluded.valor",
            (chave, valor),
        )


def get_last_db() -> str:
    return get_estado("last_db", "")


def set_last_db(banco: str) -> None:
    set_estado("last_db", banco)


# ── versoes_banco (database-version) ─────────────────────────────────────────

def get_versao(banco: str, sistema: str) -> str:
    """Retorna a última migração aplicada (YYYYMMDD) ou string vazia."""
    with _conn() as con:
        row = con.execute(
            "SELECT ultima_migracao FROM versoes_banco WHERE banco=? AND sistema=?",
            (banco, sistema),
        ).fetchone()
    return row["ultima_migracao"] if row else ""


def set_versao(banco: str, sistema: str, data_num: str) -> None:
    """Registra a última migração aplicada (YYYYMMDD)."""
    now = datetime.now(timezone.utc).isoformat()
    with _conn() as con:
        con.execute(
            """INSERT INTO versoes_banco(banco, sistema, ultima_migracao, atualizado_em)
               VALUES(?,?,?,?)
               ON CONFLICT(banco, sistema) DO UPDATE SET
                 ultima_migracao=excluded.ultima_migracao,
                 atualizado_em=excluded.atualizado_em""",
            (banco, sistema, data_num, now),
        )


def listar_bancos_com_versao(sistema: str) -> list[dict]:
    """Retorna todos os bancos registrados para um sistema."""
    with _conn() as con:
        rows = con.execute(
            "SELECT banco, ultima_migracao, atualizado_em FROM versoes_banco WHERE sistema=? ORDER BY banco",
            (sistema,),
        ).fetchall()
    return [dict(r) for r in rows]


# ── cache_planilha ────────────────────────────────────────────────────────────

def get_cache_planilha(query: str = "") -> list[dict]:
    """Retorna entradas do cache, opcionalmente filtrando por instância ou banco."""
    with _conn() as con:
        if query:
            like = f"%{query}%"
            rows = con.execute(
                "SELECT instancia, banco, sistema FROM cache_planilha WHERE instancia LIKE ? OR banco LIKE ? ORDER BY instancia",
                (like, like),
            ).fetchall()
        else:
            rows = con.execute(
                "SELECT instancia, banco, sistema FROM cache_planilha ORDER BY instancia"
            ).fetchall()
    return [dict(r) for r in rows]


def rebuild_cache_planilha(entradas: list[dict]) -> None:
    """Substitui todo o cache da planilha. entradas: lista de {instancia, banco, sistema}."""
    now = datetime.now(timezone.utc).isoformat()
    with _conn() as con:
        con.execute("DELETE FROM cache_planilha")
        con.executemany(
            "INSERT INTO cache_planilha(instancia, banco, sistema, gerado_em) VALUES(:instancia,:banco,:sistema,:gerado_em)",
            [{**e, "gerado_em": now} for e in entradas],
        )


def cache_planilha_count() -> int:
    with _conn() as con:
        return con.execute("SELECT COUNT(*) FROM cache_planilha").fetchone()[0]


# ── jobs configuráveis ───────────────────────────────────────────────────────

def criar_job(
    id: str,
    nome: str,
    sistemas: str,
    modalidades: str,
    periodicidade: str,
    hora: int,
    minuto: int,
    bancos_modo: str,
    ativo: int = 1,
    dia_semana: int | None = None,
    bancos_lista: str | None = None,
) -> None:
    now = datetime.now(timezone.utc).isoformat()
    with _conn() as con:
        con.execute(
            """INSERT INTO jobs(id,nome,ativo,sistemas,modalidades,periodicidade,dia_semana,
               hora,minuto,bancos_modo,bancos_lista,criado_em,atualizado_em)
               VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (id, nome, ativo, sistemas, modalidades, periodicidade, dia_semana,
             hora, minuto, bancos_modo, bancos_lista, now, now),
        )


def get_job(job_id: str) -> dict | None:
    with _conn() as con:
        row = con.execute("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchone()
    return dict(row) if row else None


def listar_jobs() -> list[dict]:
    with _conn() as con:
        rows = con.execute(
            "SELECT * FROM jobs ORDER BY criado_em DESC"
        ).fetchall()
    return [dict(r) for r in rows]


def atualizar_job(job_id: str, **campos) -> None:
    if not campos:
        return
    now = datetime.now(timezone.utc).isoformat()
    campos["atualizado_em"] = now
    sets = ", ".join(f"{k}=?" for k in campos)
    vals = list(campos.values()) + [job_id]
    with _conn() as con:
        con.execute(f"UPDATE jobs SET {sets} WHERE id=?", vals)


def deletar_job(job_id: str) -> None:
    with _conn() as con:
        con.execute("DELETE FROM jobs WHERE id=?", (job_id,))


# ── migração one-shot dos arquivos .txt legados ───────────────────────────────

def _migrate_from_txt():
    base = APP_DIR / "data"

    # last-db.txt → estado
    last_db_file = base / "last-db.txt"
    if last_db_file.exists() and not get_last_db():
        valor = last_db_file.read_text(encoding="utf-8").strip()
        if valor:
            set_last_db(valor)

    # database-version.txt → versoes_banco
    for sistema in ("gfsis", "controle"):
        ver_file = base / "proximaversao" / sistema / "database-version.txt"
        if not ver_file.exists():
            continue
        for linha in ver_file.read_text(encoding="utf-8").splitlines():
            linha = linha.strip()
            if "=" not in linha:
                continue
            banco, data = linha.split("=", 1)
            banco, data = banco.strip(), data.strip()
            if banco and data and not get_versao(banco, sistema):
                set_versao(banco, sistema, data)
