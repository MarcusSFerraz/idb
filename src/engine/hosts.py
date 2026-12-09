"""
Edição do arquivo hosts do Windows.
Requer execução como administrador.
"""
from pathlib import Path
from typing import Callable

_HOSTS_FILE = Path(r"C:\Windows\System32\drivers\etc\hosts")


class HostsError(Exception):
    pass


def configurar_host(
    dbname: str,
    log: Callable[[str], None] | None = None,
) -> bool:
    """
    Adiciona '127.0.0.1\t{dbname}.localhost' ao arquivo hosts se não existir.
    Retorna True se adicionado, False se já existia.
    """
    hostname = f"{dbname}.localhost"
    entrada = f"127.0.0.1\t{hostname}"

    if not _HOSTS_FILE.exists():
        raise HostsError(f"Arquivo hosts não encontrado: {_HOSTS_FILE}")

    conteudo = _HOSTS_FILE.read_text(encoding="utf-8", errors="replace")

    if hostname in conteudo:
        if log:
            log(f"Entrada já existe no hosts: {hostname}")
        return False

    from src.__main__ import is_admin, relaunch_as_admin
    if not is_admin():
        if log:
            log("Elevando para administrador para editar o arquivo hosts...")
        relaunch_as_admin()
        return False  # nunca chega aqui (relaunch_as_admin faz sys.exit)

    try:
        with _HOSTS_FILE.open("a", encoding="utf-8") as f:
            f.write(f"\r\n{entrada}")
        if log:
            log(f"ADICIONADO: {entrada}")
        return True
    except PermissionError:
        raise HostsError(
            "Sem permissão para editar o arquivo hosts. Execute como Administrador."
        )
