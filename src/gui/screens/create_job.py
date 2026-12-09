"""
Formulário de criação e edição de jobs configuráveis.
"""
import json
import customtkinter as ctk

from src import db as idb_db


class CreateJobScreen(ctk.CTkFrame):
    def __init__(self, parent, on_save, on_cancel, job_id: str | None = None, **kwargs):
        super().__init__(parent, fg_color="transparent", **kwargs)
        self._on_save = on_save
        self._on_cancel = on_cancel
        self._job_id = job_id
        self._job = idb_db.get_job(job_id) if job_id else None
        self._build()
        if self._job:
            self._preencher(self._job)

    # ── Build ─────────────────────────────────────────────────────────────────

    def _build(self):
        titulo = "Editar Job" if self._job_id else "Novo Job"
        ctk.CTkLabel(self, text=titulo, font=("Segoe UI", 18, "bold")).pack(
            anchor="w", padx=24, pady=(24, 4)
        )

        scroll = ctk.CTkScrollableFrame(self, fg_color="transparent")
        scroll.pack(fill="both", expand=True, padx=24, pady=(0, 8))

        self._build_nome(scroll)
        self._build_sistemas(scroll)
        self._build_modalidades(scroll)
        self._build_periodicidade(scroll)
        self._build_horario(scroll)
        self._build_bancos(scroll)
        self._build_ativo(scroll)

        # Rodapé com botões
        footer = ctk.CTkFrame(self, fg_color="transparent")
        footer.pack(fill="x", padx=24, pady=(0, 24))

        ctk.CTkButton(footer, text="Salvar", command=self._salvar, width=120).pack(side="left", padx=(0, 8))
        ctk.CTkButton(
            footer, text="Cancelar", command=self._on_cancel,
            fg_color="transparent", border_width=1,
            text_color=("gray10", "gray90"), hover_color=("gray75", "gray25"),
            width=100,
        ).pack(side="left")

        self._status_label = ctk.CTkLabel(footer, text="", text_color="#f44336", font=("Segoe UI", 11))
        self._status_label.pack(side="left", padx=16)

    def _section(self, parent, titulo: str) -> ctk.CTkFrame:
        ctk.CTkLabel(parent, text=titulo, font=("Segoe UI", 13, "bold")).pack(
            anchor="w", pady=(16, 4)
        )
        frame = ctk.CTkFrame(parent, corner_radius=8)
        frame.pack(fill="x", pady=(0, 4))
        return frame

    def _build_nome(self, parent):
        f = self._section(parent, "Nome do job")
        self._nome_entry = ctk.CTkEntry(f, placeholder_text="Ex: Migrations Noturnas", width=400)
        self._nome_entry.pack(padx=12, pady=10)

    def _build_sistemas(self, parent):
        f = self._section(parent, "Sistemas")
        row = ctk.CTkFrame(f, fg_color="transparent")
        row.pack(padx=12, pady=10)
        self._gfsis_var = ctk.BooleanVar(value=True)
        self._controle_var = ctk.BooleanVar(value=False)
        ctk.CTkCheckBox(row, text="GFSIS", variable=self._gfsis_var).pack(side="left", padx=16)
        ctk.CTkCheckBox(row, text="CONTROLE", variable=self._controle_var).pack(side="left", padx=16)

    def _build_modalidades(self, parent):
        f = self._section(parent, "Modalidades de update")
        row = ctk.CTkFrame(f, fg_color="transparent")
        row.pack(padx=12, pady=10)
        self._prox_var = ctk.BooleanVar(value=True)
        self._scripts_var = ctk.BooleanVar(value=False)
        ctk.CTkCheckBox(row, text="Próxima Versão (migrations)", variable=self._prox_var).pack(side="left", padx=16)
        ctk.CTkCheckBox(row, text="GFSIS-*.sql (scripts da semana)", variable=self._scripts_var).pack(side="left", padx=16)

    def _build_periodicidade(self, parent):
        f = self._section(parent, "Periodicidade")
        inner = ctk.CTkFrame(f, fg_color="transparent")
        inner.pack(padx=12, pady=10, fill="x")

        self._period_var = ctk.StringVar(value="diaria")
        ctk.CTkRadioButton(inner, text="Diária", variable=self._period_var, value="diaria",
                           command=self._toggle_dia_semana).pack(side="left", padx=16)
        ctk.CTkRadioButton(inner, text="Semanal", variable=self._period_var, value="semanal",
                           command=self._toggle_dia_semana).pack(side="left", padx=16)

        self._dia_frame = ctk.CTkFrame(f, fg_color="transparent")
        self._dia_frame.pack(padx=12, pady=(0, 10), fill="x")
        ctk.CTkLabel(self._dia_frame, text="Dia:", font=("Segoe UI", 12)).pack(side="left", padx=(8, 4))
        self._dia_var = ctk.IntVar(value=0)
        dias = ["Seg", "Ter", "Qua", "Qui", "Sex"]
        for i, dia in enumerate(dias):
            ctk.CTkRadioButton(self._dia_frame, text=dia, variable=self._dia_var, value=i).pack(side="left", padx=8)

        self._toggle_dia_semana()

    def _toggle_dia_semana(self):
        for w in self._dia_frame.winfo_children():
            w.configure(state="normal" if self._period_var.get() == "semanal" else "disabled")

    def _build_horario(self, parent):
        f = self._section(parent, "Horário de execução")
        row = ctk.CTkFrame(f, fg_color="transparent")
        row.pack(padx=12, pady=10)

        ctk.CTkLabel(row, text="Hora:", font=("Segoe UI", 12)).pack(side="left", padx=(8, 4))
        self._hora_entry = ctk.CTkEntry(row, width=56, placeholder_text="02")
        self._hora_entry.pack(side="left")
        ctk.CTkLabel(row, text=":", font=("Segoe UI", 14, "bold")).pack(side="left", padx=4)
        self._minuto_entry = ctk.CTkEntry(row, width=56, placeholder_text="00")
        self._minuto_entry.pack(side="left")

    def _build_bancos(self, parent):
        f = self._section(parent, "Bancos")
        inner = ctk.CTkFrame(f, fg_color="transparent")
        inner.pack(padx=12, pady=(10, 4), fill="x")

        self._bancos_modo_var = ctk.StringVar(value="todos")
        ctk.CTkRadioButton(inner, text="Todos os bancos registrados", variable=self._bancos_modo_var,
                           value="todos", command=self._toggle_bancos_modo).pack(side="left", padx=16)
        ctk.CTkRadioButton(inner, text="Selecionar manualmente", variable=self._bancos_modo_var,
                           value="fixo", command=self._toggle_bancos_modo).pack(side="left", padx=16)

        # Opção "incluir novos automaticamente" (só visível no modo "todos")
        self._incluir_novos_frame = ctk.CTkFrame(f, fg_color="transparent")
        self._incluir_novos_frame.pack(padx=12, pady=(0, 4), fill="x")
        self._incluir_novos_var = ctk.BooleanVar(value=True)
        ctk.CTkCheckBox(
            self._incluir_novos_frame,
            text="Incluir novos bancos automaticamente",
            variable=self._incluir_novos_var,
        ).pack(padx=16, anchor="w")

        # Lista de bancos (modo fixo)
        self._bancos_lista_frame = ctk.CTkFrame(f, fg_color="transparent")
        self._bancos_lista_frame.pack(padx=12, pady=(0, 10), fill="x")
        ctk.CTkLabel(self._bancos_lista_frame, text="Selecione os bancos:", font=("Segoe UI", 11)).pack(anchor="w", padx=8)
        self._bancos_scroll = ctk.CTkScrollableFrame(self._bancos_lista_frame, height=160)
        self._bancos_scroll.pack(fill="x", padx=8, pady=4)
        self._banco_vars: dict[str, ctk.BooleanVar] = {}
        self._carregar_bancos_disponiveis()

        self._toggle_bancos_modo()

    def _carregar_bancos_disponiveis(self):
        for w in self._bancos_scroll.winfo_children():
            w.destroy()
        self._banco_vars.clear()

        sistemas = []
        if self._gfsis_var.get():
            sistemas.append("gfsis")
        if self._controle_var.get():
            sistemas.append("controle")

        bancos_vistos = set()
        for sistema in sistemas:
            for entry in idb_db.listar_bancos_com_versao(sistema):
                banco = entry["banco"]
                if banco not in bancos_vistos:
                    bancos_vistos.add(banco)
                    var = ctk.BooleanVar(value=False)
                    self._banco_vars[banco] = var
                    ctk.CTkCheckBox(self._bancos_scroll, text=banco, variable=var).pack(anchor="w", padx=8, pady=2)

        if not bancos_vistos:
            ctk.CTkLabel(self._bancos_scroll, text="(nenhum banco registrado)", text_color="gray").pack()

    def _toggle_bancos_modo(self):
        modo = self._bancos_modo_var.get()
        if modo == "todos":
            self._incluir_novos_frame.pack(padx=12, pady=(0, 4), fill="x")
            self._bancos_lista_frame.pack_forget()
        else:
            self._incluir_novos_frame.pack_forget()
            self._carregar_bancos_disponiveis()
            self._bancos_lista_frame.pack(padx=12, pady=(0, 10), fill="x")

    def _build_ativo(self, parent):
        f = self._section(parent, "Status")
        row = ctk.CTkFrame(f, fg_color="transparent")
        row.pack(padx=12, pady=10)
        self._ativo_var = ctk.BooleanVar(value=True)
        ctk.CTkSwitch(row, text="Ativar job ao criar", variable=self._ativo_var).pack(padx=16)

    # ── Preencher ao editar ───────────────────────────────────────────────────

    def _preencher(self, job: dict):
        self._nome_entry.insert(0, job["nome"])

        sistemas = json.loads(job["sistemas"])
        self._gfsis_var.set("gfsis" in sistemas)
        self._controle_var.set("controle" in sistemas)

        modalidades = json.loads(job["modalidades"])
        self._prox_var.set("proximaversao" in modalidades)
        self._scripts_var.set("scripts" in modalidades)

        self._period_var.set(job["periodicidade"])
        if job["dia_semana"] is not None:
            self._dia_var.set(job["dia_semana"])
        self._toggle_dia_semana()

        self._hora_entry.insert(0, f"{job['hora']:02d}")
        self._minuto_entry.insert(0, f"{job['minuto']:02d}")

        self._bancos_modo_var.set(job["bancos_modo"])
        self._incluir_novos_var.set(True)
        if job["bancos_modo"] == "fixo" and job.get("bancos_lista"):
            bancos_selecionados = set(json.loads(job["bancos_lista"]))
            self._toggle_bancos_modo()
            for banco, var in self._banco_vars.items():
                var.set(banco in bancos_selecionados)
        else:
            self._toggle_bancos_modo()

        self._ativo_var.set(bool(job["ativo"]))

    # ── Validação e salvamento ────────────────────────────────────────────────

    def _erro(self, msg: str):
        self._status_label.configure(text=msg)

    def _salvar(self):
        self._status_label.configure(text="")

        nome = self._nome_entry.get().strip()
        if not nome:
            self._erro("Informe o nome do job.")
            return

        sistemas = []
        if self._gfsis_var.get():
            sistemas.append("gfsis")
        if self._controle_var.get():
            sistemas.append("controle")
        if not sistemas:
            self._erro("Selecione ao menos um sistema.")
            return

        modalidades = []
        if self._prox_var.get():
            modalidades.append("proximaversao")
        if self._scripts_var.get():
            modalidades.append("scripts")
        if not modalidades:
            self._erro("Selecione ao menos uma modalidade.")
            return

        periodicidade = self._period_var.get()
        dia_semana = self._dia_var.get() if periodicidade == "semanal" else None

        try:
            hora = int(self._hora_entry.get().strip())
            minuto = int(self._minuto_entry.get().strip())
            if not (0 <= hora <= 23 and 0 <= minuto <= 59):
                raise ValueError
        except ValueError:
            self._erro("Horário inválido. Use 00–23 e 00–59.")
            return

        bancos_modo = self._bancos_modo_var.get()
        bancos_lista = None
        if bancos_modo == "fixo":
            bancos_lista = [b for b, var in self._banco_vars.items() if var.get()]
            if not bancos_lista:
                self._erro("Selecione ao menos um banco.")
                return
        elif bancos_modo == "todos" and not self._incluir_novos_var.get():
            # Modo "todos" mas sem incluir novos: congela a lista atual
            bancos_lista = [e["banco"] for s in sistemas for e in idb_db.listar_bancos_com_versao(s)]
            bancos_modo = "fixo"

        ativo = self._ativo_var.get()

        try:
            from src import jobs as jobs_mod
            if self._job_id:
                # Edição: atualiza DB e recria task
                idb_db.atualizar_job(
                    self._job_id,
                    nome=nome,
                    sistemas=json.dumps(sistemas),
                    modalidades=json.dumps(modalidades),
                    periodicidade=periodicidade,
                    dia_semana=dia_semana,
                    hora=hora,
                    minuto=minuto,
                    bancos_modo=bancos_modo,
                    bancos_lista=json.dumps(bancos_lista) if bancos_lista else None,
                    ativo=1 if ativo else 0,
                )
                from src import winscheduler
                try:
                    if winscheduler.task_existe(self._job_id):
                        winscheduler.deletar_task(self._job_id)
                    if ativo:
                        winscheduler.criar_task(self._job_id, hora, minuto, periodicidade, dia_semana)
                except Exception as e:
                    self._erro(f"Task Scheduler: {e}")
                    return
            else:
                jobs_mod.criar_job(
                    nome=nome,
                    sistemas=sistemas,
                    modalidades=modalidades,
                    periodicidade=periodicidade,
                    hora=hora,
                    minuto=minuto,
                    bancos_modo=bancos_modo,
                    bancos_lista=bancos_lista,
                    dia_semana=dia_semana,
                    ativo=ativo,
                )
        except Exception as e:
            self._erro(f"Erro ao salvar: {e}")
            return

        self._on_save()
