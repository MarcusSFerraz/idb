"""
Operações SSH/SFTP via PuTTY (plink + pscp).

O servidor aceita apenas SFTP para listagem de arquivos — comandos
shell arbitrários (ls via plink) são rejeitados pelo shell restrito.
Para executar o comando 'getbackup', usa plink com -batch.
"""
import subprocess
from pathlib import Path
from typing import Callable

from src import config


class SSHError(Exception):
    pass


class SSHKeyChangedError(SSHError):
    """Levantado quando a chave do host foi alterada (host key mismatch)."""
    pass


def _plink() -> str:
    return config.plink_path()


def _pscp() -> str:
    return config.pscp_path()


def _creds() -> tuple[str, str, str]:
    return config.ssh_host(), config.ssh_user(), config.ssh_pass()


def _run(cmd: list[str], log: Callable[[str], None] | None = None) -> tuple[int, str]:
    """Executa um subprocess e retorna (exit_code, stdout+stderr combinados)."""
    try:
        proc = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
    except FileNotFoundError:
        exe = cmd[0]
        raise SSHError(
            f"Executável '{exe}' não encontrado.\n"
            "Configure o caminho completo em Configurações > "
            + ("PLINK_PATH" if "plink" in exe.lower() else "PSCP_PATH")
            + " (ex: C:\\\\Program Files\\\\PuTTY\\\\plink.exe)"
        )
    lines = []
    for line in proc.stdout:
        line = line.rstrip("\n")
        lines.append(line)
        if log:
            log(line)
    proc.wait()
    return proc.returncode, "\n".join(lines)


# ── Listagem remota via pscp -ls (SFTP) ──────────────────────────────────────

def listar_remote(pasta: str, prefixo: str = "") -> list[str]:
    """
    Lista nomes de arquivos em `pasta` no servidor.
    Retorna nomes (sem caminho), opcionalmente filtrados por prefixo.
    """
    host, user, passwd = _creds()
    cmd = [
        _pscp(), "-pw", passwd, "-sftp", "-batch", "-ls",
        f"{user}@{host}:{pasta}/",
    ]
    _, saida = _run(cmd)
    nomes = []
    for linha in saida.splitlines():
        partes = linha.split()
        if not partes:
            continue
        nome = partes[-1]
        if prefixo and not nome.startswith(prefixo):
            continue
        nomes.append(nome)
    return nomes


def buscar_backup_remoto(pasta: str, prefixo: str) -> str | None:
    """Retorna o caminho remoto completo do primeiro arquivo que case com prefixo, ou None."""
    nomes = listar_remote(pasta, prefixo)
    if nomes:
        return f"{pasta}/{nomes[0]}"
    return None


# ── Execução de comando remoto via plink ─────────────────────────────────────

def executar_comando(
    comando: str,
    log: Callable[[str], None] | None = None,
) -> str:
    """
    Executa `comando` no servidor via plink -batch.
    Retorna stdout combinado. Levanta SSHKeyChangedError se a chave mudou.
    """
    host, user, passwd = _creds()
    cmd = [_plink(), "-ssh", "-pw", passwd, "-batch", f"{user}@{host}", comando]
    exit_code, saida = _run(cmd, log=log)

    if "Host key" in saida and ("changed" in saida or "mismatch" in saida):
        raise SSHKeyChangedError(
            f"A chave SSH do servidor {host} foi alterada.\n"
            f"Execute: plink -ssh -pw {passwd} {user}@{host}\n"
            "Quando perguntar sobre a nova chave, confirme com 'y'."
        )
    if exit_code != 0 and not saida.strip():
        raise SSHError(f"Falha ao executar comando remoto em {host} (exit {exit_code}).")
    return saida


# ── Download via pscp ─────────────────────────────────────────────────────────

def baixar_arquivo(
    caminho_remoto: str,
    pasta_local: Path,
    log: Callable[[str], None] | None = None,
) -> Path:
    """
    Baixa `caminho_remoto` para `pasta_local` via pscp.
    Retorna o Path do arquivo baixado.
    """
    host, user, passwd = _creds()
    pasta_local.mkdir(parents=True, exist_ok=True)

    cmd = [
        _pscp(), "-pw", passwd, "-sftp",
        f"{user}@{host}:{caminho_remoto}",
        str(pasta_local) + "/",
    ]
    exit_code, saida = _run(cmd, log=log)
    if exit_code != 0:
        raise SSHError(f"Falha no download de '{caminho_remoto}'.\n{saida}")

    nome = caminho_remoto.rsplit("/", 1)[-1]
    destino = pasta_local / nome
    if not destino.exists():
        raise SSHError(f"Download concluído mas arquivo não encontrado: {destino}")
    return destino


# ── Fluxo completo: obter backup do servidor ─────────────────────────────────

def obter_backup(
    bd_num: str,
    data: str,
    full_dbname: str,
    pasta_local: Path,
    log: Callable[[str], None] | None = None,
) -> Path:
    """
    Coordena a obtenção do backup:
      1. Verifica se já existe localmente
      2. Verifica se já está no servidor (pasta atual ou solicitados)
      3. Solicita ao servidor via getbackup se não existir
      4. Baixa o arquivo para pasta_local

    Retorna Path do arquivo local.
    """
    prefixo = f"{full_dbname}-{data}"

    # 1. Já existe localmente?
    for ext in (".dump", ".sql", ".gz"):
        candidatos = list(pasta_local.glob(f"{prefixo}*{ext}"))
        if candidatos:
            if log:
                log(f"Arquivo já existe localmente: {candidatos[0]}")
            return candidatos[0]

    # 2. Verifica servidor (pasta atual)
    pasta_atual = f"/backups/atuais/bd{bd_num}"
    pasta_solicitados = f"/backups/solicitados/bd{bd_num}_{data}_{full_dbname}"

    remote_file = buscar_backup_remoto(pasta_atual, prefixo)
    if not remote_file:
        remote_file = buscar_backup_remoto(pasta_solicitados, prefixo)

    # 3. Solicita via getbackup se não estiver pronto
    if not remote_file:
        cmd = f"getbackup bd{bd_num} {data} {full_dbname}"
        if log:
            log(f"Solicitando backup ao servidor: {cmd}")
        saida = executar_comando(cmd, log=log)

        # Servidor emite: "Disponivel via SFTP: /caminho/arquivo"
        for linha in saida.splitlines():
            if "Disponivel via SFTP:" in linha:
                remote_file = linha.split("Disponivel via SFTP:", 1)[1].strip()
                break

        if not remote_file:
            # Fallback: re-lista a pasta de solicitados
            remote_file = buscar_backup_remoto(pasta_solicitados, prefixo)

    if not remote_file:
        raise SSHError(
            f"Backup não encontrado no servidor para '{full_dbname}' na data {data}."
        )

    if log:
        log(f"Baixando: {remote_file}")
    return baixar_arquivo(remote_file, pasta_local, log=log)
