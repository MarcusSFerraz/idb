"""
Tela de jobs: lista jobs configuráveis + jobs do sistema (APScheduler).
"""
import json
import threading
import customtkinter as ctk

from src import scheduler as sched
from src import jobs as jobs_mod
from src.gui.widgets.log_panel import LogPanel


class JobsScreen(ctk.CTkFrame):
    def __init__(self, parent, on_criar_job=None, on_editar_job=None, **kwargs):
        super().__init__(parent, fg_color="transparent", **kwargs)
        self._on_criar_job = on_criar_job
        self._on_editar_job = on_editar_job
        self._build()
        self._atualizar()

    # ── Layout principal ──────────────────────────────────────────────────────

    def _build(self):
        # Cabeçalho
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", padx=24, pady=(24, 4))
        ctk.CTkLabel(header, text="Jobs Agendados", font=("Segoe UI", 18, "bold")).pack(side="left")
        ctk.CTkButton(header, text="+ Novo Job", width=110, command=self._abrir_criar).pack(side="right")
        ctk.CTkButton(header, text="Atualizar", width=90,
                      fg_color="transparent", border_width=1,
                      text_color=("gray10", "gray90"), hover_color=("gray75", "gray25"),
                      command=self._atualizar).pack(side="right", padx=8)

        ctk.CTkLabel(
            self,
            text="Jobs configuráveis: executados pelo Windows Task Scheduler, independente do aplicativo estar aberto.",
            font=("Segoe UI", 11),
            text_color="gray",
        ).pack(anchor="w", padx=24, pady=(0, 12))

        # Área scrollável de conteúdo
        self._scroll = ctk.CTkScrollableFrame(self, fg_color="transparent")
        self._scroll.pack(fill="both", expand=True, padx=24, pady=(0, 24))

    # ── Renderizar lista ──────────────────────────────────────────────────────

    def _atualizar(self):
        for w in self._scroll.winfo_children():
            w.destroy()

        # Seção 1: Jobs configuráveis
        ctk.CTkLabel(self._scroll, text="Jobs Configuráveis", font=("Segoe UI", 14, "bold")).pack(
            anchor="w", pady=(4, 8)
        )

        jobs = jobs_mod.listar_jobs()
        if not jobs:
            ctk.CTkLabel(self._scroll, text="Nenhum job criado. Clique em '+ Novo Job' para começar.",
                         text_color="gray").pack(anchor="w", padx=4)
        else:
            for job in jobs:
                self._render_job_card(job)

        # Seção 2: Jobs do sistema (APScheduler)
        ctk.CTkLabel(self._scroll, text="Jobs do Sistema", font=("Segoe UI", 14, "bold")).pack(
            anchor="w", pady=(24, 8)
        )
        self._render_sistema_jobs()

    def _render_job_card(self, job: dict):
        card = ctk.CTkFrame(self._scroll, corner_radius=8)
        card.pack(fill="x", pady=4)

        # Faixa de status (ativa = azul, inativa = cinza)
        status_color = "#1f6aa5" if job["ativo"] else "#555"
        status_bar = ctk.CTkFrame(card, width=4, fg_color=status_color, corner_radius=0)
        status_bar.pack(side="left", fill="y", padx=(0, 0))

        body = ctk.CTkFrame(card, fg_color="transparent")
        body.pack(side="left", fill="both", expand=True, padx=12, pady=10)

        # Linha 1: nome + badges
        top = ctk.CTkFrame(body, fg_color="transparent")
        top.pack(fill="x")
        ctk.CTkLabel(top, text=job["nome"], font=("Segoe UI", 13, "bold"), anchor="w").pack(side="left")

        badge_status = "● ativo" if job["ativo"] else "○ pausado"
        badge_color = "#4caf50" if job["ativo"] else "gray"
        ctk.CTkLabel(top, text=badge_status, font=("Segoe UI", 10), text_color=badge_color).pack(side="left", padx=12)

        # Linha 2: detalhes
        sistemas_str = " + ".join(s.upper() for s in job["sistemas"])
        mods = []
        if "proximaversao" in job["modalidades"]:
            mods.append("Próx.Versão")
        if "scripts" in job["modalidades"]:
            mods.append("GFSIS-*.sql")
        mods_str = " + ".join(mods)

        if job["periodicidade"] == "diaria":
            period_str = f"Diária às {job['hora']:02d}:{job['minuto']:02d}"
        else:
            dias = ["Seg", "Ter", "Qua", "Qui", "Sex"]
            dia = dias[job["dia_semana"]] if job["dia_semana"] is not None else "?"
            period_str = f"{dia} às {job['hora']:02d}:{job['minuto']:02d}"

        if job["bancos_modo"] == "todos":
            bancos_str = "Todos os bancos"
        else:
            n = len(job["bancos_lista"])
            bancos_str = f"{n} banco(s) selecionado(s)"

        ctk.CTkLabel(
            body,
            text=f"{sistemas_str}  ·  {mods_str}  ·  {period_str}  ·  {bancos_str}",
            font=("Segoe UI", 11),
            text_color="gray",
            anchor="w",
        ).pack(fill="x", pady=(2, 0))

        # Botões de ação
        btns = ctk.CTkFrame(card, fg_color="transparent")
        btns.pack(side="right", padx=8, pady=10)

        ctk.CTkButton(btns, text="Executar agora", width=120,
                      command=lambda jid=job["id"]: self._executar(jid)).pack(side="left", padx=4)

        if job["ativo"]:
            ctk.CTkButton(btns, text="Pausar", width=70, fg_color="#555",
                          command=lambda jid=job["id"]: self._pausar(jid)).pack(side="left", padx=4)
        else:
            ctk.CTkButton(btns, text="Ativar", width=70,
                          command=lambda jid=job["id"]: self._ativar(jid)).pack(side="left", padx=4)

        ctk.CTkButton(btns, text="Editar", width=70, fg_color="transparent", border_width=1,
                      text_color=("gray10", "gray90"), hover_color=("gray75", "gray25"),
                      command=lambda jid=job["id"]: self._abrir_editar(jid)).pack(side="left", padx=4)

        ctk.CTkButton(btns, text="Excluir", width=70, fg_color="#b71c1c", hover_color="#7f0000",
                      command=lambda jid=job["id"]: self._excluir(jid)).pack(side="left", padx=4)

    def _render_sistema_jobs(self):
        sistema_jobs = sched.listar_jobs()
        if not sistema_jobs:
            ctk.CTkLabel(self._scroll, text="Nenhum job do sistema registrado.", text_color="gray").pack(anchor="w", padx=4)
            return

        for job in sistema_jobs:
            row = ctk.CTkFrame(self._scroll, corner_radius=8)
            row.pack(fill="x", pady=4)

            info = ctk.CTkFrame(row, fg_color="transparent")
            info.pack(side="left", fill="x", expand=True, padx=12, pady=8)
            ctk.CTkLabel(info, text=job["nome"], font=("Segoe UI", 13, "bold"), anchor="w").pack(fill="x")
            ctk.CTkLabel(info, text=f"Próxima execução: {job['proxima']}", font=("Segoe UI", 11), text_color="gray", anchor="w").pack(fill="x")

            btns = ctk.CTkFrame(row, fg_color="transparent")
            btns.pack(side="right", padx=8, pady=8)

            ctk.CTkButton(btns, text="Executar agora", width=120,
                          command=lambda jid=job["id"]: self._executar_sistema(jid)).pack(side="left", padx=4)

            if job["ativo"]:
                ctk.CTkButton(btns, text="Pausar", width=80, fg_color="#555",
                              command=lambda jid=job["id"]: self._pausar_sistema(jid)).pack(side="left", padx=4)
            else:
                ctk.CTkButton(btns, text="Retomar", width=80,
                              command=lambda jid=job["id"]: self._retomar_sistema(jid)).pack(side="left", padx=4)

    # ── Ações em jobs configuráveis ───────────────────────────────────────────

    def _executar(self, job_id: str):
        self._abrir_log_execucao(job_id)

    def _abrir_log_execucao(self, job_id: str):
        win = ctk.CTkToplevel(self)
        win.title("Executando job...")
        win.geometry("780x480")
        win.grab_set()

        log_panel = LogPanel(win)
        log_panel.pack(fill="both", expand=True, padx=12, pady=12)

        def run():
            jobs_mod._run_job(
                job_id,
                log=lambda msg: self.after(0, lambda m=msg: log_panel.log(m)),
            )

        threading.Thread(target=run, daemon=True).start()

    def _pausar(self, job_id: str):
        try:
            jobs_mod.desativar_job(job_id)
        except Exception as e:
            self._mostrar_erro(f"Erro ao pausar: {e}")
        self._atualizar()

    def _ativar(self, job_id: str):
        try:
            jobs_mod.ativar_job(job_id)
        except Exception as e:
            self._mostrar_erro(f"Erro ao ativar: {e}")
        self._atualizar()

    def _excluir(self, job_id: str):
        win = ctk.CTkToplevel(self)
        win.title("Confirmar exclusão")
        win.geometry("380x160")
        win.grab_set()
        win.resizable(False, False)

        ctk.CTkLabel(win, text="Deseja excluir este job?\nA tarefa será removida do Task Scheduler.",
                     font=("Segoe UI", 13)).pack(pady=24)

        btns = ctk.CTkFrame(win, fg_color="transparent")
        btns.pack()

        def confirmar():
            win.destroy()
            try:
                jobs_mod.deletar_job(job_id)
            except Exception as e:
                self._mostrar_erro(f"Erro ao excluir: {e}")
            self._atualizar()

        ctk.CTkButton(btns, text="Excluir", fg_color="#b71c1c", hover_color="#7f0000",
                      command=confirmar).pack(side="left", padx=8)
        ctk.CTkButton(btns, text="Cancelar", command=win.destroy,
                      fg_color="transparent", border_width=1,
                      text_color=("gray10", "gray90"), hover_color=("gray75", "gray25")).pack(side="left", padx=8)

    def _mostrar_erro(self, msg: str):
        win = ctk.CTkToplevel(self)
        win.title("Erro")
        win.geometry("400x140")
        win.grab_set()
        ctk.CTkLabel(win, text=msg, font=("Segoe UI", 12), wraplength=360).pack(pady=24)
        ctk.CTkButton(win, text="Fechar", command=win.destroy).pack()

    # ── Navegação para criar/editar ───────────────────────────────────────────

    def _abrir_criar(self):
        if self._on_criar_job:
            self._on_criar_job()

    def _abrir_editar(self, job_id: str):
        if self._on_editar_job:
            self._on_editar_job(job_id)

    # ── Ações em jobs do sistema ──────────────────────────────────────────────

    def _executar_sistema(self, job_id: str):
        threading.Thread(target=sched.executar_agora, args=(job_id,), daemon=True).start()

    def _pausar_sistema(self, job_id: str):
        sched.pausar_job(job_id)
        self._atualizar()

    def _retomar_sistema(self, job_id: str):
        sched.retomar_job(job_id)
        self._atualizar()
