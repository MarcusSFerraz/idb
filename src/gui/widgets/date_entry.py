"""
Campo de entrada com máscara automática DD/MM/AAAA.
  - Aceita apenas dígitos; barras são inseridas automaticamente
  - BackSpace na posição de '/' recua e apaga o dígito anterior
  - Ctrl+C / Ctrl+V funcionam normalmente (paste é normalizado)
"""
import customtkinter as ctk


class DateEntry(ctk.CTkEntry):

    def __init__(self, master, **kwargs):
        self._dvar = ctk.StringVar()
        super().__init__(master, textvariable=self._dvar, **kwargs)
        self._updating = False
        self._dvar.trace_add("write", self._normalizar)
        self._entry.bind("<KeyPress>", self._filtrar_tecla, add="+")
        self._entry.bind("<BackSpace>", self._backspace, add="+")

    # ── Normalização ──────────────────────────────────────────────────────────

    def _normalizar(self, *_):
        if self._updating:
            return
        self._updating = True
        try:
            inner = self._entry
            raw = self._dvar.get()
            digits = "".join(c for c in raw if c.isdigit())[:8]
            masked = _aplicar_mascara(digits)
            if masked != raw:
                self._dvar.set(masked)
                # Adia o reposicionamento para depois que o evento de teclado
                # terminar de ser processado pelo tkinter (evita ser sobrescrito)
                target = _pos_mascara(len(digits))
                inner.after(0, lambda p=target: inner.icursor(p))
        finally:
            self._updating = False

    # ── Filtros de teclado ────────────────────────────────────────────────────

    def _filtrar_tecla(self, event):
        # Teclas de navegação e controle passam sem restrição
        if event.keysym in ("BackSpace", "Delete", "Left", "Right",
                             "Home", "End", "Tab", "Return", "Escape"):
            return
        # Ctrl+qualquer (copiar, colar, selecionar…)
        if event.state & 0x4:
            return
        # Bloqueia qualquer caractere imprimível que não seja dígito
        if event.char and not event.char.isdigit() and event.char >= " ":
            return "break"

    def _backspace(self, event):
        """Se o cursor estiver logo após uma '/', recua mais um para apagar o dígito."""
        inner = self._entry
        pos = inner.index("insert")
        val = self._dvar.get()
        if pos > 0 and val[pos - 1] == "/":
            inner.icursor(pos - 1)
        # O BackSpace padrão continua e apaga o dígito antes do cursor

    # ── API pública ───────────────────────────────────────────────────────────

    def get(self) -> str:
        return self._entry.get()

    def set(self, value: str) -> None:
        """Define o valor; aceita DD/MM/AAAA ou string de dígitos brutos."""
        digits = "".join(c for c in value if c.isdigit())[:8]
        self._dvar.set(_aplicar_mascara(digits))


# ── Helpers ───────────────────────────────────────────────────────────────────

def _aplicar_mascara(digits: str) -> str:
    if len(digits) > 2:
        digits = digits[:2] + "/" + digits[2:]
    if len(digits) > 5:
        digits = digits[:5] + "/" + digits[5:]
    return digits


def _pos_mascara(n: int) -> int:
    """Converte índice de dígito (0-8) para posição na string mascarada."""
    if n <= 2:
        return n
    if n <= 4:
        return n + 1
    return n + 2
