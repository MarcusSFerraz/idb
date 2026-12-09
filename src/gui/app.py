"""
Janela principal: sidebar + área de conteúdo.
"""
import customtkinter as ctk
from src import config
from src.gui.screens.home import HomeScreen
from src.gui.screens.settings import SettingsScreen
from src.gui.screens.manage_db import ManageDbScreen
from src.gui.screens.jobs import JobsScreen
from src.gui.screens.create_job import CreateJobScreen


ctk.set_appearance_mode(config.theme())
ctk.set_default_color_theme("blue")


class App(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("IDB — Instance Database")
        self.geometry("1000x680")
        self.minsize(800, 560)

        self._build()
        self._show_home()

    def _build(self):
        # Sidebar
        self._sidebar = ctk.CTkFrame(self, width=180, corner_radius=0)
        self._sidebar.pack(side="left", fill="y")
        self._sidebar.pack_propagate(False)

        ctk.CTkLabel(
            self._sidebar,
            text="IDB",
            font=("Segoe UI", 20, "bold"),
        ).pack(padx=16, pady=(20, 24))

        self._nav_buttons: dict[str, ctk.CTkButton] = {}
        nav_items = [
            ("home", "Início"),
            ("jobs", "Jobs Agendados"),
            ("settings", "Configurações"),
        ]
        for key, label in nav_items:
            btn = ctk.CTkButton(
                self._sidebar,
                text=label,
                command=lambda k=key: self._nav(k),
                anchor="w",
                fg_color="transparent",
                text_color=("gray10", "gray90"),
                hover_color=("gray75", "gray25"),
                height=36,
            )
            btn.pack(fill="x", padx=8, pady=2)
            self._nav_buttons[key] = btn

        # Toggle de tema no rodapé da sidebar
        self._theme_var = ctk.StringVar(value="1" if config.theme() == "dark" else "0")
        ctk.CTkSwitch(
            self._sidebar,
            text="Tema escuro",
            variable=self._theme_var,
            onvalue="1",
            offvalue="0",
            command=self._toggle_theme,
            font=("Segoe UI", 12),
        ).pack(side="bottom", padx=16, pady=16, anchor="w")

        # Área de conteúdo
        self._content = ctk.CTkFrame(self, fg_color="transparent")
        self._content.pack(side="right", fill="both", expand=True)

        self._current_screen: ctk.CTkFrame | None = None

    def _nav(self, key: str):
        if key == "home":
            self._show_home()
        elif key == "jobs":
            self._show_jobs()
        elif key == "settings":
            self._show_settings()

    def _show_home(self):
        self._set_screen(HomeScreen(self._content, on_open_banco=self._show_manage_db))
        self._highlight_nav("home")

    def _show_jobs(self):
        self._set_screen(JobsScreen(
            self._content,
            on_criar_job=self._show_criar_job,
            on_editar_job=self._show_editar_job,
        ))
        self._highlight_nav("jobs")

    def _show_criar_job(self):
        self._set_screen(CreateJobScreen(
            self._content,
            on_save=self._show_jobs,
            on_cancel=self._show_jobs,
        ))
        self._highlight_nav("jobs")

    def _show_editar_job(self, job_id: str):
        self._set_screen(CreateJobScreen(
            self._content,
            on_save=self._show_jobs,
            on_cancel=self._show_jobs,
            job_id=job_id,
        ))
        self._highlight_nav("jobs")

    def _show_settings(self):
        self._set_screen(SettingsScreen(self._content))
        self._highlight_nav("settings")

    def _show_manage_db(self, banco: str, sistema: str):
        self._set_screen(ManageDbScreen(self._content, dbname=banco, sistema=sistema))
        self._highlight_nav(None)

    def _set_screen(self, screen: ctk.CTkFrame):
        if self._current_screen:
            self._current_screen.destroy()
        self._current_screen = screen
        self._current_screen.pack(fill="both", expand=True)

    def _toggle_theme(self):
        is_dark = self._theme_var.get() == "1"
        mode = "dark" if is_dark else "light"
        ctk.set_appearance_mode(mode)
        config.save("THEME", mode)
        self.event_generate("<<ThemeChanged>>")

    def _highlight_nav(self, active: str | None):
        for key, btn in self._nav_buttons.items():
            if key == active:
                btn.configure(fg_color=("gray75", "gray25"))
            else:
                btn.configure(fg_color="transparent")


def run_gui():
    app = App()
    app.mainloop()
