"""
Edição do datasource no standalone.xml do WildFly.
Porta a lógica do script PowerShell inline do idb.sh.
"""
import re
from pathlib import Path
from typing import Callable

from src import config


class WildflyError(Exception):
    pass


def _datasource_xml(dbname: str, pg_user: str, pg_password: str) -> str:
    return f"""
                <datasource jndi-name="java:/{dbname}_gestaofacil_PostgreSQLDS" pool-name="gestaofacil_{dbname}" enabled="true" use-java-context="true">
                    <connection-url>jdbc:postgresql://localhost/gestaofacil_{dbname}</connection-url>
                    <driver>org.postgresql</driver>
                    <pool>
                        <min-pool-size>0</min-pool-size>
                        <max-pool-size>100</max-pool-size>
                    </pool>
                    <security>
                        <user-name>{pg_user}</user-name>
                        <password>{pg_password}</password>
                    </security>
                </datasource>"""


def configurar_datasource(
    dbname: str,
    sistema: str,
    log: Callable[[str], None] | None = None,
) -> bool:
    """
    Verifica e adiciona (se necessário) o datasource do banco no standalone.xml.
    Retorna True se adicionado, False se já existia.
    """
    standalone_path = (
        config.standalone_gfsis() if sistema == "gfsis" else config.standalone_controle()
    )
    if not standalone_path:
        raise WildflyError(f"Caminho do standalone.xml ({sistema}) não configurado no .env.")

    xml_file = Path(standalone_path)
    if not xml_file.exists():
        raise WildflyError(f"Arquivo não encontrado: {xml_file}")

    full_dbname = f"gestaofacil_{dbname}"
    conteudo = xml_file.read_text(encoding="utf-8")

    if full_dbname in conteudo:
        if log:
            log(f"Datasource já existe para {full_dbname}")
        return False

    pg_user = config.pg_user()
    pg_password = config.pg_password()
    novo_ds = _datasource_xml(dbname, pg_user, pg_password)

    if "</datasources>" not in conteudo:
        raise WildflyError("Tag </datasources> não encontrada no standalone.xml.")

    conteudo_novo = conteudo.replace(
        "</datasources>",
        novo_ds + "\n            </datasources>",
    )
    xml_file.write_text(conteudo_novo, encoding="utf-8")

    if log:
        log(f"ADICIONADO: Datasource criado para {full_dbname} no standalone.xml")
    return True
