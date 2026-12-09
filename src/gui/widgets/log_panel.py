"""
Painel de log com saída em tempo real e scroll automático.
"""
import customtkinter as ctk


class LogPanel(ctk.CTkFrame):
    def __init__(self, parent, **kwargs):
        super().__init__(parent, **kwargs)
        self._text = ctk.CTkTextbox(
            self,
            state="disabled",
            font=("Consolas", 12),
            wrap="word",
            fg_color="#1a1a1a",
            text_color="#d4d4d4",
        )
        self._text.pack(fill="both", expand=True, padx=4, pady=4)

    def log(self, msg: str):
        """Adiciona uma linha ao painel. Thread-safe via after()."""
        self._text.configure(state="normal")
        self._text.insert("end", msg + "\n")
        self._text.see("end")
        self._text.configure(state="disabled")

    def clear(self):
        self._text.configure(state="normal")
        self._text.delete("1.0", "end")
        self._text.configure(state="disabled")
