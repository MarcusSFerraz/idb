"""
Tela de gerenciamento de banco: restaurar, migrations, scripts, configurar.
Todas as operações longas rodam em thread separada para não travar a GUI.
"""
import threading
import customtkinter as ctk
from pathlib import Path

from src import config, db as idb_db
from src.engine import postgres, migrations, wildfly, hosts, spreadsheet
from src.engine.spreadsheet import buscar_sugestao
from src.gui.widgets.date_entry import DateEntry
from src.gui.widgets.split_log_panel import SplitLogPanel
from src.gui.widgets.progress import ProgressBar


class ManageDbScreen(ctk.CTkFrame):
    def __init__(self, parent, dbname: str, sistema: str, **kwargs):
        super().__init__(parent, fg_color="transparent", **kwargs)
        self._dbname = dbname
        self._sistema = sistema
        self._full_dbname = f"gestaofacil_{dbname}"
        self._running = False
        self._build()

    def _build(self):
        # Cabeçalho
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", padx=16, pady=(16, 8))

        ctk.CTkLabel(
            header,
            text=f"gestaofacil_{self._dbname}",
            font=("Segoe UI", 18, "bold"),
        ).pack(side="left")

        badge_color = "#2d6a4f" if self._sistema == "gfsis" else "#1d3a6e"
        ctk.CTkLabel(
            header,
            text=self._sistema,
            font=("Segoe UI", 11),
            fg_color=badge_color,
            corner_radius=4,
            padx=8,
            pady=2,
        ).pack(side="left", padx=8)

        versao = idb_db.get_versao(self._dbname, self._sistema)
        self._versao_label = ctk.CTkLabel(
            header,
            text=f"Última migration: {migrations.versao_para_display(versao)}",
            font=("Segoe UI", 11),
            text_color="gray",
        )
        self._versao_label.pack(side="right")

        # Ações
        btn_frame = ctk.CTkFrame(self, fg_color="transparent")
        btn_frame.pack(fill="x", padx=16, pady=8)

        acoes = [
            ("Recriar banco",                   lambda: self._selecionar(self._recriar,    bd=True, backup_data=True)),
            ("Aplicar homologação",             lambda: self._executar_direto(self._homologar)),
            ("Migrations (próxima-versão)",     lambda: self._selecionar(self._migrations, mig_data=True)),
            ("Scripts da semana (GFSIS-*.sql)", lambda: self._executar_direto(self._scripts)),
            ("Configurar WildFly + hosts",      lambda: self._executar_direto(self._configurar)),
        ]
        for label, cmd in acoes:
            ctk.CTkButton(btn_frame, text=label, command=cmd, height=36, anchor="w").pack(fill="x", pady=3)

        # Container de inputs (posição fixa; filhos aparecem/somem conforme a operação)
        self._inputs_container = ctk.CTkFrame(self, fg_color="transparent")
        self._inputs_container.pack(fill="x", padx=16)

        # Linha: BD no servidor
        self._row_bd = ctk.CTkFrame(self._inputs_container, fg_color="transparent")
        ctk.CTkLabel(self._row_bd, text="BD no servidor:", font=("Segoe UI", 12)).pack(side="left")
        self._bd_entry = ctk.CTkEntry(self._row_bd, width=60, font=("Consolas", 12), placeholder_text="ex: 5")
        self._bd_entry.pack(side="left", padx=8)
        self._bd_hint = ctk.CTkLabel(self._row_bd, text="", font=("Segoe UI", 10), text_color="gray")
        self._bd_hint.pack(side="left")

        # Linha: Data do backup
        self._row_backup_data = ctk.CTkFrame(self._inputs_container, fg_color="transparent")
        ctk.CTkLabel(self._row_backup_data, text="Data do backup:", font=("Segoe UI", 12)).pack(side="left")
        self._backup_data_entry = DateEntry(self._row_backup_data, width=130, font=("Consolas", 12), placeholder_text="DD/MM/AAAA")
        self._backup_data_entry.pack(side="left", padx=8)

        # Linha: Data base migrations
        self._row_mig_data = ctk.CTkFrame(self._inputs_container, fg_color="transparent")
        ctk.CTkLabel(self._row_mig_data, text="Data base:", font=("Segoe UI", 12)).pack(side="left")
        self._data_entry = DateEntry(self._row_mig_data, width=130, font=("Consolas", 12), placeholder_text="DD/MM/AAAA")
        self._data_entry.pack(side="left", padx=8)
        self._mig_data_hint = ctk.CTkLabel(self._row_mig_data, text="", font=("Segoe UI", 10), text_color="gray")
        self._mig_data_hint.pack(side="left")

        # Botão Executar (aparece somente quando há inputs a preencher)
        self._btn_executar = ctk.CTkButton(
            self._inputs_container,
            text="Executar",
            height=36,
            fg_color="#1565c0",
            hover_color="#0d47a1",
            command=self._executar_op,
        )

        self._op_pending = None
        self._preencer_bd_cache()
        self._preencher_mig_data_cache()

        # Progresso
        self._progress = ProgressBar(self)
        self._progress.pack(fill="x", padx=16, pady=(8, 4))

        # Log dividido
        self._log_panel = SplitLogPanel(self)
        self._log_panel.pack(fill="both", expand=True, padx=16, pady=(0, 16))

    def _log(self, msg: str):
        self.after(0, lambda m=msg: self._log_panel.log_result(m))

    def _log_sql(self, msg: str):
        self.after(0, lambda m=msg: self._log_panel.log_sql(m))

    def _start_op(self, mensagem: str, fn):
        if self._running:
            return
        self._running = True
        self._log_panel.clear()
        self._progress.start(mensagem)
        t = threading.Thread(target=self._run_op, args=(fn,), daemon=True)
        t.start()

    def _selecionar(self, fn, bd=False, backup_data=False, mig_data=False):
        """Exibe apenas os inputs necessários para a operação e aguarda Executar."""
        self._op_pending = fn
        self._row_bd.pack_forget()
        self._row_backup_data.pack_forget()
        self._row_mig_data.pack_forget()
        self._btn_executar.pack_forget()
        if bd:
            self._row_bd.pack(fill="x", pady=(8, 4))
        if backup_data:
            self._row_backup_data.pack(fill="x", pady=(0, 4))
        if mig_data:
            self._row_mig_data.pack(fill="x", pady=(8, 4))
        self._btn_executar.pack(fill="x", pady=(4, 8))

    def _executar_direto(self, fn):
        """Operações sem inputs: esconde tudo e roda imediatamente."""
        self._limpar_selecao()
        fn()

    def _executar_op(self):
        if self._op_pending:
            self._op_pending()

    def _limpar_selecao(self):
        self._op_pending = None
        self._row_bd.pack_forget()
        self._row_backup_data.pack_forget()
        self._row_mig_data.pack_forget()
        self._btn_executar.pack_forget()

    def _run_op(self, fn):
        try:
            fn()
        except Exception as e:
            self._log(f"ERRO: {e}")
        finally:
            self._running = False
            self.after(0, self._progress.stop)
            self.after(0, self._limpar_selecao)
            self._atualizar_versao()

    def _atualizar_versao(self):
        versao = idb_db.get_versao(self._dbname, self._sistema)
        versao_txt = migrations.versao_para_display(versao)
        self.after(0, lambda: self._versao_label.configure(text=f"Última migration: {versao_txt}"))

    # ── Operações ─────────────────────────────────────────────────────────────

    def _recriar(self):
        bd_num = self._bd_entry.get().strip()
        data_backup = self._backup_data_entry.get().strip()

        def op():
            from src.engine import ssh as engine_ssh
            pasta = self._backup_pasta()
            arquivo = postgres.encontrar_backup_local(
                pasta,
                self._full_dbname,
                1 if self._sistema == "gfsis" else 2,
            )
            if not arquivo:
                if not bd_num:
                    self._log(f"Nenhum backup local em {pasta}.")
                    self._log("Preencha 'BD no servidor' para baixar via SSH.")
                    return
                # Converte DD/MM/AAAA → YYYYMMDD para o SSH, ou usa vazio
                data_num = ""
                if data_backup and len(data_backup) == 10:
                    partes = data_backup.split("/")
                    data_num = f"{partes[2]}-{partes[1]}-{partes[0]}"
                try:
                    self._log(f"Baixando backup do servidor (BD {bd_num})...")
                    arquivo = engine_ssh.obter_backup(
                        bd_num=bd_num,
                        data=data_num,
                        full_dbname=self._full_dbname,
                        pasta_local=pasta,
                        log=self._log,
                    )
                except engine_ssh.SSHError as e:
                    self._log(f"ERRO SSH: {e}")
                    return

            update_file = self._homolog_path()
            postgres.recriar_banco(
                self._full_dbname, arquivo,
                update_file if update_file and update_file.exists() else None,
                log=self._log,
                log_sql=self._log_sql,
            )
            idb_db.set_last_db(self._dbname)
        self._start_op(f"Recriando {self._full_dbname}...", op)

    def _homologar(self):
        def op():
            hom = self._homolog_path()
            if not hom or not hom.exists():
                self._log(f"Arquivo de homologação não encontrado: {hom}")
                return
            postgres.run_sql_file(self._full_dbname, hom, log=self._log, log_sql=self._log_sql)
            self._log_sql("\n--- Configuração de homologação feita com sucesso\n")
            self._log("--- Configuração de homologação feita com sucesso")
        self._start_op("Aplicando homologação...", op)

    def _migrations(self):
        data_input = self._data_entry.get().strip()
        versao_stored = idb_db.get_versao(self._dbname, self._sistema)
        try:
            if data_input:
                data_base = migrations.data_para_num(data_input)
            elif versao_stored:
                data_base = versao_stored
            else:
                self._log("Informe uma data base no campo acima.")
                return
        except ValueError as e:
            self._log(str(e))
            return

        def op():
            migrations.aplicar_proximaversao(
                self._dbname, self._full_dbname,
                self._sistema, data_base, log=self._log,
                log_sql=self._log_sql,
            )
        self._start_op("Aplicando migrations...", op)

    def _scripts(self):
        def op():
            migrations.aplicar_scripts_semana(self._full_dbname, self._sistema, log=self._log, log_sql=self._log_sql)
        self._start_op("Aplicando scripts da semana...", op)

    def _configurar(self):
        def op():
            try:
                wildfly.configurar_datasource(self._dbname, self._sistema, log=self._log)
            except wildfly.WildflyError as e:
                self._log(f"WildFly: {e}")
            try:
                hosts.configurar_host(self._dbname, log=self._log)
            except hosts.HostsError as e:
                self._log(f"Hosts: {e}")
        self._start_op("Configurando WildFly e hosts...", op)

    def _preencer_bd_cache(self):
        """Busca o BD no cache da planilha e pré-preenche o campo se encontrar."""
        try:
            if idb_db.cache_planilha_count() == 0:
                self._bd_hint.configure(text="✗  Planilha não configurada", text_color="#e53935")
                return
            sugestao = buscar_sugestao(self._dbname)
        except Exception:
            self._bd_hint.configure(text="✗  Planilha não configurada", text_color="#e53935")
            return
        if not sugestao:
            return
        self._bd_entry.insert(0, sugestao["banco"])
        tipo = "✓ exato" if sugestao["tipo"] == "exact" else f"≈ {sugestao['instancia']}"
        self._bd_hint.configure(text=f"(planilha: {tipo})", text_color="gray")

    def _preencher_mig_data_cache(self):
        """Pré-preenche o campo Data base com a última migration registrada para este banco."""
        versao = idb_db.get_versao(self._dbname, self._sistema)
        if not versao or len(versao) != 8 or not versao.isdigit():
            # Sem histórico ou versão baseada em hash — deixa vazio
            return
        # Converte AAAAMMDD → DD/MM/AAAA
        dd_mm_aaaa = f"{versao[6:8]}/{versao[4:6]}/{versao[0:4]}"
        self._data_entry.set(dd_mm_aaaa)
        self._mig_data_hint.configure(
            text="(pré-preenchido — última atualização registrada)",
            text_color="#78909c",
        )

    # ── Helpers ───────────────────────────────────────────────────────────────

    def _backup_pasta(self) -> Path:
        from src.paths import APP_DIR
        return APP_DIR / "data" / "backup" / ("certificado" if self._sistema == "gfsis" else "controle")

    def _homolog_path(self) -> Path | None:
        raw = config.homolog_gfsis() if self._sistema == "gfsis" else config.homolog_controle()
        if not raw:
            return None
        import re
        m = re.match(r"^/([a-zA-Z])/(.+)$", raw)
        if m:
            return Path(f"{m.group(1).upper()}:/{m.group(2)}")
        return Path(raw)
