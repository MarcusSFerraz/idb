"""
Barra de progresso indeterminada para operações longas (restore de 60GB+).
"""
import customtkinter as ctk


class ProgressBar(ctk.CTkFrame):
    def __init__(self, parent, **kwargs):
        super().__init__(parent, fg_color="transparent", **kwargs)

        self._label = ctk.CTkLabel(self, text="", anchor="w", font=("Segoe UI", 12))
        self._label.pack(fill="x")

        self._bar = ctk.CTkProgressBar(self, mode="indeterminate")
        self._bar.pack(fill="x", pady=(2, 0))
        self._bar.set(0)

        self._running = False

    def start(self, mensagem: str = "Aguarde..."):
        self._label.configure(text=mensagem)
        self._bar.start()
        self._running = True

    def stop(self, mensagem: str = ""):
        self._bar.stop()
        self._bar.set(0)
        self._label.configure(text=mensagem)
        self._running = False

    def set_message(self, mensagem: str):
        self._label.configure(text=mensagem)
