"""
Painel de log dividido:
  Esquerda — SQL enviado ao banco (conteúdo dos arquivos executados)
  Direita  — Resultado do PostgreSQL, colorido por tipo de resposta
"""
import re
import tkinter as tk
import customtkinter as ctk


class SplitLogPanel(ctk.CTkFrame):

    _CORES = {
        "ok":    "#4caf50",
        "error": "#f44336",
        "query": "#42a5f5",
        "info":  "#9e9e9e",
    }

    _PALETA = {
        "Dark": {
            "frame":  "#111111",
            "sql_fg": "#cccccc",
            "res_fg": "#9e9e9e",
            "cursor": "#cccccc",
            "paned":  "#2b2b2b",
        },
        "Light": {
            "frame":  "#f5f5f5",
            "sql_fg": "#1a1a1a",
            "res_fg": "#444444",
            "cursor": "#1a1a1a",
            "paned":  "#cccccc",
        },
    }

    def __init__(self, parent, **kwargs):
        super().__init__(parent, fg_color="transparent", **kwargs)
        self._paned = tk.PanedWindow(
            self,
            orient="horizontal",
            sashwidth=5,
            sashrelief="flat",
            handlesize=0,
            bd=0,
        )
        self._paned.pack(fill="both", expand=True)
        self._build_sql()
        self._build_resultado()
        self._apply_theme(ctk.get_appearance_mode())
        root = self.winfo_toplevel()
        self._theme_bind_id = root.bind("<<ThemeChanged>>", self._on_theme_changed, add="+")
        self.bind("<Destroy>", self._on_destroy)

    # ── Construção dos painéis ────────────────────────────────────────────────

    def _build_sql(self):
        self._sql_frame = ctk.CTkFrame(self._paned, fg_color=("gray92", "#111111"), corner_radius=6)

        ctk.CTkLabel(
            self._sql_frame, text="SQL", font=("Segoe UI", 11, "bold"), text_color="#555555"
        ).pack(anchor="w", padx=8, pady=(4, 0))

        sb = tk.Scrollbar(self._sql_frame)
        sb.pack(side="right", fill="y")

        self._sql_box = tk.Text(
            self._sql_frame,
            state="disabled",
            font=("Consolas", 11),
            relief="flat", bd=0,
            wrap="none",
            padx=8, pady=4,
            yscrollcommand=sb.set,
        )
        sb.configure(command=self._sql_box.yview)
        self._sql_box.pack(fill="both", expand=True)
        self._paned.add(self._sql_frame, stretch="always", minsize=120)

    def _build_resultado(self):
        self._res_frame = ctk.CTkFrame(self._paned, fg_color=("gray92", "#111111"), corner_radius=6)

        ctk.CTkLabel(
            self._res_frame, text="Resultado", font=("Segoe UI", 11, "bold"), text_color="#555555"
        ).pack(anchor="w", padx=8, pady=(4, 0))

        sb = tk.Scrollbar(self._res_frame)
        sb.pack(side="right", fill="y")

        self._res_box = tk.Text(
            self._res_frame,
            state="disabled",
            font=("Consolas", 11),
            relief="flat", bd=0,
            wrap="word",
            padx=8, pady=4,
            yscrollcommand=sb.set,
        )
        for tag, cor in self._CORES.items():
            self._res_box.tag_configure(tag, foreground=cor)
        sb.configure(command=self._res_box.yview)
        self._res_box.pack(fill="both", expand=True)
        self._paned.add(self._res_frame, stretch="always", minsize=120)

    def _on_theme_changed(self, event=None):
        self._apply_theme(ctk.get_appearance_mode())

    def _on_destroy(self, event=None):
        try:
            self.winfo_toplevel().unbind("<<ThemeChanged>>", self._theme_bind_id)
        except Exception:
            pass

    def _apply_theme(self, mode: str):
        p = self._PALETA.get(mode, self._PALETA["Dark"])
        self._paned.configure(bg=p["paned"])
        self._sql_box.configure(bg=p["frame"], fg=p["sql_fg"], insertbackground=p["cursor"])
        self._res_box.configure(bg=p["frame"], fg=p["res_fg"])

    # ── API pública ───────────────────────────────────────────────────────────

    def log_sql(self, msg: str):
        """Envia conteúdo SQL para o painel esquerdo."""
        self._append(self._sql_box, msg.rstrip() + "\n\n")

    def log_result(self, msg: str):
        """Envia resultado para o painel direito com cor automática."""
        self._append(self._res_box, msg + "\n", _detectar_tag(msg))

    def log(self, msg: str):
        """Compatibilidade com LogPanel — rota para o painel de resultado."""
        self.log_result(msg)

    def clear(self):
        for box in (self._sql_box, self._res_box):
            box.configure(state="normal")
            box.delete("1.0", "end")
            box.configure(state="disabled")

    # ── Interno ───────────────────────────────────────────────────────────────

    def _append(self, box: tk.Text, text: str, tag: str | None = None):
        box.configure(state="normal")
        if tag:
            box.insert("end", text, tag)
        else:
            box.insert("end", text)
        box.see("end")
        box.configure(state="disabled")


# ── Detecção de cor ───────────────────────────────────────────────────────────

def _detectar_tag(msg: str) -> str:
    s = msg.strip()
    if not s:
        return "info"
    # Erros do PostgreSQL ou psql
    if re.match(r"^(ERROR|FATAL|psql:\s*error)", s, re.I):
        return "error"
    if re.match(r"^NOTICE:", s, re.I):
        return "info"
    # Códigos de comando DDL/DML aceitos pelo servidor
    if re.match(
        r"^(CREATE|ALTER|DROP|INSERT|UPDATE|DELETE|SELECT|DO|BEGIN|COMMIT|"
        r"GRANT|REVOKE|TRUNCATE|COPY|SET|VACUUM|ANALYZE|REINDEX)\b",
        s, re.I,
    ):
        return "ok"
    # Contagem de linhas retornadas
    if re.match(r"^\(\d+", s) or re.search(r"\d+\s+row", s, re.I):
        return "query"
    # Mensagens do próprio sistema
    if re.search(r"\bOK\b|—\s*OK|✓|sucesso|atualiz", s, re.I):
        return "ok"
    if re.search(r"\bERRO\b|falh", s, re.I):
        return "error"
    return "info"
