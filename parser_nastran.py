import re
import json
import pandas as pd
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

class NastranConvergenceParser:

    # Default tolerances used as a fallback if the .f06 header doesn't
    # contain a "Convergence Criteria (CONV)" block (older/edited files).
    DEFAULT_TOLERANCES = {
        "EPSU": 0.01,   # Displacement
        "EPSP": 0.01,   # Residual Force (LOAD)
        "EPSW": 0.10,   # Work
    }

    def __init__(self):
        self.main_line_pattern = re.compile(
            r'^%(?P<step>[+-]?\d+\.\d+E[+-]\d+)\s+'
            r'(?P<inc>\d+)\s+'
            r'(?P<itr>\d+)\s+'
            r'(?P<disp>[+-]?\d+\.\d+E[+-]\d+)\s+'
            r'(?P<load>[+-]?\d+\.\d+E[+-]\d+)'
        )

        # Convergence Criteria (CONV) block, e.g.:
        #   Convergence Criteria (CONV) ..............      UPV
        #             - Displacement   (EPSU) ......    -1.00E-02
        #   Tolerance  - Residual Force (EPSP) ......     1.00E-02
        #             - Work           (EPSW) ......    -1.00E-01
        # Values may be positive or negative in the .f06; we always take
        # the absolute value since tolerance is a magnitude.
        self.tolerance_patterns = {
            "EPSU": re.compile(r'\(EPSU\)\s*\.*\s*([+-]?\d+\.\d+E[+-]\d+)', re.IGNORECASE),
            "EPSP": re.compile(r'\(EPSP\)\s*\.*\s*([+-]?\d+\.\d+E[+-]\d+)', re.IGNORECASE),
            "EPSW": re.compile(r'\(EPSW\)\s*\.*\s*([+-]?\d+\.\d+E[+-]\d+)', re.IGNORECASE),
        }

    def parse_tolerances(self, lines):
        """
        Scan the .f06 header lines for the Convergence Criteria (CONV)
        block and return a dict of {EPSU, EPSP, EPSW} tolerance magnitudes.

        Falls back to DEFAULT_TOLERANCES for any value not found, so a
        missing/edited header never crashes downstream plotting.
        """
        tolerances = dict(self.DEFAULT_TOLERANCES)

        # The block is only a few lines near the top of the file, but we
        # scan the whole header text in one go rather than line-by-line so
        # we don't need to worry about exact line boundaries/wrapping.
        header_text = "\n".join(lines)

        for key, pattern in self.tolerance_patterns.items():
            match = pattern.search(header_text)
            if match:
                tolerances[key] = abs(float(match.group(1)))

        return tolerances

    def save_outputs(df, csv_path):
        df.to_csv(csv_path, index=False)

        tolerances = df.attrs.get("tolerances", {})
        json_path = os.path.splitext(csv_path)[0] + "_tolerances.json"

        with open(json_path, "w") as f:
            json.dump(tolerances, f, indent=2)

    def parse(self, f06_file):

        with open(f06_file, "r", errors="ignore") as f:
            lines = f.readlines()

        tolerances = self.parse_tolerances(lines)

        rows = []
        current = None

        i = 0
        while i < len(lines):

            line = lines[i].rstrip()

            if line.startswith("%"):
                tokens = line.replace("%", "").split()

                # Expected SOL400 convergence line
                if len(tokens) >= 17:

                    current = {
                        "STEP": tokens[0],
                        "INC": tokens[1],
                        "ITR": tokens[2],
                        "DISP": tokens[3],
                        "LOAD": tokens[4],

                        "BIS": tokens[5],
                        "R_FORCE": tokens[6],
                        "TOTL_WORK": tokens[7],
                        "AVG_DISP": tokens[8],
                        "MAX_DISP": tokens[9],

                        "GRID": tokens[10],
                        "COMP": tokens[11],
                        "FACT": tokens[12],
                        "NO": tokens[13],
                        "QNV": tokens[14],
                        "KUD": tokens[15],
                        "TOT_ITR": tokens[16],
                    }

                    rows.append(current)

            i += 1

        df = pd.DataFrame(rows)

        # Stash the tolerances on the DataFrame itself so callers that only
        # capture `df = parser.parse(...)` (as in the original dashboard.py)
        # still have access to them via df.attrs["tolerances"], without
        # needing to change their call signature.
        df.attrs["tolerances"] = tolerances

        return df


class ParserGUI:

    def __init__(self, root):

        self.root = root
        self.root.title("SOL400 Convergence Parser")
        self.root.geometry("900x600")

        self.file_path = ""

        ttk.Button(
            root,
            text="Select F06 File",
            command=self.select_file
        ).pack(pady=10)

        ttk.Button(
            root,
            text="Parse and Save CSV",
            command=self.parse_file
        ).pack(pady=10)

        self.status = tk.Text(root, height=25)
        self.status.pack(fill="both", expand=True)

    def log(self, msg):
        self.status.insert("end", msg + "\n")
        self.status.see("end")

    def select_file(self):

        self.file_path = filedialog.askopenfilename(
            filetypes=[("F06 Files", "*.f06"), ("All Files", "*.*")]
        )

        if self.file_path:
            self.log(f"Selected: {self.file_path}")

    def parse_file(self):

        if not self.file_path:
            messagebox.showerror("Error", "Select F06 file first")
            return

        try:

            parser = NastranConvergenceParser()

            df = parser.parse(self.file_path)

            tol = df.attrs.get("tolerances", {})
            self.log(
                f"Tolerances found - "
                f"EPSU(Disp): {tol.get('EPSU')}  "
                f"EPSP(Force): {tol.get('EPSP')}  "
                f"EPSW(Work): {tol.get('EPSW')}"
            )

            save_file = filedialog.asksaveasfilename(
                defaultextension=".csv",
                filetypes=[("CSV", "*.csv")]
            )

            if save_file:
                df.to_csv(save_file, index=False)

                # df.attrs (in-memory only) is lost on CSV round-trip, so
                # persist the tolerances as a small sidecar JSON file next
                # to the CSV. dashboard.py looks for this file by name when
                # it loads the CSV, so the tolerances survive the
                # parse -> CSV -> dashboard handoff.
                tolerances_path = save_file.rsplit(".", 1)[0] + "_tolerances.json"
                with open(tolerances_path, "w") as tf:
                    json.dump(tol, tf, indent=2)

                self.log(f"Rows Parsed : {len(df)}")
                self.log(f"CSV Saved   : {save_file}")
                self.log(f"Tolerances Saved : {tolerances_path}")

                messagebox.showinfo(
                    "Success",
                    f"{len(df)} iterations exported"
                )
                self.log(f"CSV Created: {self.csv_file}")

        except Exception as e:
            messagebox.showerror("Error", str(e))

if __name__ == "__main__":

    root = tk.Tk()
    ParserGUI(root)
    root.mainloop()