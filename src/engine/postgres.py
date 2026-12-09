"""
Operações PostgreSQL via subprocess (psql, createdb, dropdb, pg_restore).

Nota: no Windows com Git Bash, 'psql' é aliasado para 'winpty psql.exe'.
      Aqui chamamos o binário diretamente via subprocess, sem shell,
      o que contorna esse alias automaticamente.
"""
import gzip
import os
import shutil
import subprocess
from pathlib import Path
from typing import Callable

from src import config


class PostgresError(Exception):
    pass


def _env() -> dict:
    """Variáveis de ambiente para autenticação sem prompt de senha."""
    e = os.environ.copy()
    e["PGPASSWORD"] = config.pg_password()
    return e


def _run(
    cmd: list[str],
    log: Callable[[str], None] | None = None,
    input_text: str | None = None,
) -> tuple[int, str]:
    proc = subprocess.Popen(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        stdin=subprocess.PIPE if input_text else None,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=_env(),
        creationflags=subprocess.CREATE_NO_WINDOW,
    )
    if input_text:
        stdout, _ = proc.communicate(input_text)
        lines = stdout.splitlines()
        if log:
            for line in lines:
                log(line)
    else:
        lines = []
        for line in proc.stdout:
            line = line.rstrip("\n")
            lines.append(line)
            if log:
                log(line)
        proc.wait()

    return proc.returncode, "\n".join(lines)


def _user() -> str:
    return config.pg_user()


# ── Consultas ─────────────────────────────────────────────────────────────────

def db_exists(dbname: str) -> bool:
    """Retorna True se o banco existir no servidor PostgreSQL local."""
    cmd = [
        "psql", "-U", _user(), "-tA",
        "-c", f"SELECT 1 FROM pg_database WHERE datname='{dbname}'",
    ]
    _, saida = _run(cmd)
    return saida.strip() == "1"


# ── Criação / deleção ─────────────────────────────────────────────────────────

def terminate_connections(dbname: str, log: Callable[[str], None] | None = None):
    """Encerra conexões ativas no banco antes de dropar."""
    sql = (
        f"SELECT pg_terminate_backend(pid) FROM pg_stat_activity "
        f"WHERE datname='{dbname}' AND pid <> pg_backend_pid();"
    )
    _run(["psql", "-U", _user(), "-c", sql], log=log)


def drop_db(dbname: str, log: Callable[[str], None] | None = None):
    terminate_connections(dbname, log=log)
    if log:
        log(f"Excluindo banco '{dbname}'...")
    exit_code, saida = _run(["dropdb", "-U", _user(), dbname], log=log)
    if exit_code != 0:
        raise PostgresError(f"Falha ao excluir o banco '{dbname}'.\n{saida}")


def create_db(dbname: str, log: Callable[[str], None] | None = None):
    if log:
        log(f"Criando banco '{dbname}'...")
    exit_code, saida = _run(["createdb", "-U", _user(), dbname], log=log)
    # exit_code != 0 pode acontecer se o banco já existir — não é fatal
    if exit_code != 0 and "already exists" not in saida:
        if log:
            log(f"Aviso ao criar banco: {saida}")


# ── Restore ───────────────────────────────────────────────────────────────────

def _descomprimir_gz(arquivo: Path, log: Callable[[str], None] | None = None) -> Path:
    """Descomprime um .gz e retorna o Path do arquivo resultante."""
    destino = arquivo.parent / arquivo.stem  # remove .gz
    if log:
        log(f"Descomprimindo {arquivo.name}...")
    with gzip.open(arquivo, "rb") as f_in, open(destino, "wb") as f_out:
        shutil.copyfileobj(f_in, f_out)
    if log:
        log(f"Descomprimido: {destino.name}")
    return destino


