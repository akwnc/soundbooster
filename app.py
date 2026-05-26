"""Sound Booster — modern masaüstü arayüzü."""

from __future__ import annotations

import tkinter as tk
from tkinter import messagebox

import customtkinter as ctk

from audio_controller import AudioController

# Tema renkleri
DEFAULT_VOLUME = 75.0
DEFAULT_BOOST = 100.0

COLORS = {
    "bg": "#0f0f1a",
    "card": "#1a1a2e",
    "accent": "#00d4aa",
    "accent_dim": "#00a884",
    "boost": "#ff6b35",
    "boost_high": "#ff3366",
    "text": "#e8e8f0",
    "text_dim": "#8888a0",
    "slider_track": "#2a2a45",
    "mute": "#ff4757",
}


class SoundBoosterApp(ctk.CTk):
    def __init__(self) -> None:
        super().__init__()

        self.audio = AudioController()
        self._updating_ui = False
        self._volume = DEFAULT_VOLUME
        self._boost = DEFAULT_BOOST
        self._muted = False

        self._setup_window()
        self._build_ui()
        self._sync_from_system()
        self.audio.set_external_change_handler(self._on_system_volume_changed)

    def _setup_window(self) -> None:
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("green")

        self.title("Sound Booster")
        self.geometry("420x620")
        self.minsize(380, 560)
        self.configure(fg_color=COLORS["bg"])
        self.protocol("WM_DELETE_WINDOW", self._on_close)

    def _build_ui(self) -> None:
        self.grid_columnconfigure(0, weight=1)

        # Başlık
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.grid(row=0, column=0, padx=24, pady=(24, 8), sticky="ew")

        ctk.CTkLabel(
            header,
            text="🔊 Sound Booster",
            font=ctk.CTkFont(size=26, weight="bold"),
            text_color=COLORS["text"],
        ).pack(anchor="w")

        ctk.CTkLabel(
            header,
            text="Masaüstü sesini yükseltin ve boostlayın",
            font=ctk.CTkFont(size=13),
            text_color=COLORS["text_dim"],
        ).pack(anchor="w", pady=(4, 0))

        # Cihaz kartı
        device_card = ctk.CTkFrame(self, fg_color=COLORS["card"], corner_radius=12)
        device_card.grid(row=1, column=0, padx=24, pady=8, sticky="ew")

        ctk.CTkLabel(
            device_card,
            text="Çıkış cihazı",
            font=ctk.CTkFont(size=12),
            text_color=COLORS["text_dim"],
        ).pack(anchor="w", padx=16, pady=(12, 4))

        device_name = self.audio.get_default_device_name()
        self.device_label = ctk.CTkLabel(
            device_card,
            text=device_name,
            font=ctk.CTkFont(size=14, weight="bold"),
            text_color=COLORS["accent"],
            wraplength=340,
        )
        self.device_label.pack(anchor="w", padx=16, pady=(0, 12))

        # Ana ses göstergesi
        meter_card = ctk.CTkFrame(self, fg_color=COLORS["card"], corner_radius=16)
        meter_card.grid(row=2, column=0, padx=24, pady=8, sticky="ew")

        self.volume_display = ctk.CTkLabel(
            meter_card,
            text="75%",
            font=ctk.CTkFont(size=56, weight="bold"),
            text_color=COLORS["accent"],
        )
        self.volume_display.pack(pady=(28, 4))

        self.effective_label = ctk.CTkLabel(
            meter_card,
            text="Etkin çıkış: 75%",
            font=ctk.CTkFont(size=13),
            text_color=COLORS["text_dim"],
        )
        self.effective_label.pack(pady=(0, 8))

        self.boost_badge = ctk.CTkLabel(
            meter_card,
            text="Boost: %100",
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color=COLORS["text_dim"],
            fg_color=COLORS["slider_track"],
            corner_radius=8,
            width=120,
            height=28,
        )
        self.boost_badge.pack(pady=(0, 24))

        # Ses kaydırıcısı
        vol_frame = ctk.CTkFrame(self, fg_color="transparent")
        vol_frame.grid(row=3, column=0, padx=24, pady=4, sticky="ew")
        vol_frame.grid_columnconfigure(0, weight=1)

        vol_header = ctk.CTkFrame(vol_frame, fg_color="transparent")
        vol_header.grid(row=0, column=0, sticky="ew")
        vol_header.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(
            vol_header,
            text="Taban ses",
            font=ctk.CTkFont(size=14, weight="bold"),
            text_color=COLORS["text"],
        ).grid(row=0, column=0, sticky="w")

        self.vol_value_label = ctk.CTkLabel(
            vol_header,
            text="75%",
            font=ctk.CTkFont(size=14),
            text_color=COLORS["accent"],
        )
        self.vol_value_label.grid(row=0, column=2, sticky="e")

        self.volume_slider = ctk.CTkSlider(
            vol_frame,
            from_=0,
            to=100,
            number_of_steps=200,
            command=self._on_volume_slider,
            button_color=COLORS["accent"],
            button_hover_color=COLORS["accent_dim"],
            progress_color=COLORS["accent"],
            fg_color=COLORS["slider_track"],
            height=18,
        )
        self.volume_slider.set(DEFAULT_VOLUME)
        self.volume_slider.grid(row=1, column=0, pady=(8, 0), sticky="ew")

        # Boost kaydırıcısı
        boost_frame = ctk.CTkFrame(self, fg_color="transparent")
        boost_frame.grid(row=4, column=0, padx=24, pady=12, sticky="ew")
        boost_frame.grid_columnconfigure(0, weight=1)

        boost_header = ctk.CTkFrame(boost_frame, fg_color="transparent")
        boost_header.grid(row=0, column=0, sticky="ew")
        boost_header.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(
            boost_header,
            text="Boost gücü",
            font=ctk.CTkFont(size=14, weight="bold"),
            text_color=COLORS["boost"],
        ).grid(row=0, column=0, sticky="w")

        self.boost_value_label = ctk.CTkLabel(
            boost_header,
            text="%100",
            font=ctk.CTkFont(size=14),
            text_color=COLORS["boost"],
        )
        self.boost_value_label.grid(row=0, column=2, sticky="e")

        self.boost_slider = ctk.CTkSlider(
            boost_frame,
            from_=100,
            to=500,
            number_of_steps=80,
            command=self._on_boost_slider,
            button_color=COLORS["boost"],
            button_hover_color=COLORS["boost_high"],
            progress_color=COLORS["boost"],
            fg_color=COLORS["slider_track"],
            height=18,
        )
        self.boost_slider.set(100)
        self.boost_slider.grid(row=1, column=0, pady=(8, 0), sticky="ew")

        ctk.CTkLabel(
            boost_frame,
            text="%150+ Loudness EQ  ·  Taban sesi düşürüp boost artırın",
            font=ctk.CTkFont(size=11),
            text_color=COLORS["text_dim"],
        ).grid(row=2, column=0, pady=(6, 0), sticky="w")

        self.status_label = ctk.CTkLabel(
            self,
            text="",
            font=ctk.CTkFont(size=11),
            text_color=COLORS["accent"],
            wraplength=360,
            justify="center",
        )

        # Hızlı ön ayarlar
        preset_frame = ctk.CTkFrame(self, fg_color="transparent")
        preset_frame.grid(row=5, column=0, padx=24, pady=8, sticky="ew")
        preset_frame.grid_columnconfigure((0, 1, 2, 3), weight=1)

        presets = [
            ("Varsayılan", DEFAULT_VOLUME, DEFAULT_BOOST),
            ("Normal", 50, 100),
            ("Sinema", 80, 200),
            ("Maksimum", 100, 500),
        ]
        for col, (name, vol, boost) in enumerate(presets):
            is_default = name == "Varsayılan"
            btn = ctk.CTkButton(
                preset_frame,
                text=name,
                command=(
                    self._restore_defaults
                    if is_default
                    else lambda v=vol, b=boost: self._apply_preset(v, b)
                ),
                fg_color=COLORS["accent_dim"] if is_default else COLORS["card"],
                hover_color=COLORS["accent"] if is_default else COLORS["slider_track"],
                text_color=COLORS["text"],
                height=36,
                corner_radius=10,
            )
            padx = (0, 4) if col == 0 else (4, 0) if col == 3 else 4
            btn.grid(row=0, column=col, padx=padx, sticky="ew")

        # Alt kontroller
        controls = ctk.CTkFrame(self, fg_color="transparent")
        controls.grid(row=6, column=0, padx=24, pady=16, sticky="ew")
        controls.grid_columnconfigure((0, 1), weight=1)

        self.mute_btn = ctk.CTkButton(
            controls,
            text="🔇 Sessiz",
            command=self._toggle_mute,
            fg_color=COLORS["card"],
            hover_color=COLORS["mute"],
            text_color=COLORS["text"],
            height=44,
            corner_radius=12,
        )
        self.mute_btn.grid(row=0, column=0, padx=(0, 6), sticky="ew")

        ctk.CTkButton(
            controls,
            text="↻ Yenile",
            command=self._sync_from_system,
            fg_color=COLORS["card"],
            hover_color=COLORS["slider_track"],
            text_color=COLORS["text"],
            height=44,
            corner_radius=12,
        ).grid(row=0, column=1, padx=(6, 0), sticky="ew")

        self.status_label.grid(row=7, column=0, padx=24, pady=(0, 8))

        ctk.CTkLabel(
            self,
            text="Boost %110+ → Ultra Boost (dijital güçlendirme, %500'e kadar).\n"
            "Müzik/video çalarken boost'u artırın. İlk seferde yönetici izni gerekebilir.",
            font=ctk.CTkFont(size=11),
            text_color=COLORS["text_dim"],
            justify="center",
        ).grid(row=8, column=0, padx=24, pady=(0, 20))

    def _sync_from_system(self, full: bool = True) -> None:
        """full=True: taban sesi de oku (Yenile). Callback'te yalnızca sessiz."""
        self._updating_ui = True
        try:
            if full and not self.audio.ultra_boost_active:
                self._volume = self.audio.get_volume_percent()
                self.volume_slider.set(self._volume)
            self._muted = self.audio.get_mute()
            self._update_labels()
            self.device_label.configure(text=self.audio.get_default_device_name())
            self._update_mute_button()
            if full:
                self._apply_audio()
        finally:
            self._updating_ui = False

    def _on_system_volume_changed(self) -> None:
        if self.audio.is_applying:
            return
        self.after(0, lambda: self._sync_from_system(full=False))

    def _apply_audio(self) -> None:
        if self._muted:
            return
        self.audio.set_boost_only(self._volume, self._boost)
        self._show_status()

    def _show_status(self) -> None:
        msg = self.audio.last_enhancement_message
        if msg:
            ok_words = ("aktif", "uygulandı", "etkin", "preamp")
            color = COLORS["accent"] if any(w in msg.lower() for w in ok_words) else COLORS["boost"]
            self.status_label.configure(text=msg, text_color=color)
        elif self._boost >= self.audio.ULTRA_BOOST_THRESHOLD:
            self.status_label.configure(
                text="Ultra Boost: ses çalarken boost'u artırın.",
                text_color=COLORS["boost"],
            )
        else:
            self.status_label.configure(text="")

    def _update_labels(self) -> None:
        effective = self.audio.get_effective_percent(self._volume, self._boost)
        target = int(round(effective))
        ultra = self.audio.ultra_boost_active

        if ultra or self._boost > 100:
            display = target
        else:
            display = int(round(self.audio.get_volume_percent()))

        self.volume_display.configure(text=f"{display}%")
        self.vol_value_label.configure(text=f"{int(self._volume)}%")
        self.boost_value_label.configure(text=f"%{int(self._boost)}")
        self.boost_badge.configure(text=f"Boost: %{int(self._boost)}")

        if self._muted:
            self.effective_label.configure(text="Sessiz", text_color=COLORS["mute"])
        elif ultra:
            self.effective_label.configure(
                text=f"Ultra Boost: %{target} hedef · Dijital güçlendirme açık",
                text_color=COLORS["boost"],
            )
            self.volume_display.configure(text_color=COLORS["boost_high"])
        elif self._boost > 100:
            self.effective_label.configure(
                text=f"Hedef çıkış: %{target}",
                text_color=COLORS["boost"],
            )
            self.volume_display.configure(text_color=COLORS["boost"])
        else:
            self.effective_label.configure(
                text=f"Sistem sesi: %{display}",
                text_color=COLORS["text_dim"],
            )
            self.volume_display.configure(text_color=COLORS["accent"])

        badge_color = COLORS["text_dim"]
        if self._boost >= 400:
            badge_color = COLORS["boost_high"]
        elif self._boost > 100:
            badge_color = COLORS["boost"]
        self.boost_badge.configure(text_color=badge_color)

    def _on_volume_slider(self, value: float) -> None:
        if self._updating_ui:
            return
        self._volume = float(value)
        self._apply_audio()
        self.after(80, self._update_labels)

    def _on_boost_slider(self, value: float) -> None:
        if self._updating_ui:
            return
        self._boost = float(value)
        self._apply_audio()
        self.after(80, self._update_labels)

    def _restore_defaults(self) -> None:
        """Taban %75, boost %100, sessiz kapalı."""
        self._apply_preset(DEFAULT_VOLUME, DEFAULT_BOOST)
        self.status_label.configure(
            text="Varsayılan ayarlar yüklendi.",
            text_color=COLORS["accent"],
        )

    def _apply_preset(self, volume: float, boost: float) -> None:
        self._updating_ui = True
        self._volume = volume
        self._boost = boost
        self.volume_slider.set(volume)
        self.boost_slider.set(boost)
        self._updating_ui = False

        if self._muted:
            self._toggle_mute()

        self._apply_audio()
        self._update_labels()

    def _toggle_mute(self) -> None:
        self._muted = not self._muted
        if self._muted:
            self.audio.apply_volume_and_boost(self._volume, 100)
        self.audio.set_mute(self._muted)
        self._update_mute_button()
        if not self._muted:
            self._apply_audio()

    def _update_mute_button(self) -> None:
        if self._muted:
            self.mute_btn.configure(
                text="🔊 Sesi Aç",
                fg_color=COLORS["mute"],
            )
            self.volume_display.configure(text="Sessiz", text_color=COLORS["mute"])
        else:
            self.mute_btn.configure(
                text="🔇 Sessiz",
                fg_color=COLORS["card"],
            )
            self._update_labels()

    def _on_close(self) -> None:
        self.audio.shutdown()
        self.destroy()

    @staticmethod
    def check_platform() -> bool:
        import sys

        if sys.platform != "win32":
            root = tk.Tk()
            root.withdraw()
            messagebox.showerror(
                "Desteklenmiyor",
                "Sound Booster yalnızca Windows'ta çalışır.",
            )
            root.destroy()
            return False
        return True


def run() -> None:
    if not SoundBoosterApp.check_platform():
        return
    app = SoundBoosterApp()
    app.mainloop()
