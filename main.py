import os
import time
import threading
import subprocess
import pandas as pd

import customtkinter as ctk

from tkinter import filedialog

from parser_nastran import NastranConvergenceParser


# ---------------------------------------------------
# Theme
# ---------------------------------------------------

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("dark-blue")




class SOL400Analyzer(ctk.CTk):

    def __init__(self):

        super().__init__()

        self.title("SOL400 Convergence Analyzer")
        self.geometry("1400x900")

        self.file_path = None
        self.df = None

        self.build_ui()

    # ------------------------------------------------
    # UI
    # ------------------------------------------------

    def build_ui(self):

        # -------------------------------
        # Header
        # -------------------------------
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", padx=20, pady=15)

        header.grid_columnconfigure(0, weight=1)
        header.grid_columnconfigure(1, weight=0)

        title_frame = ctk.CTkFrame(header, fg_color="transparent")
        title_frame.grid(row=0, column=0, sticky="w")

        title = ctk.CTkLabel(
            title_frame,
            text="ConvergeIQ",
            font=("Segoe UI", 28, "bold")
        )
        title.pack(anchor="w")

        subtitle = ctk.CTkLabel(
            title_frame,
            text="Nonlinear Solver Analytics",
            font=("Segoe UI", 13),
            text_color="gray70"
        )
        subtitle.pack(anchor="w")

        self.export_btn = ctk.CTkButton(
            header,
            text="Export Report",
            width=140,
            height=36,
            corner_radius=8
        )
        self.export_btn.grid(row=0, column=1, sticky="e", padx=10)

        # -------------------------------
        # File Selection Section
        # -------------------------------
        file_frame = ctk.CTkFrame(
            self,
            fg_color="#161b22",
            corner_radius=10
        )
        file_frame.pack(fill="x", padx=20, pady=10)

        file_frame.grid_columnconfigure(0, weight=1)
        file_frame.grid_columnconfigure(1, weight=0)

        self.file_label = ctk.CTkLabel(
            file_frame,
            text="No file selected",
            font=("Segoe UI", 14)
        )
        self.file_label.grid(row=0, column=0, sticky="w", padx=15, pady=12)

        browse_btn = ctk.CTkButton(
            file_frame,
            text="Browse F06",
            command=self.select_file,
            width=120
        )
        browse_btn.grid(row=0, column=1, padx=10)

        # -------------------------------
        # KPI Cards
        # -------------------------------
        cards_frame = ctk.CTkFrame(self)
        cards_frame.pack(fill="x", padx=20, pady=10)

        self.cards = {}

        labels = [
            "Increments",
            "Iterations",
            "Max Disp Conv Ratio",
            "Max Force Conv Ratio",
            "Critical Increment"
        ]

        for i, label in enumerate(labels):
            card = ctk.CTkFrame(
                cards_frame,
                corner_radius=15,
                fg_color="#0f172a"
            )

            card.grid(row=0, column=i, padx=8, pady=8, sticky="nsew")

            title = ctk.CTkLabel(
                card,
                text=label,
                font=("Segoe UI", 12),
                text_color="gray70"
            )
            title.pack(anchor="w", padx=15, pady=(12, 5))

            value = ctk.CTkLabel(
                card,
                text="--",
                font=("Segoe UI", 20, "bold")
            )
            value.pack(anchor="w", padx=15, pady=(0, 12))

            self.cards[label] = value

            cards_frame.grid_columnconfigure(i, weight=1)

        # -------------------------------
        # Solver Insight Panel
        # -------------------------------
        insight_frame = ctk.CTkFrame(self, corner_radius=12)
        insight_frame.pack(fill="both", expand=True, padx=20, pady=15)

        insight_title = ctk.CTkLabel(
            insight_frame,
            text="Solver Insight",
            font=("Segoe UI", 14, "bold")
        )
        insight_title.pack(anchor="w", padx=10, pady=(10, 5))

        self.insight_text = ctk.CTkTextbox(
            insight_frame,
            height=100,
            wrap="word",
            fg_color=("#111827", "#0f172a"),
            border_width=0
        )
        self.insight_text.pack(fill="both", expand=True, padx=10, pady=10)

        # -------------------------------
        # Log Panel (Console inside app)
        # -------------------------------
        log_frame = ctk.CTkFrame(self)
        log_frame.pack(fill="x", padx=20, pady=5)

        self.console = ctk.CTkTextbox(
            log_frame,
            height=120,
            wrap="word",
            fg_color=("#0f172a", "#020617")
        )
        self.console.pack(fill="both", expand=True, padx=10, pady=10)

        # -------------------------------
        # Bottom Controls
        # -------------------------------
        bottom = ctk.CTkFrame(self, fg_color="transparent")
        bottom.pack(fill="x", padx=20, pady=10)

        self.parse_btn = ctk.CTkButton(
            bottom,
            text="Parse File",
            command=self.parse_file
        )
        self.parse_btn.pack(side="left", padx=10)

        self.dashboard_btn = ctk.CTkButton(
            bottom,
            text="Open Dashboard",
            command=self.launch_dashboard,
            state="disabled"
        )
        self.dashboard_btn.pack(side="left", padx=10)

    # ------------------------------------------------

    def create_card(self, parent, title, value):

        card = ctk.CTkFrame(
            parent,
            width=250,
            height=120
        )

        card.pack(
            side="left",
            expand=True,
            fill="x",
            padx=10,
            pady=10
        )

        lbl_title = ctk.CTkLabel(
            card,
            text=title,
            text_color="gray70"
        )

        lbl_title.pack(pady=(20, 5))

        lbl_value = ctk.CTkLabel(
            card,
            text=value,
            font=("Segoe UI", 24, "bold")
        )

        lbl_value.pack()

        card.value_label = lbl_value

        return card

    # ------------------------------------------------

    def log(self, msg):

        timestamp = time.strftime("%H:%M:%S")

        message = f"[{timestamp}] {msg}\n"

        # Print to terminal (optional)
        print(message)

        # ✅ Show inside app UI
        if hasattr(self, "console"):
            self.console.insert("end", message)
            self.console.see("end")

    # ------------------------------------------------

    def select_file(self):

        # ✅ Kill existing dashboard process before new file load
        if hasattr(self, "dash_process") and self.dash_process:
            try:
                self.dash_process.kill()
                self.log("🛑 Previous dashboard closed")
            except:
                pass

        path = filedialog.askopenfilename(
            filetypes=[("F06 Files", "*.f06")]
        )

        if path:
            # ✅ Clear log FIRST
            self.console.delete("1.0", "end")

            self.file_path = path

            # ✅ Update UI label
            self.file_label.configure(text=os.path.basename(path))

            # ✅ Reset previous results
            self.df = None

            # Reset KPI cards
            for key in self.cards:
                self.cards[key].configure(text="--")

            # Clear insight box
            self.insight_text.delete("1.0", "end")

            # Disable dashboard button again
            self.dashboard_btn.configure(state="disabled")

            # ✅ NOW log (this will stay visible)
            self.log(f"✅ File loaded: {os.path.basename(path)}")
            self.log(f"📂 Path: {path}")

    # ------------------------------------------------

    def parse_file(self):

        threading.Thread(
            target=self._parse,
            daemon=True
        ).start()

    # ------------------------------------------------

    def _parse(self):

        if not self.file_path:
            self.log("ERROR : No file selected")
            return

        try:
            self.log(f"🚀 Parsing started for: {os.path.basename(self.file_path)}")

            parser = NastranConvergenceParser()

            self.df = parser.parse(self.file_path)

            # ✅ FIX 1: Convert numeric columns (CRITICAL)
            numeric_cols = [
                "STEP",
                "INC",
                "ITR",
                "TOT_ITR",
                "DISP",
                "LOAD",
                "R_FORCE",
                "TOTL_WORK",
                "AVG_DISP",
                "MAX_DISP",
                "BIS"
            ]

            for col in numeric_cols:
                if col in self.df.columns:
                    self.df[col] = pd.to_numeric(self.df[col], errors="coerce")

            rows = len(self.df)

            self.log(f"{rows} iterations found")

            os.makedirs("output", exist_ok=True)

            import time

            base = os.path.splitext(os.path.basename(self.file_path))[0]
            timestamp = time.strftime("%Y%m%d_%H%M%S")

            filename = f"{base}_{timestamp}"

            self.csv_file = os.path.abspath(
                os.path.join(
                    os.path.dirname(__file__),
                    "output",
                    f"{filename}.csv"
                )
            )

            self.df.to_csv(self.csv_file, index=False)

            # ✅ Save tolerances JSON
            import json

            tolerances = self.df.attrs.get("tolerances", {})

            tolerances_path = os.path.splitext(self.csv_file)[0] + "_tolerances.json"

            with open(tolerances_path, "w") as tf:
                json.dump(tolerances, tf, indent=2)

            self.log(f"Tolerances saved: {tolerances_path}")
            self.log(f"✅ Parsing completed for: {filename}.f06")
            self.log(f"📄 CSV saved at: {self.csv_file}")
            self.log(f"📄 JSON saved at: {tolerances_path}")

            # ✅ FIX 2: UI updates safely on main thread
            self.after(0, self.update_cards)
            self.after(0, self.update_insight)
            self.after(0, lambda: self.dashboard_btn.configure(state="normal"))

        except Exception as e:
            self.log(f"ERROR : {e}")


    # ----------------------------------------------
    def update_cards(self):

        df = self.df

        self.cards["Increments"].configure(text=str(df["INC"].max()))
        self.cards["Iterations"].configure(text=str(len(df)))
        self.cards["Max Disp Conv Ratio"].configure(text=f"{df['DISP'].max():.3E}")
        self.cards["Max Force Conv Ratio"].configure(text=f"{df['LOAD'].max():.3E}")

        critical_idx = df["LOAD"].idxmax()
        critical_inc = int(df.loc[critical_idx, "INC"])

        self.cards["Critical Increment"].configure(text=str(critical_inc))

    # ------------------------------------------------
    def update_insight(self):

        df = self.df

        total_inc = df["INC"].max()
        total_itr = len(df)

        max_force = df["LOAD"].max()
        max_disp = df["DISP"].max()

        insight = (
            f"Simulation completed {total_inc} increments with {total_itr} iterations.\n"
            f"Maximum force residual convergence ratio: {max_force:.3E}\n"
            f"Maximum displacement convergence ratio: {max_disp:.3E}"
        )

        self.insight_text.delete("1.0", "end")
        self.insight_text.insert("end", insight)

    def launch_dashboard(self):

        import sys

        self.log(f"Launching dashboard with: {self.csv_file}")

        try:
            # ✅ kill previous instance cleanly
            if hasattr(self, "dash_process") and self.dash_process:
                self.dash_process.kill()  # ✅ stronger than terminate

            self.dash_process = subprocess.Popen(
                [
                    sys.executable,
                    os.path.join(os.path.dirname(__file__), "dashboard_new.py"),
                    self.csv_file
                ],
                cwd=os.path.dirname(__file__)
            )

            self.log("Dashboard launched successfully")

        except Exception as e:
            self.log(f"ERROR launching dashboard: {e}")

    def kill_dash(self):
        try:
            subprocess.call("taskkill /F /IM python.exe", stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except:
            pass


# ----------------------------------------------------

if __name__ == "__main__":

    app = SOL400Analyzer()

    app.mainloop()