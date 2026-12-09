"""
Orquestração de jobs configuráveis.
Encapsula DB (jobs table) + Windows Task Scheduler + engine de migrations.
"""
import json
from uuid import uuid4

from src import db as idb_db
from src import winscheduler


def criar_job(
    nome: str,
    sistemas: list[str],
    modalidades: list[str],
    periodicidade: str,
    hora: int,
    minuto: int,
    bancos_modo: str,
    bancos_lista: list[str] | None = None,
    dia_semana: int | None = None,
    ativo: bool = True,
) -> str:
    """Cria job no DB e registra no Task Scheduler. Retorna job_id."""
    job_id = f"job-{uuid4().hex[:8]}"
    idb_db.criar_job(
        id=job_id,
        nome=nome,
        ativo=1 if ativo else 0,
        sistemas=json.dumps(sistemas),
        modalidades=json.dumps(modalidades),
        periodicidade=periodicidade,
        dia_semana=dia_semana,
        hora=hora,
        minuto=minuto,
        bancos_modo=bancos_modo,
        bancos_lista=json.dumps(bancos_lista) if bancos_lista else None,
    )
    if ativo:
        winscheduler.criar_task(job_id, hora, minuto, periodicidade, dia_semana)
    return job_id


def deletar_job(job_id: str) -> None:
    """Remove job do DB e do Windows Task Scheduler."""
    try:
        if winscheduler.task_existe(job_id):
            winscheduler.deletar_task(job_id)
    except Exception:
        pass
    idb_db.deletar_job(job_id)


def ativar_job(job_id: str) -> None:
    """Ativa job: habilita no Task Scheduler e atualiza DB."""
    job = idb_db.get_job(job_id)
    if not job:
        return
    if winscheduler.task_existe(job_id):
        winscheduler.ativar_task(job_id)
    else:
        winscheduler.criar_task(
            job_id,
            job["hora"],
            job["minuto"],
            job["periodicidade"],
            job["dia_semana"],
        )
    idb_db.atualizar_job(job_id, ativo=1)


def desativar_job(job_id: str) -> None:
    """Pausa job: desabilita no Task Scheduler e atualiza DB."""
    try:
        if winscheduler.task_existe(job_id):
            winscheduler.desativar_task(job_id)
    except Exception:
        pass
    idb_db.atualizar_job(job_id, ativo=0)


def listar_jobs() -> list[dict]:
    """Retorna todos os jobs com campos deserializados."""
    jobs = idb_db.listar_jobs()
    for job in jobs:
        job["sistemas"] = json.loads(job["sistemas"])
        job["modalidades"] = json.loads(job["modalidades"])
        job["bancos_lista"] = json.loads(job["bancos_lista"]) if job.get("bancos_lista") else []
    return jobs


def executar_job_agora(job_id: str, log=None) -> None:
    """Executa job imediatamente em thread (para o botão 'Executar agora')."""
    import threading
    threading.Thread(target=_run_job, args=(job_id,), kwargs={"log": log}, daemon=True).start()


def _run_job(job_id: str, log=None) -> None:
    """
    Lógica central de execução de um job.
    Usada pelo CLI (run-job) e pela GUI (Executar agora).
    """
    from src.engine import migrations

    job = idb_db.get_job(job_id)
    if not job:
        if log:
            log(f"[job] Job '{job_id}' não encontrado.")
        return

    sistemas = json.loads(job["sistemas"])
    modalidades = json.loads(job["modalidades"])
    bancos_modo = job["bancos_modo"]
    bancos_lista = json.loads(job["bancos_lista"]) if job.get("bancos_lista") else []

    if log:
        log(f"[job] Iniciando '{job['nome']}' — sistemas: {sistemas}, modalidades: {modalidades}")

    for sistema in sistemas:
        if bancos_modo == "todos":
            bancos = [e["banco"] for e in idb_db.listar_bancos_com_versao(sistema)]
        else:
            bancos = bancos_lista

        if not bancos:
            if log:
                log(f"[job] Nenhum banco para o sistema '{sistema}'.")
            continue

        if log:
            log(f"[job] Sistema '{sistema}': {len(bancos)} banco(s).")

        for banco in bancos:
            full = f"gestaofacil_{banco}"
            ultima = idb_db.get_versao(banco, sistema)

            if "proximaversao" in modalidades:
                if not ultima:
                    if log:
                        log(f"[{banco}] Sem versão base registrada — pulando migrations.")
                else:
                    try:
                        resultado = migrations.aplicar_proximaversao(banco, full, sistema, ultima, log=log)
                        if resultado.primeiro_erro and log:
                            log(f"[{banco}] Erro em: {migrations.versao_para_display(resultado.primeiro_erro)}")
                    except Exception as e:
                        if log:
                            log(f"[{banco}] ERRO migrations: {e}")

            if "scripts" in modalidades:
                try:
                    resultados = migrations.aplicar_scripts_semana(full, sistema, log=log)
                    falhas = [r for r in resultados if not r.ok]
                    if falhas and log:
                        log(f"[{banco}] {len(falhas)} script(s) com erro.")
                except Exception as e:
                    if log:
                        log(f"[{banco}] ERRO scripts: {e}")

    if log:
        log(f"[job] '{job['nome']}' concluído.")
