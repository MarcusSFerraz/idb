"""
Jobs agendados via APScheduler.
Os jobs são persistidos no SQLite (idb.db) e sobrevivem a reinicializações.
"""
from pathlib import Path

from src.paths import APP_DIR

_DB_PATH = APP_DIR / "data" / "idb.db"


def _criar_scheduler():
    from apscheduler.schedulers.background import BackgroundScheduler
    from apscheduler.jobstores.sqlalchemy import SQLAlchemyJobStore

    jobstores = {
        "default": SQLAlchemyJobStore(url=f"sqlite:///{_DB_PATH}")
    }
    return BackgroundScheduler(jobstores=jobstores, timezone="America/Sao_Paulo")


_scheduler = None


def get_scheduler():
    global _scheduler
    if _scheduler is None:
        _scheduler = _criar_scheduler()
    return _scheduler


def start():
    s = get_scheduler()
    if not s.running:
        s.start()


def shutdown():
    s = get_scheduler()
    if s.running:
        s.shutdown(wait=False)


# ── Funções dos jobs (referenciadas pelo scheduler) ───────────────────────────

def job_rebuild_cache_planilha():
    """Regera cache da planilha Excel diariamente."""
    from src.engine import spreadsheet
    try:
        spreadsheet.construir_cache()
    except Exception as e:
        print(f"[scheduler] cache-planilha: {e}")


def job_batch_migrations(sistema: str = "gfsis"):
    """Aplica migrations em todos os bancos registrados para um sistema."""
    from src import db as idb_db
    from src.engine import migrations
    bancos = idb_db.listar_bancos_com_versao(sistema)
    for entry in bancos:
        banco = entry["banco"]
        ultima = entry["ultima_migracao"]
        if not ultima:
            continue
        try:
            full = f"gestaofacil_{banco}"
            migrations.aplicar_proximaversao(banco, full, sistema, ultima)
        except Exception as e:
            print(f"[scheduler] migrations {banco}: {e}")


# ── Registro de jobs padrão ───────────────────────────────────────────────────

def registrar_jobs_padrao():
    """
    Registra os jobs padrão se ainda não estiverem cadastrados.
    Chamado na inicialização da aplicação.
    """
    s = get_scheduler()

    _add_if_missing(
        s,
        job_id="rebuild_cache_planilha",
        func=job_rebuild_cache_planilha,
        trigger="cron",
        hour=3,
        minute=0,
        name="Atualizar cache da planilha",
    )


def _add_if_missing(scheduler, job_id: str, func, trigger: str, name: str, **trigger_kwargs):
    if scheduler.get_job(job_id) is None:
        scheduler.add_job(
            func,
            trigger=trigger,
            id=job_id,
            name=name,
            replace_existing=False,
            **trigger_kwargs,
        )


# ── API pública para a tela de jobs ──────────────────────────────────────────

def listar_jobs() -> list[dict]:
    s = get_scheduler()
    result = []
    for job in s.get_jobs():
        result.append({
            "id": job.id,
            "nome": job.name,
            "proxima": str(job.next_run_time) if job.next_run_time else "—",
            "ativo": job.next_run_time is not None,
        })
    return result


def pausar_job(job_id: str):
    get_scheduler().pause_job(job_id)


def retomar_job(job_id: str):
    get_scheduler().resume_job(job_id)


def executar_agora(job_id: str):
    job = get_scheduler().get_job(job_id)
    if job:
        job.func()


def adicionar_job_batch_migrations(sistema: str, hora: int, minuto: int):
    s = get_scheduler()
    job_id = f"batch_migrations_{sistema}"
    s.add_job(
        job_batch_migrations,
        trigger="cron",
        id=job_id,
        name=f"Batch migrations — {sistema}",
        replace_existing=True,
        hour=hora,
        minute=minuto,
        kwargs={"sistema": sistema},
    )
