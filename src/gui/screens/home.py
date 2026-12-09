"""
Tela inicial: seleção de banco e sistema, ponto de entrada para as operações.
"""
import customtkinter as ctk
from src import db as idb_db
from src.engine import spreadsheet


class HomeScreen(ctk.CTkFrame):
    def __init__(self, parent, on_open_banco, **kwargs):
        super().__init__(parent, fg_color="transparent", **kwargs)
        self._on_open_banco = on_open_banco
        self._sugestao_atual: dict | None = None
        self._build()

    def _build(self):
        ctk.CTkLabel(self, text="IDB — Instance Database", font=("Segoe UI", 22, "bold")).pack(
            anchor="w", padx=24, pady=(24, 4)
        )
        ctk.CTkLabel(
            self,
            text="Informe o nome do banco e selecione o sistema para começar.",
            font=("Segoe UI", 13),
            text_color="gray",
        ).pack(anchor="w", padx=24, pady=(0, 24))

        # Formulário
        form = ctk.CTkFrame(self, corner_radius=10)
        form.pack(fill="x", padx=24, pady=(0, 16))

        ctk.CTkLabel(form, text="Nome do banco", font=("Segoe UI", 13, "bold")).pack(
            anchor="w", padx=16, pady=(16, 2)
        )
        ctk.CTkLabel(
            form,
            text='Parte após "gestaofacil_" (ex: syngular, cliente_a)',
            font=("Segoe UI", 11),
            text_color="gray",
        ).pack(anchor="w", padx=16)

        self._banco_entry = ctk.CTkEntry(form, font=("Consolas", 13), height=36)
        self._banco_entry.pack(fill="x", padx=16, pady=(4, 0))
        self._banco_entry.insert(0, idb_db.get_last_db())
        self._banco_entry.bind("<KeyRelease>", self._on_key)
        self._banco_entry.bind("<Return>", lambda _: self._abrir())

        # Sugestão da planilha
        self._sug_label = ctk.CTkLabel(
            form,
            text="",
            font=("Segoe UI", 11),
            text_color="#4a9eff",
            cursor="hand2",
        )
        self._sug_label.pack(anchor="w", padx=16, pady=(2, 0))
        self._sug_label.bind("<Button-1>", self._aceitar_sugestao)

        ctk.CTkLabel(form, text="Sistema", font=("Segoe UI", 13, "bold")).pack(
            anchor="w", padx=16, pady=(12, 2)
        )

        self._sistema_var = ctk.StringVar(value="gfsis")
        radio_frame = ctk.CTkFrame(form, fg_color="transparent")
        radio_frame.pack(anchor="w", padx=16, pady=(0, 16))
        ctk.CTkRadioButton(radio_frame, text="gfsis (certificado)", variable=self._sistema_var, value="gfsis").pack(side="left", padx=(0, 16))
        ctk.CTkRadioButton(radio_frame, text="gfsiscontrole", variable=self._sistema_var, value="controle").pack(side="left")

        ctk.CTkButton(
            form,
            text="Gerenciar banco →",
            command=self._abrir,
            height=40,
            font=("Segoe UI", 13, "bold"),
        ).pack(fill="x", padx=16, pady=(0, 16))

        # Bancos recentes
        bancos_gfsis = idb_db.listar_bancos_com_versao("gfsis")
        bancos_controle = idb_db.listar_bancos_com_versao("controle")
        if bancos_gfsis or bancos_controle:
            ctk.CTkLabel(self, text="Bancos com histórico", font=("Segoe UI", 14, "bold")).pack(
                anchor="w", padx=24, pady=(8, 4)
            )
            scroll = ctk.CTkScrollableFrame(self, height=200)
            scroll.pack(fill="x", padx=24)

            for entry in (bancos_gfsis + bancos_controle)[:30]:
                from src.engine.migrations import versao_para_display
                versao_txt = versao_para_display(entry["ultima_migracao"])
                sistema = entry.get("sistema", "gfsis")
                row = ctk.CTkFrame(scroll, fg_color="transparent")
                row.pack(fill="x", pady=2)
                ctk.CTkButton(
                    row,
                    text=f"gestaofacil_{entry['banco']}",
                    font=("Consolas", 12),
                    anchor="w",
                    fg_color="transparent",
                    text_color=("#0070f3", "#4a9eff"),
                    hover_color=("#e8f0fe", "#1a2744"),
                    command=lambda b=entry["banco"], s=sistema: self._abrir_direto(b, s),
                ).pack(side="left")
                ctk.CTkLabel(row, text=f"{sistema} · {versao_txt}", font=("Segoe UI", 11), text_color="gray").pack(side="left", padx=8)

    def _on_key(self, _event=None):
        query = self._banco_entry.get().strip()
        if not query:
            self._sug_label.configure(text="")
            return
        try:
            sug = spreadsheet.buscar_sugestao(query)
        except Exception:
            sug = None

        if sug:
            tipo = "Correspondência exata" if sug["tipo"] == "exact" else "Sugestão"
            self._sugestao_atual = sug
            self._sug_label.configure(
                text=f"  ↳ {tipo}: BD {sug['banco']} — {sug['instancia']} (clique para aceitar)"
            )
        else:
            self._sugestao_atual = None
            self._sug_label.configure(text="")

    def _aceitar_sugestao(self, _event=None):
        if self._sugestao_atual:
            self._banco_entry.delete(0, "end")
            self._banco_entry.insert(0, self._sugestao_atual["instancia"])
            self._sug_label.configure(text="")

    def _abrir(self):
        banco = self._banco_entry.get().strip()
        if not banco:
            return
        self._on_open_banco(banco, self._sistema_var.get())

    def _abrir_direto(self, banco: str, sistema: str):
        self._banco_entry.delete(0, "end")
        self._banco_entry.insert(0, banco)
        self._sistema_var.set(sistema)
        self._on_open_banco(banco, sistema)
