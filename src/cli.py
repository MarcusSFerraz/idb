"""
Modo headless (CLI). Permite automação, jobs agendados e uso em scripts.

Exemplos:
  python -m src restaurar --banco cliente_x --sistema gfsis --bd 5 --data 20241101
  python -m src migrations --banco cliente_x --sistema gfsis --data-base 01/01/2025
  python -m src scripts --banco cliente_x --sistema gfsis
  python -m src batch-migrations --sistema gfsis
  python -m src cache-planilha
"""
import argparse
import sys
from pathlib import Path

from src import db as idb_db
from src.engine import postgres, migrations, spreadsheet, wildfly, hosts


def _log(msg: str):
    print(msg, flush=True)


def _cmd_restaurar(args):
    full_dbname = f"gestaofacil_{args.banco}"
    sistema = args.sistema

    # Localiza backup
    from src.engine import ssh as engine_ssh
    from src import config

    if args.bd:
        pasta = _backup_pasta(sistema)
        arquivo = engine_ssh.obter_backup(
            bd_num=args.bd,
            data=args.data or "",
            full_dbname=full_dbname,
            pasta_local=pasta,
            log=_log,
        )
    else:
        # Busca local
        pasta = _backup_pasta(sistema)
        prefixo = f"{full_dbname}-{args.data}" if args.data else full_dbname
        arquivo = postgres.encontrar_backup_local(pasta, prefixo, 1 if sistema == "gfsis" else 2)
        if not arquivo:
            print(f"ERRO: Backup não encontrado em {pasta}", file=sys.stderr)
            sys.exit(1)

    update_file = Path(config.homolog_gfsis() if sistema == "gfsis" else config.homolog_controle())
    update_file = _gitbash_to_win_path(str(update_file))

    postgres.recriar_banco(
        dbname=full_dbname,
        arquivo_backup=arquivo,
        arquivo_update=update_file if update_file.exists() else None,
        log=_log,
    )
    idb_db.set_last_db(args.banco)
    _log(f"Concluído: banco '{full_dbname}' restaurado.")


def _cmd_migrations(args):
    full_dbname = f"gestaofacil_{args.banco}"
    data_base = idb_db.get_versao(args.banco, args.sistema) if not args.data_base else migrations.data_para_num(args.data_base)
    if not data_base:
        print("ERRO: Informe --data-base ou registre uma versão anterior.", file=sys.stderr)
        sys.exit(1)

    resultado = migrations.aplicar_proximaversao(
        dbname=args.banco,
        full_dbname=full_dbname,
        sistema=args.sistema,
        data_base_num=data_base,
        log=_log,
    )
    if resultado.primeiro_erro:
        _log(f"Concluído com erros. Primeiro erro: {migrations.versao_para_display(resultado.primeiro_erro)}")
        sys.exit(2)
    _log(f"Concluído. Última versão aplicada: {migrations.versao_para_display(resultado.ultimo_ok) if resultado.ultimo_ok else 'nenhuma'}")


def _cmd_scripts(args):
    full_dbname = f"gestaofacil_{args.banco}"
    resultados = migrations.aplicar_scripts_semana(full_dbname, args.sistema, log=_log)
    falhas = [r for r in resultados if not r.ok]
    if falhas:
        _log(f"Concluído com {len(falhas)} erro(s).")
        sys.exit(2)
    _log(f"Concluído. {len(resultados)} script(s) aplicado(s).")


def _cmd_batch_migrations(args):
    bancos = idb_db.listar_bancos_com_versao(args.sistema)
    if not bancos:
        _log(f"Nenhum banco registrado para o sistema '{args.sistema}'.")
        return

    _log(f"Aplicando migrations em {len(bancos)} banco(s)...")
    erros = 0
    for entry in bancos:
        banco = entry["banco"]
        full_dbname = f"gestaofacil_{banco}"
        ultima = entry["ultima_migracao"] or ""
        if not ultima:
            _log(f"[{banco}] Sem versão base registrada — pulando.")
            continue
        _log(f"\n[{banco}] Aplicando a partir de {migrations.versao_para_display(ultima)}...")
        try:
            resultado = migrations.aplicar_proximaversao(banco, full_dbname, args.sistema, ultima, log=_log)
            if resultado.primeiro_erro:
                erros += 1
        except Exception as e:
            _log(f"[{banco}] ERRO: {e}")
            erros += 1

    _log(f"\nBatch concluído. Bancos com erro: {erros}/{len(bancos)}")
    if erros:
        sys.exit(2)


