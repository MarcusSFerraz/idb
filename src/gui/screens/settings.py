"""
Tela de configuração: lê e salva o .env.
"""
import threading
import customtkinter as ctk
from src import config
from src.engine import spreadsheet


class SettingsScreen(ctk.CTkScrollableFrame):
    def __init__(self, parent, **kwargs):
        super().__init__(parent, **kwargs)
        self._entries: dict[str, ctk.CTkEntry] = {}
        self._build()

    def _build(self):
        ctk.CTkLabel(self, text="Configurações", font=("Segoe UI", 18, "bold")).pack(
            anchor="w", padx=16, pady=(16, 8)
        )
        ctk.CTkLabel(
            self,
            text="Edite os valores abaixo e clique em Salvar. As alterações são gravadas no arquivo .env.",
            font=("Segoe UI", 12),
            text_color="gray",
            wraplength=600,
            justify="left",
        ).pack(anchor="w", padx=16, pady=(0, 16))

        valores_atuais = config.load()

        for key, label in config.KNOWN_KEYS:
            frame = ctk.CTkFrame(self, fg_color="transparent")
            frame.pack(fill="x", padx=16, pady=4)

            ctk.CTkLabel(frame, text=label, font=("Segoe UI", 12), anchor="w").pack(
                fill="x"
            )
            is_senha = "senha" in label.lower() or "pass" in key.lower()
            is_excel = key == "EXCEL_PATH"

            input_row = ctk.CTkFrame(frame, fg_color="transparent")
            input_row.pack(fill="x", pady=(2, 0))

            entry = ctk.CTkEntry(
                input_row,
                show="*" if is_senha else "",
                font=("Consolas", 12),
                height=32,
            )
            entry.insert(0, valores_atuais.get(key, ""))
            entry.pack(side="left", fill="x", expand=True)

            if is_excel:
                ctk.CTkButton(
                    input_row,
                    text="Processar",
                    width=100,
                    height=32,
                    fg_color="#1e7e34",
                    hover_color="#155724",
                    command=lambda e=entry: self._processar_planilha(e),
                ).pack(side="left", padx=(8, 0))

            self._entries[key] = entry

        btn_frame = ctk.CTkFrame(self, fg_color="transparent")
        btn_frame.pack(fill="x", padx=16, pady=16)

        ctk.CTkButton(
            btn_frame,
            text="Salvar",
            command=self._salvar,
            width=120,
            height=36,
        ).pack(side="left")

        self._status = ctk.CTkLabel(btn_frame, text="", font=("Segoe UI", 12))
        self._status.pack(side="left", padx=12)

    def _processar_planilha(self, entry: ctk.CTkEntry):
        # Salva o path atual antes de processar
        path = entry.get().strip()
        if path:
            config.save("EXCEL_PATH", path)

        self._status.configure(text="Processando planilha...", text_color="gray")

        def run():
            try:
                n = spreadsheet.construir_cache()
                self.after(0, lambda: self._status.configure(
                    text=f"Planilha processada — {n} instâncias carregadas.", text_color="green"
                ))
            except spreadsheet.SpreadsheetError as e:
                self.after(0, lambda err=str(e): self._status.configure(
                    text=f"Erro: {err}", text_color="#e53935"
                ))
            self.after(5000, lambda: self._status.configure(text=""))

        threading.Thread(target=run, daemon=True).start()

    def _salvar(self):
        novos = {k: e.get() for k, e in self._entries.items()}
        config.save_all(novos)
        self._status.configure(text="Salvo com sucesso.", text_color="green")
        self.after(3000, lambda: self._status.configure(text=""))
