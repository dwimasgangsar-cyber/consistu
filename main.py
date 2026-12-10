import customtkinter as ctk

from database.db import initialize_database
from components.layout import MainLayout
from modules.login import LoginFrame
from modules.onboarding import OnboardingFrame
from modules.register import RegisterFrame
from services import profile_service, session_service, theme_service

class App(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("ConsistU")
        self.geometry("1100x720")
        self.minsize(1000, 650)

        theme_service.apply_theme("light")    # tema awal sebelum login
        ctk.set_default_color_theme("blue")

        self.current_frame = None
        self.show_login()

    def _show(self, frame_class, **kwargs):
        if self.current_frame is not None:
            self.current_frame.destroy()      # hapus halaman lama
        self.current_frame = frame_class(self, self, **kwargs)
        self.current_frame.pack(fill="both", expand=True)

    def show_login(self, message=None):
        self._show(LoginFrame, message=message)

    def show_register(self):
        self._show(RegisterFrame)

    def show_onboarding(self):
        self._show(OnboardingFrame)

    def show_dashboard(self):
        self._show(MainLayout)

    def show_after_login(self):
        user_id = session_service.get_user_id()
        theme_service.apply_user_theme(user_id)
        if profile_service.is_onboarding_completed(user_id):
            self.show_dashboard()
        else:
            self.show_onboarding()

    def logout(self, message=None):
        session_service.end_session()
        theme_service.apply_theme("light")    # halaman login selalu terang
        self.show_login(message=message)

if __name__ == "__main__":
    initialize_database()     # buat tabel jika belum ada (data lama aman)
    App().mainloop()