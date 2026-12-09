"""
Entry point: lança GUI ou CLI conforme argumentos.

Admin é verificado de forma lazy — apenas quando operações que precisam
(hosts, WildFly) forem executadas. Isso permite abrir a GUI normalmente
sem bloquear no boot com um prompt UAC.

Para gerar o .exe com UAC embutido, o build.spec usa uac_admin=True.
"""
import sys
from pathlib import Path

# Em modo frozen (PyInstaller) __file__ aponta para o dir temporário de extração.
# sys.executable aponta para o .exe real — usamos seu diretório como raiz.
if getattr(sys, "frozen", False):
    _ROOT = Path(sys.executable).parent
else:
    _ROOT = Path(__file__).parent.parent

if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))


def is_admin() -> bool:
    """Verifica se o processo atual tem privilégios de administrador."""
    try:
        import ctypes
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def relaunch_as_admin():
    """
    Relança o processo atual com elevação UAC.
    Usa '-m src' para manter o contexto de módulo correto.
    """
    import ctypes
    project_root = str(_ROOT)
    extra_args = " ".join(sys.argv[1:])
    params = f"-m src {extra_args}".strip()
    ctypes.windll.shell32.ShellExecuteW(
        None, "runas", sys.executable, params, project_root, 1
    )
    sys.exit(0)


def main():
    # Inicializa banco de dados
    from src import db
    db.init()

    if len(sys.argv) > 1:
        from src.cli import run_cli
        run_cli()
    else:
        from src import scheduler
        scheduler.start()
        scheduler.registrar_jobs_padrao()
        try:
            from src.gui.app import run_gui
            run_gui()
        finally:
            scheduler.shutdown()


if __name__ == "__main__":
    main()
