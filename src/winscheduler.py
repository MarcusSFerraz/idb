"""
Integração com o Windows Task Scheduler via schtasks.
Cada job configurável no IDB ganha uma tarefa na pasta "IDB\\" do Agendador.
"""
import subprocess
import sys

_TASK_FOLDER = "IDB"
_DAYS = ["MON", "TUE", "WED", "THU", "FRI"]


def _task_name(job_id: str) -> str:
    return f"{_TASK_FOLDER}\\{job_id}"


def _exe_path() -> str:
    if getattr(sys, "frozen", False):
        return f'"{sys.executable}"'
    return f'"{sys.executable}" -m src'


def _run(args: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run(
        args,
        capture_output=True,
        text=True,
        creationflags=subprocess.CREATE_NO_WINDOW if hasattr(subprocess, "CREATE_NO_WINDOW") else 0,
    )


def criar_task(
    job_id: str,
    hora: int,
    minuto: int,
    periodicidade: str,
    dia_semana: int | None = None,
) -> None:
    """Cria ou recria tarefa no Windows Task Scheduler."""
    task_name = _task_name(job_id)
    exe = _exe_path()
    comando = f'{exe} run-job --id {job_id}'
    horario = f"{hora:02d}:{minuto:02d}"

    args = [
        "schtasks", "/create",
        "/TN", task_name,
        "/TR", comando,
        "/ST", horario,
        "/F",
        "/RL", "HIGHEST",
    ]

    if periodicidade == "diaria":
        args += ["/SC", "DAILY"]
    else:
        dia = _DAYS[dia_semana] if dia_semana is not None else "MON"
        args += ["/SC", "WEEKLY", "/D", dia]

    result = _run(args)
    if result.returncode != 0:
        raise RuntimeError(f"schtasks /create falhou: {result.stderr.strip()}")


def deletar_task(job_id: str) -> None:
    """Remove tarefa do Windows Task Scheduler."""
    result = _run(["schtasks", "/delete", "/TN", _task_name(job_id), "/F"])
    if result.returncode != 0:
        raise RuntimeError(f"schtasks /delete falhou: {result.stderr.strip()}")


def ativar_task(job_id: str) -> None:
    """Habilita tarefa no Windows Task Scheduler."""
    result = _run(["schtasks", "/change", "/TN", _task_name(job_id), "/ENABLE"])
    if result.returncode != 0:
        raise RuntimeError(f"schtasks /change /ENABLE falhou: {result.stderr.strip()}")


def desativar_task(job_id: str) -> None:
    """Desabilita tarefa no Windows Task Scheduler."""
    result = _run(["schtasks", "/change", "/TN", _task_name(job_id), "/DISABLE"])
    if result.returncode != 0:
        raise RuntimeError(f"schtasks /change /DISABLE falhou: {result.stderr.strip()}")


def task_existe(job_id: str) -> bool:
    """Retorna True se a tarefa existe no Windows Task Scheduler."""
    result = _run(["schtasks", "/query", "/TN", _task_name(job_id)])
    return result.returncode == 0