def _cmd_cache_planilha(_args):
    try:
        n = spreadsheet.construir_cache(log=_log)
        _log(f"Cache reconstruído: {n} entradas.")
    except spreadsheet.SpreadsheetError as e:
        print(f"ERRO: {e}", file=sys.stderr)
        sys.exit(1)


def _cmd_run_job(args):
    from src import jobs
    jobs._run_job(args.id, log=_log)


def _cmd_configurar(args):
    full_dbname = f"gestaofacil_{args.banco}"
    try:
        wildfly.configurar_datasource(args.banco, args.sistema, log=_log)
    except wildfly.WildflyError as e:
        _log(f"AVISO WildFly: {e}")
    try:
        hosts.configurar_host(args.banco, log=_log)
    except hosts.HostsError as e:
        _log(f"AVISO Hosts: {e}")


# ── Helpers ───────────────────────────────────────────────────────────────────

def _backup_pasta(sistema: str) -> Path:
    from src.paths import APP_DIR
    return APP_DIR / "data" / "backup" / ("certificado" if sistema == "gfsis" else "controle")


def _gitbash_to_win_path(path: str) -> Path:
    import re
    m = re.match(r"^/([a-zA-Z])/(.+)$", path)
    if m:
        return Path(f"{m.group(1).upper()}:/{m.group(2)}")
    return Path(path)


# ── Entry point ───────────────────────────────────────────────────────────────

def run_cli():
    parser = argparse.ArgumentParser(prog="idb", description="IDB — Instance Database (modo headless)")
    sub = parser.add_subparsers(dest="comando", required=True)

    # restaurar
    p = sub.add_parser("restaurar", help="Baixa e restaura um banco do zero")
    p.add_argument("--banco", required=True, help="Nome curto do banco (ex: syngular)")
    p.add_argument("--sistema", choices=["gfsis", "controle"], default="gfsis")
    p.add_argument("--bd", help="Número do BD no servidor SSH (opcional se arquivo já existe localmente)")
    p.add_argument("--data", help="Data do backup YYYYMMDD (opcional)")
    p.set_defaults(func=_cmd_restaurar)

    # migrations
    p = sub.add_parser("migrations", help="Aplica migrations de proximaversao")
    p.add_argument("--banco", required=True)
    p.add_argument("--sistema", choices=["gfsis", "controle"], default="gfsis")
    p.add_argument("--data-base", help="Data base DD/MM/AAAA (usa última registrada se omitido)")
    p.set_defaults(func=_cmd_migrations)

    # scripts
    p = sub.add_parser("scripts", help="Aplica scripts da semana GFSIS-*.sql")
    p.add_argument("--banco", required=True)
    p.add_argument("--sistema", choices=["gfsis", "controle"], default="gfsis")
    p.set_defaults(func=_cmd_scripts)

    # batch-migrations
    p = sub.add_parser("batch-migrations", help="Aplica migrations em todos os bancos registrados")
    p.add_argument("--sistema", choices=["gfsis", "controle"], default="gfsis")
    p.set_defaults(func=_cmd_batch_migrations)

    # cache-planilha
    p = sub.add_parser("cache-planilha", help="Reconstrói cache da planilha Excel")
    p.set_defaults(func=_cmd_cache_planilha)

    # configurar
    p = sub.add_parser("configurar", help="Configura WildFly datasource e entrada no hosts")
    p.add_argument("--banco", required=True)
    p.add_argument("--sistema", choices=["gfsis", "controle"], default="gfsis")
    p.set_defaults(func=_cmd_configurar)

    # run-job (chamado pelo Windows Task Scheduler)
    p = sub.add_parser("run-job", help="Executa um job configurado pelo ID")
    p.add_argument("--id", required=True, help="ID do job (ex: job-a1b2c3)")
    p.set_defaults(func=_cmd_run_job)

    args = parser.parse_args()
    args.func(args)
