import sys
import os
import atexit
import time

# ------------------ ROOT PATH FIX (MUST BE FIRST) ------------------
# This forces Python to find the 'ui', 'matrix', and 'utils' folders correctly
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = os.path.dirname(SCRIPT_DIR) if os.path.basename(SCRIPT_DIR) == "ui" else SCRIPT_DIR
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

# Now it is completely safe to import all custom local modules
import customtkinter as ctk
from ui import matrixTools as matrix
from utils.bin_dec_hex_tools import randBin, randDec, randHex

# Styling Configuration
ctk.set_appearance_mode("Dark")  
ctk.set_default_color_theme("blue")  

class MatrixControlPanel(ctk.CTk):
    def __init__(self):
        super().__init__()

        # Initialize tracking states IMMEDIATELY to prevent sequence crashes
        self.keyboard_frame = None
        self.has_physical_keyboard = self.detect_physical_keyboard()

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
        self.sidebar = ctk.CTkFrame(self, width=220, corner_radius=0)
        self.sidebar.grid(row=0, column=0, sticky="nsew")
        self.sidebar.grid_rowconfigure(4, weight=1)

        self.logo_label = ctk.CTkLabel(self.sidebar, text="MATRIX OS", font=ctk.CTkFont(family="Helvetica", size=22, weight="bold"))
        self.logo_label.grid(row=0, column=0, padx=20, pady=(30, 20))

        self.btn_home = ctk.CTkButton(self.sidebar, text="Home / Announcements", anchor="w", command=lambda: self.select_tab("home"))
        self.btn_home.grid(row=1, column=0, sticky="ew", padx=20, pady=10)

        self.btn_basen = ctk.CTkButton(self.sidebar, text="BaseN Generator", anchor="w", command=lambda: self.select_tab("basen"))
        self.btn_basen.grid(row=2, column=0, sticky="ew", padx=20, pady=10)

        self.btn_features = ctk.CTkButton(self.sidebar, text="System Features", anchor="w", command=lambda: self.select_tab("features"))
        self.btn_features.grid(row=3, column=0, sticky="ew", padx=20, pady=10)
        
        
        #for debug only - remove for main deployment
        self.btn_exit = ctk.CTkButton(self.sidebar, text="CLEAR MATRIX", fg_color="#B22222", hover_color="#8B0000", command=lambda:matrix.controlMatrix(''))
        self.btn_exit.grid(row=5, column=0, padx=25, pady=25, sticky="s")
        
        
        
        matrix.controlMatrix('clock')
        # Master Content Frames
        self.home_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.basen_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.features_frame = ctk.CTkFrame(self, fg_color="transparent")

        self.build_home_tab()
        self.build_basen_tab()
        self.build_features_tab()
       
        # Default View
        self.select_tab("home")

        # Global listener to close the keyboard when clicking outside text boxes
        self.bind("<Button-1>", self.check_click_outside)

    def detect_physical_keyboard(self):
        """ Checks if a USB or hardware keyboard is connected to the system """
        try:
            if sys.platform.startswith('linux'):
                import subprocess
                devices = subprocess.check_output("cat /proc/bus/input/devices", shell=True).decode()
                if "keyboard" in devices.lower() or "kbd" in devices.lower():
                    return True
            elif sys.platform.startswith('win32'):
                import win32com.client
                wmi = win32com.client.GetObject("winmgmts:")
                keyboards = wmi.InstancesOf("Win32_Keyboard")
                if len(keyboards) > 0:
                    return True
        except Exception:
            pass
        return False

    def select_tab(self, name):
        self.btn_home.configure(fg_color=("#3B8ED0", "#1F6AA5") if name == "home" else "transparent")
        self.btn_basen.configure(fg_color=("#3B8ED0", "#1F6AA5") if name == "basen" else "transparent")
        self.btn_features.configure(fg_color=("#3B8ED0", "#1F6AA5") if name == "features" else "transparent")
       
        self.home_frame.grid_forget()
        self.basen_frame.grid_forget()
        self.features_frame.grid_forget()
        self.hide_keyboard()

        if name == "home":
            self.home_frame.grid(row=0, column=1, sticky="nsew", padx=30, pady=30)
        elif name == "basen":
            self.basen_frame.grid(row=0, column=1, sticky="nsew", padx=30, pady=30)
        elif name == "features":
            self.features_frame.grid(row=0, column=1, sticky="nsew", padx=30, pady=30)

    # ------------------ HOME TAB (ANNOUNCEMENTS) ------------------
    def build_home_tab(self):
        self.home_frame.grid_columnconfigure(0, weight=1)
       
        title = ctk.CTkLabel(self.home_frame, text="Broadcast Announcement", font=ctk.CTkFont(size=24, weight="bold"))
        title.pack(pady=(0, 20), anchor="w")

        self.announcement_var = ctk.StringVar()
       
        self.announcement_entry = ctk.CTkEntry(
            self.home_frame,
            textvariable=self.announcement_var,
            placeholder_text="Tap here to type...",
            font=ctk.CTkFont(size=18),
            height=50,
            width=600
        )
        self.announcement_entry.pack(pady=10)
        self.announcement_entry.bind("<Button-1>", lambda e: self.show_keyboard(self.announcement_entry))

        sub_btn = ctk.CTkButton(
            self.home_frame,
            text='Submit to Matrix',
            command=self.submit_announcement,
            font=ctk.CTkFont(size=16, weight="bold"),
            height=45,
            width=200
        )
        sub_btn.pack(pady=15)

        self.preview_card = ctk.CTkFrame(self.home_frame, fg_color="#1A1A1A", corner_radius=10)
        self.preview_card.pack(fill="x", pady=30, padx=10)
       
        preview_title = ctk.CTkLabel(self.preview_card, text="LIVE MATRIX PREVIEW:", text_color="gray", font=ctk.CTkFont(size=12, weight="bold"))
        preview_title.pack(anchor="w", padx=15, pady=(10, 0))

        self.screen_prev = ctk.CTkLabel(self.preview_card, text="[No Active Broadcast]", font=ctk.CTkFont(family="Consolas", size=22))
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
        
    # ------------------ FEATURES TAB (STEAM DECK TILES) ------------------
    def build_features_tab(self):
        self.features_frame.grid_columnconfigure((0, 1, 2), weight=1, uniform="equal")
        self.features_frame.grid_rowconfigure((1, 2), weight=1, uniform="equal")

        title = ctk.CTkLabel(self.features_frame, text="System Features Dashboard", font=ctk.CTkFont(size=24, weight="bold"))
        title.grid(row=0, column=0, columnspan=3, pady=(0, 20), sticky="w")

        # Tile 1: Logo
        btn_logo = ctk.CTkButton(self.features_frame, text="LOGO\n\n[ Run Logo Subroutine ]", font=ctk.CTkFont(size=16, weight="bold"),
                                 fg_color="#2B2B2B", hover_color="#3A3A3A", corner_radius=15, command=lambda: self.show_logo())
        btn_logo.grid(row=1, column=0, padx=12, pady=12, sticky="nsew")

        # Tile 2: Clock
        btn_clock = ctk.CTkButton(self.features_frame, text="CLOCK\n\n[ Display Matrix Clock ]", font=ctk.CTkFont(size=16, weight="bold"),
                                  fg_color="#2B2B2B", hover_color="#3A3A3A", corner_radius=15, command=lambda: matrix.controlMatrix('clock'))
        btn_clock.grid(row=1, column=1, padx=12, pady=12, sticky="nsew")

        # Tile 3: Weather
        btn_weather = ctk.CTkButton(self.features_frame, text="WEATHER\n\n[ Check System Weather ]", font=ctk.CTkFont(size=16, weight="bold"),
                                    fg_color="#2B2B2B", hover_color="#3A3A3A", corner_radius=15, command=lambda: matrix.controlMatrix('weather'))
        btn_weather.grid(row=1, column=2, padx=12, pady=12, sticky="nsew")

        # Tile 4: Screensaver
        btn_screensaver = ctk.CTkButton(self.features_frame, text="SCREEN SAVER\n\n[ Lock Matrix Display ]", font=ctk.CTkFont(size=16, weight="bold"),
                                        fg_color="#1F3A60", hover_color="#294D80", corner_radius=15, command=lambda: matrix.controlMatrix('screensaver'))
        btn_screensaver.grid(row=2, column=0, padx=12, pady=12, sticky="nsew")

        # Tile 5: Mr. Price
        btn_price = ctk.CTkButton(self.features_frame, text="MR. PRICE\n\n[ Fetch Price Data ]", font=ctk.CTkFont(size=16, weight="bold"),
                                  fg_color="#2B2B2B", hover_color="#3A3A3A", corner_radius=15, command=lambda: matrix.controlMatrix('price'))
        btn_price.grid(row=2, column=1, padx=12, pady=12, sticky="nsew")

        # Tile 6: Poweroff
        btn_shutdown = ctk.CTkButton(self.features_frame, text="POWER OFF\n\n[ Shutdown Raspberry Pi ]", font=ctk.CTkFont(size=16, weight="bold"),
                                     fg_color="#5A1A1A", hover_color="#7A2222", corner_radius=15, command=lambda: os.system('sudo shutdown now'))
        btn_shutdown.grid(row=2, column=2, padx=12, pady=12, sticky="nsew")

        # Text Reveal Panel Below Buttons
        self.reveal_card = ctk.CTkFrame(self.features_frame, fg_color="#1A1A1A", corner_radius=12)
        self.reveal_card.grid(row=3, column=0, columnspan=3, padx=12, pady=15, sticky="ew")
       
        reveal_label = ctk.CTkLabel(self.reveal_card, text="TEXT REVEAL UTILITY", font=ctk.CTkFont(size=14, weight="bold"), text_color="#3B8ED0")
        reveal_label.pack(anchor="w", padx=15, pady=(10, 5))

        self.reveal_var = ctk.StringVar()
        self.reveal_entry = ctk.CTkEntry(
            self.reveal_card,
            textvariable=self.reveal_var,
            placeholder_text="Tap here to input string for Matrix Reveal...",
            font=ctk.CTkFont(size=16),
            height=45
        )
        self.reveal_entry.pack(side="left", fill="x", expand=True, padx=(15, 10), pady=(0, 15))
        self.reveal_entry.bind("<Button-1>", lambda e: self.show_keyboard(self.reveal_entry))

        reveal_submit = ctk.CTkButton(
            self.reveal_card,
            text="Send Reveal",
            width=150,
            height=45,
            font=ctk.CTkFont(weight="bold"),
            command=self.submit_text_reveal
        )
        reveal_submit.pack(side="right", padx=(0, 15), pady=(0, 15))

    def submit_text_reveal(self):
        text = self.reveal_var.get()
        if text.strip():
            matrix.controlMatrix(f'revtext {text}')
            self.reveal_var.set("")
        self.hide_keyboard()

    # ------------------ FEATURE 2: ON-SCREEN TOUCH KEYBOARD ------------------
    def show_keyboard(self, target_entry):
        if self.has_physical_keyboard:
            return

        if self.keyboard_frame is not None:
            return

        kb_height = int(self.screen_height * 0.45)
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
                    cmd = lambda: target_entry.insert(ctk.END, " ")
                    span = 2
                elif key == "Bksp":
                    cmd = lambda: target_entry.delete(len(target_entry.get())-1, ctk.END)
                    span = 1
                elif key == "Hide":
                    cmd = self.hide_keyboard
                    span = 2
                else:
                    cmd = lambda k=key: target_entry.insert(ctk.END, k.lower())
                    span = 1

                btn = ctk.CTkButton(
                    self.keyboard_frame,
                    text=key,
                    font=ctk.CTkFont(size=18, weight="bold"),
                    fg_color="#2A2A2A" if key not in ["Bksp", "Hide"] else "#4A1A1A",
                    command=cmd
                )
                btn.grid(row=row_idx, column=col_idx, columnspan=span, padx=4, pady=4, sticky="nsew")

    def hide_keyboard(self):
        if self.keyboard_frame and self.keyboard_frame.winfo_exists():
            self.keyboard_frame.destroy()
        self.keyboard_frame = None
        self.focus_set()

    def check_click_outside(self, event):
        if self.keyboard_frame:
            try:
                w = event.widget
                if w in [self.announcement_entry, self.reveal_entry] or (hasattr(w, 'master') and w.master == self.keyboard_frame) or w == self.keyboard_frame:
                    return
                self.hide_keyboard()
            except Exception:
                pass

    # ------------------ BASE N TAB (GENERATOR) ------------------
    def build_basen_tab(self):
        self.basen_frame.grid_columnconfigure((0, 1), weight=1)
        self.basen_frame.grid_rowconfigure(2, weight=1)

        title = ctk.CTkLabel(self.basen_frame, text="BaseN Question Generator", font=ctk.CTkFont(size=24, weight="bold"))
        title.grid(row=0, column=0, columnspan=2, pady=(0, 20), sticky="w")

        self.value_of_choice = ctk.StringVar(value="Select Format")
        self.question_menu = ctk.CTkOptionMenu(self.basen_frame, variable=self.value_of_choice, values=["Binary", "Hexadecimal", "Decimal"], font=ctk.CTkFont(size=16), height=45)
        self.question_menu.grid(row=1, column=0, padx=10, pady=10, sticky="ew")

        submit_button = ctk.CTkButton(self.basen_frame, text='Generate Code', command=self.print_answers, font=ctk.CTkFont(size=16, weight="bold"), height=45)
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
            pass
        if self.winfo_exists():
            self.quit()
            self.destroy()

if __name__ == "__main__":
    app = MatrixControlPanel()
    atexit.register(lambda: app.exit_prog())
    app.mainloop()
