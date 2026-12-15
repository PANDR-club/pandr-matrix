import sys
import os
import atexit
import time
import math
import subprocess

# ------------------ ROOT PATH FIX (MUST BE FIRST) ------------------
# This forces Python to find the 'ui', 'matrix', and 'utils' folders correctly
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = os.path.dirname(SCRIPT_DIR) if os.path.basename(SCRIPT_DIR) == "ui" else SCRIPT_DIR
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from utils.error_logging import configure_error_logging, error_logging_enabled

logger = configure_error_logging(__name__)

# Now it is completely safe to import all custom local modules
import customtkinter as ctk
from matrix.brightness_settings import (
    DEFAULT_BRIGHTNESS,
    MAX_BRIGHTNESS,
    load_brightness,
)
from ui import matrixTools as matrix
from utils.bin_dec_hex_tools import randBin, randDec, randHex

# Styling Configuration
ctk.set_appearance_mode("Dark")  
ctk.set_default_color_theme("blue")  

class MatrixControlPanel(ctk.CTk):
    DEFAULT_MATRIX_BRIGHTNESS = DEFAULT_BRIGHTNESS
    MAX_MATRIX_BRIGHTNESS = MAX_BRIGHTNESS
    BRIGHTNESS_STEP = 5

    def report_callback_exception(self, exc, val, traceback):
        if error_logging_enabled():
            logger.error(
                "Unhandled Tkinter callback exception",
                exc_info=(exc, val, traceback),
            )
        else:
            super().report_callback_exception(exc, val, traceback)

    def __init__(self):
        super().__init__()

        # Initialize tracking states IMMEDIATELY to prevent sequence crashes
        self.keyboard_frame = None
        self.active_entry = None
        self.pomodoro_active = False
        self.pomodoro_end_timestamp = None
        self.pomodoro_after_id = None
        self.timer_is_open = False
        self.stopwatch_running = False
        self.stopwatch_start_timestamp = None
        self.stopwatch_elapsed = 0
        self.stopwatch_after_id = None
        self.matrix_brightness = load_brightness()

        # ------------------ FEATURE 1: AUTO HARDWARE FULLSCREEN ------------------
        self.overrideredirect(True) # Removes window borders entirely for kiosk look
        self.screen_width = self.winfo_screenwidth()
        self.screen_height = self.winfo_screenheight()
        self.geometry(f"{self.screen_width}x{self.screen_height}+0+0")
       
        # Initialize hardware using the correct module
        matrix.controlMatrix('logo')
        time.sleep(2)

        # Layout Setup
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        # ------------------ SIDEBAR NAVIGATION ------------------
        self.sidebar = ctk.CTkFrame(self, width=250, corner_radius=0)
        self.sidebar.grid(row=0, column=0, sticky="nsew")
        self.sidebar.grid_rowconfigure(4, weight=1)
        self.sidebar.grid_columnconfigure(0, weight=1)

        self.logo_label = ctk.CTkLabel(self.sidebar, text="MATRIX OS", font=ctk.CTkFont(family="Helvetica", size=24, weight="bold"))
        self.logo_label.grid(row=0, column=0, padx=20, pady=(30, 20))

        self.btn_home = ctk.CTkButton(self.sidebar, text="Home / Announcements", anchor="w", font=ctk.CTkFont(size=18), height=56, command=lambda: self.select_tab("home"))
        self.btn_home.grid(row=1, column=0, sticky="ew", padx=14, pady=10)

        self.btn_basen = ctk.CTkButton(self.sidebar, text="BaseN Generator", anchor="w", font=ctk.CTkFont(size=18), height=56, command=lambda: self.select_tab("basen"))
        self.btn_basen.grid(row=2, column=0, sticky="ew", padx=14, pady=10)

        self.btn_features = ctk.CTkButton(self.sidebar, text="System Features", anchor="w", font=ctk.CTkFont(size=18), height=56, command=lambda: self.select_tab("features"))
        self.btn_features.grid(row=3, column=0, sticky="ew", padx=14, pady=10)
        
        
        #for debug only - remove for main deployment
        self.btn_exit = ctk.CTkButton(self.sidebar, text="CLEAR MATRIX", font=ctk.CTkFont(size=18, weight="bold"), height=56, fg_color="#B22222", hover_color="#8B0000", command=lambda:matrix.controlMatrix(''))
        self.btn_exit.grid(row=5, column=0, padx=25, pady=25, sticky="s")
        
        
        
        matrix.controlMatrix('clock')
        # Master Content Frames
        self.home_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.basen_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.features_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.pomodoro_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.timer_frame = ctk.CTkFrame(self, fg_color="transparent")

        self.build_home_tab()
        self.build_basen_tab()
        self.build_features_tab()
        self.build_pomodoro_tab()
        self.build_timer_tab()
       
        # Default View
        self.select_tab("home")

        # Global listener to close the keyboard when clicking outside text boxes
        self.bind("<Button-1>", self.check_click_outside)
        self.bind_all("<FocusIn>", self.show_keyboard_for_focused_entry, add="+")

    def show_keyboard_for_focused_entry(self, event):
        if event.widget.winfo_class() == "Entry":
            self.show_keyboard(event.widget)

    def select_tab(self, name):
        if self.pomodoro_active and name != "pomodoro":
            self.stop_pomodoro()
        if self.timer_is_open and name != "timer":
            if self.timer_countdown_active:
                self.stop_countdown_timer()
            if self.stopwatch_running:
                self.stop_stopwatch()
            matrix.controlMatrix("clock")
            self.timer_is_open = False
        elif name == "timer":
            self.timer_is_open = True

        self.btn_home.configure(fg_color=("#3B8ED0", "#1F6AA5") if name == "home" else "transparent")
        self.btn_basen.configure(fg_color=("#3B8ED0", "#1F6AA5") if name == "basen" else "transparent")
        self.btn_features.configure(fg_color=("#3B8ED0", "#1F6AA5") if name == "features" else "transparent")
       
        self.home_frame.grid_forget()
        self.basen_frame.grid_forget()
        self.features_frame.grid_forget()
        self.pomodoro_frame.grid_forget()
        self.timer_frame.grid_forget()
        self.hide_keyboard()

        if name == "home":
            self.home_frame.grid(row=0, column=1, sticky="nsew", padx=30, pady=30)
        elif name == "basen":
            self.basen_frame.grid(row=0, column=1, sticky="nsew", padx=30, pady=30)
        elif name == "features":
            self.features_frame.grid(row=0, column=1, sticky="nsew", padx=30, pady=30)
        elif name == "pomodoro":
            self.pomodoro_frame.grid(row=0, column=1, sticky="nsew", padx=30, pady=30)
        elif name == "timer":
            self.timer_frame.grid(row=0, column=1, sticky="nsew", padx=30, pady=30)

    # ------------------ HOME TAB (ANNOUNCEMENTS) ------------------
    def build_home_tab(self):
        self.home_frame.grid_columnconfigure(0, weight=1)
       
        title = ctk.CTkLabel(self.home_frame, text="Broadcast Announcement", font=ctk.CTkFont(size=28, weight="bold"))
        title.pack(pady=(0, 20), anchor="w")

        self.announcement_var = ctk.StringVar()
       
        self.announcement_entry = ctk.CTkEntry(
            self.home_frame,
            textvariable=self.announcement_var,
            placeholder_text="Tap here to type...",
            font=ctk.CTkFont(size=20),
            height=58
        )
        self.announcement_entry.pack(fill="x", padx=10, pady=10)

        sub_btn = ctk.CTkButton(
            self.home_frame,
            text='Submit to Matrix',
            command=self.submit_announcement,
            font=ctk.CTkFont(size=18, weight="bold"),
            height=56,
            width=220
        )
        sub_btn.pack(pady=15)

        self.preview_card = ctk.CTkFrame(self.home_frame, fg_color="#1A1A1A", corner_radius=10)
        self.preview_card.pack(fill="x", pady=30, padx=10)
       
        preview_title = ctk.CTkLabel(self.preview_card, text="LIVE MATRIX PREVIEW:", text_color="gray", font=ctk.CTkFont(size=16, weight="bold"))
        preview_title.pack(anchor="w", padx=15, pady=(10, 0))

        self.screen_prev = ctk.CTkLabel(self.preview_card, text="[No Active Broadcast]", font=ctk.CTkFont(family="Consolas", size=26))
        self.screen_prev.pack(pady=30)

    def submit_announcement(self):
        announcement = self.announcement_var.get()
        if announcement.strip():
            self.screen_prev.configure(text=announcement)
            self.announcement_var.set("")
            matrix.controlMatrix(f'disptext {announcement}')
        self.hide_keyboard()
    def show_logo(self):
        matrix.controlMatrix('')
        time.sleep(0.5)
        matrix.controlMatrix('logo')

    def adjust_brightness(self, change):
        brightness = max(
            0,
            min(self.MAX_MATRIX_BRIGHTNESS, self.matrix_brightness + change),
        )
        if brightness == self.matrix_brightness:
            return

        self.matrix_brightness = brightness
        self.brightness_value_label.configure(text=f"{brightness}%")
        matrix.controlMatrix(f"brightness {brightness}")
        
    # ------------------ FEATURES TAB (STEAM DECK TILES) ------------------
    def build_features_tab(self):
        self.features_frame.grid_columnconfigure((0, 1, 2), weight=1, uniform="equal")
        self.features_frame.grid_rowconfigure((1, 2, 3), weight=1, uniform="equal")

        title = ctk.CTkLabel(self.features_frame, text="System Features Dashboard", font=ctk.CTkFont(size=28, weight="bold"))
        title.grid(row=0, column=0, columnspan=3, pady=(0, 20), sticky="w")

        # Tile 1: Logo
        btn_logo = ctk.CTkButton(self.features_frame, text="LOGO\n\n[ Run Logo Subroutine ]", font=ctk.CTkFont(size=20, weight="bold"),
                                 fg_color="#2B2B2B", hover_color="#3A3A3A", corner_radius=15, command=lambda: self.show_logo())
        btn_logo.grid(row=1, column=0, padx=12, pady=12, sticky="nsew")

        # Tile 2: Clock
        btn_clock = ctk.CTkButton(self.features_frame, text="CLOCK\n\n[ Display Matrix Clock ]", font=ctk.CTkFont(size=20, weight="bold"),
                                  fg_color="#2B2B2B", hover_color="#3A3A3A", corner_radius=15, command=lambda: matrix.controlMatrix('clock'))
        btn_clock.grid(row=1, column=1, padx=12, pady=12, sticky="nsew")

        # Tile 3: Weather
        btn_weather = ctk.CTkButton(self.features_frame, text="WEATHER\n\n[ Check System Weather ]", font=ctk.CTkFont(size=20, weight="bold"),
                                    fg_color="#2B2B2B", hover_color="#3A3A3A", corner_radius=15, command=lambda: matrix.controlMatrix('weather'))
        btn_weather.grid(row=1, column=2, padx=12, pady=12, sticky="nsew")

        # Tile 4: Screensaver
        btn_screensaver = ctk.CTkButton(self.features_frame, text="SCREEN SAVER\n\n[ Lock Matrix Display ]", font=ctk.CTkFont(size=20, weight="bold"),
                                        fg_color="#1F3A60", hover_color="#294D80", corner_radius=15, command=lambda: matrix.controlMatrix('screensaver'))
        btn_screensaver.grid(row=2, column=0, padx=12, pady=12, sticky="nsew")

        # Tile 5: Mr. Price
        btn_price = ctk.CTkButton(self.features_frame, text="MR. PRICE\n\n[ Fetch Price Data ]", font=ctk.CTkFont(size=20, weight="bold"),
                                  fg_color="#2B2B2B", hover_color="#3A3A3A", corner_radius=15, command=lambda: matrix.controlMatrix('price'))
        btn_price.grid(row=2, column=1, padx=12, pady=12, sticky="nsew")

        # Tile 6: Poweroff
        btn_shutdown = ctk.CTkButton(self.features_frame, text="POWER OFF\n\n[ Shutdown Raspberry Pi ]", font=ctk.CTkFont(size=20, weight="bold"),
                                     fg_color="#5A1A1A", hover_color="#7A2222", corner_radius=15, command=self.shutdown_system)
        btn_shutdown.grid(row=2, column=2, padx=12, pady=12, sticky="nsew")

        btn_pomodoro = ctk.CTkButton(
            self.features_frame,
            text="POMODORO\n\n[ Start Focus Timer ]",
            font=ctk.CTkFont(size=20, weight="bold"),
            fg_color="#334422",
            hover_color="#455D2D",
            corner_radius=15,
            command=self.open_pomodoro,
        )
        btn_pomodoro.grid(row=3, column=0, padx=12, pady=12, sticky="nsew")

        btn_timer = ctk.CTkButton(
            self.features_frame,
            text="TIMER\n\n[ Countdown & Stopwatch ]",
            font=ctk.CTkFont(size=20, weight="bold"),
            fg_color="#334455",
            hover_color="#455D70",
            corner_radius=15,
            command=self.open_timer,
        )
        btn_timer.grid(row=3, column=1, padx=12, pady=12, sticky="nsew")

        brightness_card = ctk.CTkFrame(
            self.features_frame,
            fg_color="#2B2B2B",
            corner_radius=15,
        )
        brightness_card.grid(row=3, column=2, padx=12, pady=12, sticky="nsew")
        brightness_card.grid_columnconfigure((0, 1), weight=1, uniform="brightness-buttons")

        brightness_title = ctk.CTkLabel(
            brightness_card,
            text="BRIGHTNESS",
            font=ctk.CTkFont(size=20, weight="bold"),
        )
        brightness_title.grid(row=0, column=0, columnspan=2, pady=(20, 4))

        self.brightness_value_label = ctk.CTkLabel(
            brightness_card,
            text=f"{self.matrix_brightness}%",
            font=ctk.CTkFont(size=28, weight="bold"),
        )
        self.brightness_value_label.grid(row=1, column=0, columnspan=2, pady=4)

        brightness_cap_label = ctk.CTkLabel(
            brightness_card,
            text=f"Maximum: {self.MAX_MATRIX_BRIGHTNESS}%",
            font=ctk.CTkFont(size=16),
        )
        brightness_cap_label.grid(row=2, column=0, columnspan=2, pady=4)

        brightness_minus = ctk.CTkButton(
            brightness_card,
            text="-",
            font=ctk.CTkFont(size=32, weight="bold"),
            height=60,
            command=lambda: self.adjust_brightness(-self.BRIGHTNESS_STEP),
        )
        brightness_minus.grid(row=3, column=0, padx=(16, 8), pady=(8, 16), sticky="ew")

        brightness_plus = ctk.CTkButton(
            brightness_card,
            text="+",
            font=ctk.CTkFont(size=32, weight="bold"),
            height=60,
            command=lambda: self.adjust_brightness(self.BRIGHTNESS_STEP),
        )
        brightness_plus.grid(row=3, column=1, padx=(8, 16), pady=(8, 16), sticky="ew")

        # Text Reveal Panel Below Buttons
        self.reveal_card = ctk.CTkFrame(self.features_frame, fg_color="#1A1A1A", corner_radius=12)
        self.reveal_card.grid(row=4, column=0, columnspan=3, padx=12, pady=15, sticky="ew")
       
        reveal_label = ctk.CTkLabel(self.reveal_card, text="TEXT REVEAL UTILITY", font=ctk.CTkFont(size=16, weight="bold"), text_color="#3B8ED0")
        reveal_label.pack(anchor="w", padx=15, pady=(10, 5))

        self.reveal_var = ctk.StringVar()
        self.reveal_entry = ctk.CTkEntry(
            self.reveal_card,
            textvariable=self.reveal_var,
            placeholder_text="Tap here to input string for Matrix Reveal...",
            font=ctk.CTkFont(size=18),
            height=56
        )
        self.reveal_entry.pack(side="left", fill="x", expand=True, padx=(15, 10), pady=(0, 15))

        reveal_submit = ctk.CTkButton(
            self.reveal_card,
            text="Send Reveal",
            width=150,
            height=56,
            font=ctk.CTkFont(size=18, weight="bold"),
            command=self.submit_text_reveal
        )
        reveal_submit.pack(side="right", padx=(0, 15), pady=(0, 15))

    @staticmethod
    def shutdown_system():
        try:
            matrix.quitMatrix()
        except (OSError, subprocess.TimeoutExpired):
            logger.exception("Failed to clear the matrix before system shutdown")

        try:
            subprocess.run(["sudo", "shutdown", "now"], check=True)
        except (OSError, subprocess.CalledProcessError):
            if not error_logging_enabled():
                raise
            logger.exception("System shutdown command failed")

    def build_pomodoro_tab(self):
        self.pomodoro_frame.grid_columnconfigure(0, weight=1)
        self.pomodoro_settings = {}
        self.pomodoro_setting_labels = {}
        self.pomodoro_sliders = {}

        title = ctk.CTkLabel(
            self.pomodoro_frame,
            text="Pomodoro Focus Timer",
            font=ctk.CTkFont(size=28, weight="bold"),
        )
        title.pack(anchor="w", pady=(0, 10))

        description = ctk.CTkLabel(
            self.pomodoro_frame,
            text="Drag each slider to set the focus and break durations.",
            font=ctk.CTkFont(size=18),
        )
        description.pack(anchor="w", pady=(0, 18))

        settings_frame = ctk.CTkFrame(self.pomodoro_frame, fg_color="#1A1A1A", corner_radius=12)
        settings_frame.pack(fill="x", padx=8, pady=8)
        settings_frame.grid_columnconfigure(1, weight=1)

        slider_settings = [
            ("hours", "Focus hours", 23, 0, "h"),
            ("minutes", "Focus minutes", 59, 25, "m"),
            ("seconds", "Focus seconds", 59, 0, "s"),
            ("break_minutes", "Break minutes", 60, 5, "m"),
        ]
        for row, (name, label, maximum, default, suffix) in enumerate(slider_settings):
            self.add_duration_slider(
                settings_frame,
                row,
                name,
                label,
                maximum,
                default,
                suffix,
                self.pomodoro_settings,
                self.pomodoro_setting_labels,
                self.pomodoro_sliders,
            )

        self.pomodoro_status = ctk.CTkLabel(
            self.pomodoro_frame,
            text="Choose a focus duration and break length.",
            font=ctk.CTkFont(size=18, weight="bold"),
            wraplength=900,
        )
        self.pomodoro_status.pack(anchor="w", padx=8, pady=(18, 12))

        actions_frame = ctk.CTkFrame(self.pomodoro_frame, fg_color="transparent")
        actions_frame.pack(fill="x", padx=8, pady=8)
        actions_frame.grid_columnconfigure((0, 1, 2), weight=1, uniform="actions")

        self.pomodoro_start_button = ctk.CTkButton(
            actions_frame,
            text="Start Timer",
            font=ctk.CTkFont(size=20, weight="bold"),
            height=60,
            command=self.start_pomodoro,
        )
        self.pomodoro_start_button.grid(row=0, column=0, padx=8, sticky="ew")

        self.pomodoro_stop_button = ctk.CTkButton(
            actions_frame,
            text="Stop Timer",
            font=ctk.CTkFont(size=20, weight="bold"),
            height=60,
            fg_color="#8A2828",
            hover_color="#A53535",
            state="disabled",
            command=self.stop_pomodoro,
        )
        self.pomodoro_stop_button.grid(row=0, column=1, padx=8, sticky="ew")

        close_button = ctk.CTkButton(
            actions_frame,
            text="Close",
            font=ctk.CTkFont(size=20, weight="bold"),
            height=60,
            fg_color="#444444",
            hover_color="#5A5A5A",
            command=self.close_pomodoro,
        )
        close_button.grid(row=0, column=2, padx=8, sticky="ew")

    def add_duration_slider(self, parent, row, name, label, maximum, default, suffix, settings, value_labels, sliders):
        ctk.CTkLabel(
            parent,
            text=label,
            font=ctk.CTkFont(size=18, weight="bold"),
        ).grid(row=row, column=0, padx=(18, 12), pady=12, sticky="w")

        value_label = ctk.CTkLabel(
            parent,
            text=f"{default}{suffix}",
            width=70,
            font=ctk.CTkFont(size=18, weight="bold"),
        )
        value_label.grid(row=row, column=2, padx=(12, 18), pady=12, sticky="e")
        settings[name] = default
        value_labels[name] = (value_label, suffix)

        slider = ctk.CTkSlider(
            parent,
            from_=0,
            to=maximum,
            number_of_steps=maximum,
            height=28,
            command=lambda value, setting=name: self.update_duration_setting(
                setting, value, settings, value_labels
            ),
        )
        slider.set(default)
        slider.grid(row=row, column=1, padx=8, pady=12, sticky="ew")
        sliders[name] = slider

    def update_duration_setting(self, name, value, settings, value_labels):
        value = int(round(value))
        settings[name] = value
        value_label, suffix = value_labels[name]
        value_label.configure(text=f"{value}{suffix}")

    def open_pomodoro(self):
        matrix.controlMatrix("clock")
        self.select_tab("pomodoro")

    def start_pomodoro(self):
        duration_seconds = (
            self.pomodoro_settings["hours"] * 3600
            + self.pomodoro_settings["minutes"] * 60
            + self.pomodoro_settings["seconds"]
        )
        if duration_seconds <= 0:
            self.pomodoro_status.configure(text="Set a focus duration greater than 00:00:00.")
            return

        self.pomodoro_end_timestamp = time.time() + duration_seconds
        self.pomodoro_active = True
        break_minutes = self.pomodoro_settings["break_minutes"]
        matrix.controlMatrix(f"pomodoro {self.pomodoro_end_timestamp:.3f} {break_minutes}")
        for slider in self.pomodoro_sliders.values():
            slider.configure(state="disabled")
        self.pomodoro_start_button.configure(state="disabled")
        self.pomodoro_stop_button.configure(state="normal")
        self.update_pomodoro_status()

    def update_pomodoro_status(self):
        if not self.pomodoro_active or self.pomodoro_end_timestamp is None:
            return

        remaining = max(0, math.ceil(self.pomodoro_end_timestamp - time.time()))
        if remaining == 0:
            self.pomodoro_status.configure(
                text="Focus timer complete. Press Stop Timer or Close to stop the flashing display."
            )
            self.pomodoro_after_id = None
            return

        hours, remainder = divmod(remaining, 3600)
        minutes, seconds = divmod(remainder, 60)
        estimated_end = time.strftime("%H:%M", time.localtime(self.pomodoro_end_timestamp))
        self.pomodoro_status.configure(
            text=f"Time left: {hours:02}:{minutes:02}:{seconds:02}  |  Estimated end: {estimated_end}"
        )
        self.pomodoro_after_id = self.after(250, self.update_pomodoro_status)

    def stop_pomodoro(self):
        if self.pomodoro_after_id is not None:
            self.after_cancel(self.pomodoro_after_id)
            self.pomodoro_after_id = None

        self.pomodoro_active = False
        self.pomodoro_end_timestamp = None
        matrix.controlMatrix("clock")
        self.pomodoro_status.configure(text="Timer stopped. Adjust the sliders or start again.")
        for slider in self.pomodoro_sliders.values():
            slider.configure(state="normal")
        self.pomodoro_start_button.configure(state="normal")
        self.pomodoro_stop_button.configure(state="disabled")

    def close_pomodoro(self):
        self.stop_pomodoro()
        self.select_tab("features")

    def build_timer_tab(self):
        self.timer_frame.grid_columnconfigure(0, weight=1)
        self.timer_menu_frame = ctk.CTkFrame(self.timer_frame, fg_color="transparent")
        self.timer_countdown_frame = ctk.CTkFrame(self.timer_frame, fg_color="transparent")
        self.timer_stopwatch_frame = ctk.CTkFrame(self.timer_frame, fg_color="transparent")

        self.timer_menu_frame.grid_columnconfigure((0, 1), weight=1, uniform="timer-options")
        menu_title = ctk.CTkLabel(
            self.timer_menu_frame,
            text="Timer",
            font=ctk.CTkFont(size=28, weight="bold"),
        )
        menu_title.grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 24))

        countdown_option = ctk.CTkButton(
            self.timer_menu_frame,
            text="COUNTDOWN\n\nSet a duration",
            font=ctk.CTkFont(size=22, weight="bold"),
            height=180,
            command=self.open_countdown_setup,
        )
        countdown_option.grid(row=1, column=0, sticky="nsew", padx=12, pady=12)

        stopwatch_option = ctk.CTkButton(
            self.timer_menu_frame,
            text="STOPWATCH\n\nCount elapsed time",
            font=ctk.CTkFont(size=22, weight="bold"),
            height=180,
            command=self.open_stopwatch,
        )
        stopwatch_option.grid(row=1, column=1, sticky="nsew", padx=12, pady=12)

        menu_close = ctk.CTkButton(
            self.timer_menu_frame,
            text="Close",
            font=ctk.CTkFont(size=20, weight="bold"),
            height=60,
            fg_color="#444444",
            hover_color="#5A5A5A",
            command=self.close_timer,
        )
        menu_close.grid(row=2, column=0, columnspan=2, sticky="ew", padx=12, pady=20)

        self.timer_countdown_settings = {}
        self.timer_countdown_value_labels = {}
        self.timer_countdown_sliders = {}
        self.timer_countdown_end_timestamp = None
        self.timer_countdown_after_id = None
        self.timer_countdown_active = False

        self.timer_countdown_frame.grid_columnconfigure(0, weight=1)
        countdown_title = ctk.CTkLabel(
            self.timer_countdown_frame,
            text="Countdown Timer",
            font=ctk.CTkFont(size=28, weight="bold"),
        )
        countdown_title.pack(anchor="w", pady=(0, 10))
        countdown_help = ctk.CTkLabel(
            self.timer_countdown_frame,
            text="Drag the sliders to set the countdown duration.",
            font=ctk.CTkFont(size=18),
        )
        countdown_help.pack(anchor="w", pady=(0, 18))

        countdown_settings_frame = ctk.CTkFrame(
            self.timer_countdown_frame,
            fg_color="#1A1A1A",
            corner_radius=12,
        )
        countdown_settings_frame.pack(fill="x", padx=8, pady=8)
        countdown_settings_frame.grid_columnconfigure(1, weight=1)

        countdown_sliders = [
            ("hours", "Hours", 23, 0, "h"),
            ("minutes", "Minutes", 59, 5, "m"),
            ("seconds", "Seconds", 59, 0, "s"),
        ]
        for row, (name, label, maximum, default, suffix) in enumerate(countdown_sliders):
            self.add_duration_slider(
                countdown_settings_frame,
                row,
                name,
                label,
                maximum,
                default,
                suffix,
                self.timer_countdown_settings,
                self.timer_countdown_value_labels,
                self.timer_countdown_sliders,
            )

        self.timer_countdown_status = ctk.CTkLabel(
            self.timer_countdown_frame,
            text="Choose a duration greater than 00:00:00.",
            font=ctk.CTkFont(size=18, weight="bold"),
            wraplength=900,
        )
        self.timer_countdown_status.pack(anchor="w", padx=8, pady=(18, 12))

        countdown_actions = ctk.CTkFrame(
            self.timer_countdown_frame,
            fg_color="transparent",
        )
        countdown_actions.pack(fill="x", padx=8, pady=8)
        countdown_actions.grid_columnconfigure((0, 1, 2, 3), weight=1, uniform="countdown-actions")

        self.timer_countdown_start_button = ctk.CTkButton(
            countdown_actions,
            text="Start",
            font=ctk.CTkFont(size=20, weight="bold"),
            height=60,
            command=self.start_countdown_timer,
        )
        self.timer_countdown_start_button.grid(row=0, column=0, padx=6, sticky="ew")

        self.timer_countdown_stop_button = ctk.CTkButton(
            countdown_actions,
            text="Stop",
            font=ctk.CTkFont(size=20, weight="bold"),
            height=60,
            fg_color="#8A2828",
            hover_color="#A53535",
            state="disabled",
            command=self.stop_countdown_timer,
        )
        self.timer_countdown_stop_button.grid(row=0, column=1, padx=6, sticky="ew")

        countdown_back = ctk.CTkButton(
            countdown_actions,
            text="Back",
            font=ctk.CTkFont(size=20, weight="bold"),
            height=60,
            fg_color="#444444",
            hover_color="#5A5A5A",
            command=self.back_to_timer_menu,
        )
        countdown_back.grid(row=0, column=2, padx=6, sticky="ew")

        countdown_close = ctk.CTkButton(
            countdown_actions,
            text="Close",
            font=ctk.CTkFont(size=20, weight="bold"),
            height=60,
            fg_color="#444444",
            hover_color="#5A5A5A",
            command=self.close_timer,
        )
        countdown_close.grid(row=0, column=3, padx=6, sticky="ew")

        self.timer_stopwatch_frame.grid_columnconfigure(0, weight=1)
        stopwatch_title = ctk.CTkLabel(
            self.timer_stopwatch_frame,
            text="Stopwatch",
            font=ctk.CTkFont(size=28, weight="bold"),
        )
        stopwatch_title.pack(anchor="w", pady=(0, 18))
        self.stopwatch_status = ctk.CTkLabel(
            self.timer_stopwatch_frame,
            text="Elapsed: 00:00:00",
            font=ctk.CTkFont(size=30, weight="bold"),
        )
        self.stopwatch_status.pack(fill="x", pady=40)

        stopwatch_actions = ctk.CTkFrame(
            self.timer_stopwatch_frame,
            fg_color="transparent",
        )
        stopwatch_actions.pack(fill="x", padx=8, pady=8)
        stopwatch_actions.grid_columnconfigure((0, 1, 2, 3), weight=1, uniform="stopwatch-actions")

        self.stopwatch_start_button = ctk.CTkButton(
            stopwatch_actions,
            text="Start",
            font=ctk.CTkFont(size=20, weight="bold"),
            height=60,
            command=self.start_stopwatch,
        )
        self.stopwatch_start_button.grid(row=0, column=0, padx=6, sticky="ew")

        self.stopwatch_stop_button = ctk.CTkButton(
            stopwatch_actions,
            text="Stop",
            font=ctk.CTkFont(size=20, weight="bold"),
            height=60,
            fg_color="#8A2828",
            hover_color="#A53535",
            state="disabled",
            command=self.stop_stopwatch,
        )
        self.stopwatch_stop_button.grid(row=0, column=1, padx=6, sticky="ew")

        stopwatch_reset = ctk.CTkButton(
            stopwatch_actions,
            text="Reset",
            font=ctk.CTkFont(size=20, weight="bold"),
            height=60,
            fg_color="#444444",
            hover_color="#5A5A5A",
            command=self.reset_stopwatch,
        )
        stopwatch_reset.grid(row=0, column=2, padx=6, sticky="ew")

        stopwatch_close = ctk.CTkButton(
            stopwatch_actions,
            text="Close",
            font=ctk.CTkFont(size=20, weight="bold"),
            height=60,
            fg_color="#444444",
            hover_color="#5A5A5A",
            command=self.close_timer,
        )
        stopwatch_close.grid(row=0, column=3, padx=6, sticky="ew")

        self.timer_menu_frame.grid(row=0, column=0, sticky="nsew")

    def show_timer_page(self, page):
        for frame in (
            self.timer_menu_frame,
            self.timer_countdown_frame,
            self.timer_stopwatch_frame,
        ):
            frame.grid_forget()
        page.grid(row=0, column=0, sticky="nsew")

    def open_timer(self):
        matrix.controlMatrix("clock")
        self.show_timer_page(self.timer_menu_frame)
        self.select_tab("timer")

    def open_countdown_setup(self):
        matrix.controlMatrix("clock")
        self.timer_countdown_status.configure(text="Choose a duration greater than 00:00:00.")
        self.show_timer_page(self.timer_countdown_frame)

    def open_stopwatch(self):
        matrix.controlMatrix(f"stopwatchpaused {self.stopwatch_elapsed:.3f}")
        self.stopwatch_status.configure(
            text=f"Elapsed: {self.format_elapsed_time(self.stopwatch_elapsed)}"
        )
        self.show_timer_page(self.timer_stopwatch_frame)

    def back_to_timer_menu(self):
        if self.timer_countdown_active:
            self.stop_countdown_timer()
        if self.stopwatch_running:
            self.stop_stopwatch()
        matrix.controlMatrix("clock")
        self.show_timer_page(self.timer_menu_frame)

    def close_timer(self):
        self.select_tab("features")

    def start_countdown_timer(self):
        duration_seconds = (
            self.timer_countdown_settings["hours"] * 3600
            + self.timer_countdown_settings["minutes"] * 60
            + self.timer_countdown_settings["seconds"]
        )
        if duration_seconds <= 0:
            self.timer_countdown_status.configure(
                text="Set a countdown duration greater than 00:00:00."
            )
            return

        self.timer_countdown_end_timestamp = time.time() + duration_seconds
        self.timer_countdown_active = True
        matrix.controlMatrix(f"countdown {self.timer_countdown_end_timestamp:.3f}")
        for slider in self.timer_countdown_sliders.values():
            slider.configure(state="disabled")
        self.timer_countdown_start_button.configure(state="disabled")
        self.timer_countdown_stop_button.configure(state="normal")
        self.update_countdown_status()

    def update_countdown_status(self):
        if not self.timer_countdown_active or self.timer_countdown_end_timestamp is None:
            return

        remaining = max(0, math.ceil(self.timer_countdown_end_timestamp - time.time()))
        if remaining == 0:
            self.timer_countdown_status.configure(
                text="Countdown complete. Press Stop or Close to stop the flashing display."
            )
            self.timer_countdown_after_id = None
            return

        self.timer_countdown_status.configure(
            text=f"Time left: {self.format_elapsed_time(remaining)}"
        )
        self.timer_countdown_after_id = self.after(250, self.update_countdown_status)

    def stop_countdown_timer(self):
        if not self.timer_countdown_active:
            return
        if self.timer_countdown_after_id is not None:
            self.after_cancel(self.timer_countdown_after_id)
            self.timer_countdown_after_id = None

        self.timer_countdown_active = False
        self.timer_countdown_end_timestamp = None
        matrix.controlMatrix("clock")
        self.timer_countdown_status.configure(text="Countdown stopped.")
        for slider in self.timer_countdown_sliders.values():
            slider.configure(state="normal")
        self.timer_countdown_start_button.configure(state="normal")
        self.timer_countdown_stop_button.configure(state="disabled")

    def start_stopwatch(self):
        if self.stopwatch_running:
            return

        self.stopwatch_start_timestamp = time.time()
        self.stopwatch_running = True
        matrix.controlMatrix(
            f"stopwatch {self.stopwatch_start_timestamp:.3f} {self.stopwatch_elapsed:.3f}"
        )
        self.stopwatch_start_button.configure(state="disabled")
        self.stopwatch_stop_button.configure(state="normal")
        self.update_stopwatch_status()

    def update_stopwatch_status(self):
        if not self.stopwatch_running or self.stopwatch_start_timestamp is None:
            return

        elapsed = self.stopwatch_elapsed + time.time() - self.stopwatch_start_timestamp
        self.stopwatch_status.configure(
            text=f"Elapsed: {self.format_elapsed_time(elapsed)}"
        )
        self.stopwatch_after_id = self.after(250, self.update_stopwatch_status)

    def stop_stopwatch(self):
        if not self.stopwatch_running:
            return
        if self.stopwatch_after_id is not None:
            self.after_cancel(self.stopwatch_after_id)
            self.stopwatch_after_id = None

        self.stopwatch_elapsed += time.time() - self.stopwatch_start_timestamp
        self.stopwatch_start_timestamp = None
        self.stopwatch_running = False
        matrix.controlMatrix(f"stopwatchpaused {self.stopwatch_elapsed:.3f}")
        self.stopwatch_status.configure(
            text=f"Elapsed: {self.format_elapsed_time(self.stopwatch_elapsed)}"
        )
        self.stopwatch_start_button.configure(state="normal")
        self.stopwatch_stop_button.configure(state="disabled")

    def reset_stopwatch(self):
        if self.stopwatch_after_id is not None:
            self.after_cancel(self.stopwatch_after_id)
            self.stopwatch_after_id = None
        self.stopwatch_running = False
        self.stopwatch_start_timestamp = None
        self.stopwatch_elapsed = 0
        matrix.controlMatrix("stopwatchpaused 0")
        self.stopwatch_status.configure(text="Elapsed: 00:00:00")
        self.stopwatch_start_button.configure(state="normal")
        self.stopwatch_stop_button.configure(state="disabled")

    @staticmethod
    def format_elapsed_time(seconds):
        hours, remainder = divmod(max(0, int(seconds)), 3600)
        minutes, seconds = divmod(remainder, 60)
        return f"{hours:02}:{minutes:02}:{seconds:02}"

    def submit_text_reveal(self):
        text = self.reveal_var.get()
        if text.strip():
            matrix.controlMatrix(f'revtext {text}')
            self.reveal_var.set("")
        self.hide_keyboard()

    # ------------------ FEATURE 2: ON-SCREEN TOUCH KEYBOARD ------------------
    def show_keyboard(self, target_entry):
        self.active_entry = target_entry

        if self.keyboard_frame is not None:
            return

        kb_height = int(self.screen_height * 0.38)
        self.keyboard_frame = ctk.CTkFrame(self, height=kb_height, fg_color="#111111", corner_radius=0, border_width=2, border_color="#222222")
        self.keyboard_frame.place(x=0, y=self.screen_height - kb_height, relwidth=1.0)
       
        self.keyboard_frame.grid_propagate(False)
        self.keyboard_frame.pack_propagate(False)

        rows = [
            ["1", "2", "3", "4", "5", "6", "7", "8", "9", "0", "Bksp"],
            ["Q", "W", "E", "R", "T", "Y", "U", "I", "O", "P"],
            ["A", "S", "D", "F", "G", "H", "J", "K", "L", "Space"],
            ["Z", "X", "C", "V", "B", "N", "M", ",", ".", "Hide"]
        ]

        for row_idx, row in enumerate(rows):
            self.keyboard_frame.grid_rowconfigure(row_idx, weight=1)
            for col_idx, key in enumerate(row):
                self.keyboard_frame.grid_columnconfigure(col_idx, weight=1)
               
                if key == "Space":
                    cmd = lambda: self.insert_keyboard_text(" ")
                    span = 2
                elif key == "Bksp":
                    cmd = self.delete_keyboard_character
                    span = 1
                elif key == "Hide":
                    cmd = self.hide_keyboard
                    span = 2
                else:
                    cmd = lambda k=key: self.insert_keyboard_text(k.lower())
                    span = 1

                btn = ctk.CTkButton(
                    self.keyboard_frame,
                    text=key,
                    font=ctk.CTkFont(size=22, weight="bold"),
                    fg_color="#2A2A2A" if key not in ["Bksp", "Hide"] else "#4A1A1A",
                    height=56,
                    command=cmd
                )
                btn.grid(row=row_idx, column=col_idx, columnspan=span, padx=5, pady=5, sticky="nsew")

    def insert_keyboard_text(self, text):
        if self.active_entry is not None and self.active_entry.winfo_exists():
            self.active_entry.insert("insert", text)

    def delete_keyboard_character(self):
        if self.active_entry is None or not self.active_entry.winfo_exists():
            return
        cursor = int(self.active_entry.index("insert"))
        if cursor > 0:
            self.active_entry.delete(cursor - 1, cursor)

    def hide_keyboard(self):
        if self.keyboard_frame and self.keyboard_frame.winfo_exists():
            self.keyboard_frame.destroy()
        self.keyboard_frame = None
        self.active_entry = None
        self.focus_set()

    @staticmethod
    def _is_widget_within(widget, container):
        while widget is not None:
            if widget == container:
                return True
            widget = getattr(widget, "master", None)
        return False

    def check_click_outside(self, event):
        if self.keyboard_frame:
            try:
                if (
                    self._is_widget_within(event.widget, self.keyboard_frame)
                    or self._is_widget_within(event.widget, self.active_entry)
                ):
                    return
                self.hide_keyboard()
            except Exception:
                logger.exception("Failed while handling an outside click")

    # ------------------ BASE N TAB (GENERATOR) ------------------
    def build_basen_tab(self):
        self.basen_frame.grid_columnconfigure((0, 1), weight=1)
        self.basen_frame.grid_rowconfigure(2, weight=1)

        title = ctk.CTkLabel(self.basen_frame, text="BaseN Question Generator", font=ctk.CTkFont(size=28, weight="bold"))
        title.grid(row=0, column=0, columnspan=2, pady=(0, 20), sticky="w")

        self.value_of_choice = ctk.StringVar(value="Select Format")
        self.question_menu = ctk.CTkOptionMenu(
            self.basen_frame,
            variable=self.value_of_choice,
            values=["Binary", "Hexadecimal", "Decimal"],
            width=360,
            height=88,
            font=ctk.CTkFont(size=28, weight="bold"),
            dropdown_font=ctk.CTkFont(size=36, weight="bold"),
        )
        self.question_menu._dropdown_menu.configure(min_character_width=26)
        self.question_menu.grid(row=1, column=0, padx=10, pady=10, sticky="ew")

        submit_button = ctk.CTkButton(self.basen_frame, text='Generate Code', command=self.print_answers, font=ctk.CTkFont(size=18, weight="bold"), height=56)
        submit_button.grid(row=1, column=1, padx=10, pady=10, sticky="ew")

        display_card = ctk.CTkFrame(self.basen_frame, fg_color="#1A1A1A", corner_radius=12)
        display_card.grid(row=2, column=0, columnspan=2, padx=10, pady=20, sticky="nsew")
        display_card.grid_columnconfigure(0, weight=1)
        display_card.grid_rowconfigure(0, weight=1)

        self.question_display = ctk.CTkLabel(display_card, text="-- Ready --", text_color="#00FF66", font=ctk.CTkFont(family="Courier New", size=48, weight="bold"))
        self.question_display.grid(row=0, column=0, sticky="nsew")

    def print_answers(self):
        display_choice = self.value_of_choice.get()
        if display_choice == "Binary":
            rnd_bin = randBin()
            self.question_display.configure(text=f"{rnd_bin}")
            matrix.controlMatrix(f"disptext BIN:{rnd_bin}")
        elif display_choice == "Hexadecimal":
            rnd_hex = randHex()
            self.question_display.configure(text=f"{rnd_hex}")
            matrix.controlMatrix(f"disptext HEX: {rnd_hex}")
        elif display_choice == "Decimal":
            rnd_dec = randDec()
            self.question_display.configure(text=f"{rnd_dec}")
            matrix.controlMatrix(f"disptext DEC: {rnd_dec}")

    def exit_prog(self):
        try:
            # Safely cleaning up using the proper module reference
            from ui import matrixTools
            matrixTools.quitMatrix()
        except Exception:
            logger.exception("Failed to stop the matrix worker during application exit")
        if self.winfo_exists():
            self.quit()
            self.destroy()

if __name__ == "__main__":
    app = MatrixControlPanel()
    atexit.register(lambda: app.exit_prog())
    app.mainloop()