def restore_db(
    dbname: str,
    arquivo: Path,
    log: Callable[[str], None] | None = None,
    log_sql: Callable[[str], None] | None = None,
):
    """
    Restaura um banco a partir de arquivo local.
    Suporta .dump / sem extensão (pg_restore), .sql (psql -f) e .gz (descomprime antes).
    """
    if arquivo.suffix == ".gz":
        arquivo = _descomprimir_gz(arquivo, log=log)

    tipo = "SQL" if arquivo.suffix == ".sql" else "dump"
    if log:
        log(f"Restaurando {tipo}: {arquivo.name}")
    if log_sql:
        tamanho_mb = arquivo.stat().st_size / 1_048_576
        log_sql(
            f"-- Restaurando {tipo}: {arquivo.name}\n"
            f"-- Tamanho: {tamanho_mb:.1f} MB\n"
            f"-- Banco destino: {dbname}\n"
        )

    if arquivo.suffix == ".sql":
        cmd = ["psql", "-U", _user(), "-d", dbname, "-f", str(arquivo)]
    else:
        cmd = [
            "pg_restore", "--clean", "--if-exists",
            "-U", _user(), "-d", dbname, str(arquivo),
        ]

    exit_code, saida = _run(cmd, log=log)
    if exit_code != 0:
        raise PostgresError(f"Falha ao restaurar '{arquivo.name}' em '{dbname}'.\n{saida}")


def run_sql_file(
    dbname: str,
    arquivo: Path,
    log: Callable[[str], None] | None = None,
    log_sql: Callable[[str], None] | None = None,
    stop_on_error: bool = True,
) -> bool:
    """
    Executa um arquivo .sql no banco.
    Se log_sql fornecido, envia o conteúdo do arquivo para esse callback antes de executar.
    Retorna True em sucesso, False em falha (ou levanta PostgresError se stop_on_error).
    """
    if log_sql:
        try:
            log_sql(arquivo.read_text(encoding="utf-8", errors="replace"))
        except Exception:
            pass
    if log:
        log(f"Executando: {arquivo.name}")

    cmd = ["psql", "-U", _user(), "-d", dbname, "-f", str(arquivo)]
    if stop_on_error:
        cmd += ["--set", "ON_ERROR_STOP=1"]

    exit_code, saida = _run(cmd, log=log)
    if exit_code != 0:
        if stop_on_error:
            raise PostgresError(f"Falha em '{arquivo.name}'.\n{saida}")
        return False
    return True


def run_sql(
    dbname: str,
    sql: str,
    log: Callable[[str], None] | None = None,
    log_sql: Callable[[str], None] | None = None,
) -> str:
    """Executa SQL inline e retorna stdout."""
    if log_sql:
        log_sql(sql)
    cmd = ["psql", "-U", _user(), "-tA", "-d", dbname, "-c", sql]
    exit_code, saida = _run(cmd, log=log)
    if exit_code != 0:
        raise PostgresError(f"Falha ao executar SQL: {sql}\n{saida}")
    return saida.strip()


# ── Fluxo completo: dropar + criar + restaurar ────────────────────────────────

def recriar_banco(
    dbname: str,
    arquivo_backup: Path,
    arquivo_update: Path | None = None,
    log: Callable[[str], None] | None = None,
    log_sql: Callable[[str], None] | None = None,
):
    """
    Recria o banco do zero:
      1. Drop (se existir)
      2. Create
      3. Restore do backup
      4. Aplica arquivo de atualização/homologação (opcional)
    """
    if db_exists(dbname):
        drop_db(dbname, log=log)

    create_db(dbname, log=log)
    restore_db(dbname, arquivo_backup, log=log, log_sql=log_sql)

    if arquivo_update and arquivo_update.exists():
        if log:
            log(f"Rodando atualização: {arquivo_update.name}")
        run_sql_file(dbname, arquivo_update, log=log, log_sql=log_sql, stop_on_error=True)

    if log_sql:
        log_sql("\n--- Processamento do arquivo finalizado com sucesso\n")
    if log:
        log("--- Processamento do arquivo finalizado com sucesso")


def encontrar_backup_local(pasta: Path, prefixo: str, sistema: int) -> Path | None:
    """
    Busca o arquivo de backup mais recente na pasta local.
    Sistema 2 (controle) aceita arquivos sem extensão e faz fallback sem data.
    """
    for ext in (".dump", ".sql", ".gz"):
        candidatos = sorted(pasta.glob(f"{prefixo}*{ext}"))
        if candidatos:
            return candidatos[0]

    if sistema == 2:
        # arquivo sem extensão (dump custom colocado manualmente)
        for f in sorted(pasta.iterdir()):
            if f.name.startswith(prefixo) and f.suffix not in (".dump", ".sql", ".gz"):
                return f

    return None
