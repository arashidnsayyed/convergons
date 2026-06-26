import json
import os
import pandas as pd
import tkinter as tk
from tkinter import filedialog

import sys

csv_file = sys.argv[1]

print("✅ DASH USING FILE:", csv_file)



from dash import Dash, dcc, html, dash_table, Input, Output, callback
import plotly.express as px

# --------------------------------------------------
# Load CSV
# --------------------------------------------------

# root = tk.Tk()
# root.withdraw()
#
# csv_file = filedialog.askopenfilename(
#     title="Select Convergence CSV",
#     filetypes=[("CSV Files", "*.csv")]
import sys
import os

csv_file = sys.argv[1]
print("✅ DASH USING FILE:", csv_file)

if not csv_file:
    raise Exception("No CSV selected")

df = pd.read_csv(csv_file)

# ✅ FORCE release file immediately
df = df.copy()
filename_display = os.path.basename(csv_file)

# --------------------------------------------------
# Load Convergence Tolerances
# --------------------------------------------------
# parser_nastran.py reads the "Convergence Criteria (CONV)" block from the
# .f06 header (EPSU = Displacement, EPSP = Residual Force, EPSW = Work) and
# saves it as a "<csv_name>_tolerances.json" sidecar next to the CSV when
# exporting. We look for that file here so the dashboard plots against the
# tolerances that were actually used for this run, instead of a hardcoded
# 0.01. If the sidecar isn't found (e.g. CSV came from somewhere else),
# fall back to the SOL400 defaults.

DEFAULT_TOLERANCES = {
    "EPSU": 0.01,   # Displacement
    "EPSP": 0.01,   # Residual Force (LOAD)
    "EPSW": 0.10,   # Work
}

tolerances_path = os.path.splitext(csv_file)[0] + "_tolerances.json"

if os.path.exists(tolerances_path):
    with open(tolerances_path, "r") as tf:
        loaded = json.load(tf)
    tolerances = dict(DEFAULT_TOLERANCES)
    tolerances.update({k: abs(float(v)) for k, v in loaded.items()})
else:
    tolerances = DEFAULT_TOLERANCES

disp_tolerance = tolerances["EPSU"]
force_tolerance = tolerances["EPSP"]
work_tolerance = tolerances["EPSW"]

# --------------------------------------------------
# Convert Numeric Columns
# --------------------------------------------------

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
    if col in df.columns:
        df[col] = pd.to_numeric(df[col], errors="coerce")

# TOT_ITR is the global iteration counter (1,2,3...). Force it to plain
# integers so the X axis shows whole numbers only (1,2,3,4,5...), not
# decimal ticks like 1, 1.5, 2, 2.5.
df["TOT_ITR"] = df["TOT_ITR"].astype(int)

# --------------------------------------------------
# KPIs
# --------------------------------------------------

total_inc = int(df["INC"].max())

total_itr = len(df)

max_load = df["LOAD"].max()

max_disp = df["DISP"].max()

# # --------------------------------------------------
# # Solver Health
# # --------------------------------------------------
# # Thresholds are now driven by the actual EPSP (Residual Force) tolerance
# # parsed from the .f06 header rather than a hardcoded 0.01 / 0.1.
#
# if max_load < force_tolerance:
#     health = "🟢 CONVERGED"
#     health_color = "#22c55e"
# elif max_load < force_tolerance * 10:
#     health = "🟡 WARNING"
#     health_color = "#f59e0b"
# else:
#     health = "🔴 DIVERGING"
#     health_color = "#ef4444"

# Critical Increment

critical_idx = df["LOAD"].idxmax()
critical_increment = int(df.loc[critical_idx, "INC"])

# --------------------------------------------------
# Graphs
# --------------------------------------------------

fig_disp_ratio = px.line(
    df,
    x="TOT_ITR",
    y="DISP",
    markers=True,
    title="Displacement Convergence Ratio vs Total Iteration"
)
fig_disp_ratio.update_xaxes(dtick=1, tick0=1)
fig_disp_ratio.add_hline(
    y=disp_tolerance,
    line_dash="dash",
    line_color="red",
    annotation_text=f"{disp_tolerance:.2E} tolerance (EPSU)"
)

fig_force_ratio = px.line(
    df,
    x="TOT_ITR",
    y="LOAD",
    markers=True,
    title="Force Residual Convergence Ratio vs Total Iteration"
)
fig_force_ratio.update_xaxes(dtick=1, tick0=1)
fig_force_ratio.add_hline(
    y=force_tolerance,
    line_dash="dash",
    line_color="red",
    annotation_text=f"{force_tolerance:.2E} tolerance (EPSP)"
)

# # --------------------------------------------------
# # Convergons Timeline
# # --------------------------------------------------
#
# fig_convergons = px.scatter(
#     df,
#     x="INC",
#     y="LOAD",
#
#     # Color by total iteration number
#     color="TOT_ITR",
#
#     # Red -> Orange -> Yellow -> Green progression
#     color_continuous_scale=[
#         (0.00, "#ff0000"),   # Red
#         (0.25, "#ff7f00"),   # Orange
#         (0.50, "#ffff00"),   # Yellow
#         (0.75, "#7fff00"),   # Light Green
#         (1.00, "#00cc00")    # Green
#     ],
#
#     hover_data=[
#         "INC",
#         "ITR",
#         "TOT_ITR",
#         "LOAD"
#     ],
#
#     title="Convergons Timeline - Force Residual Convergence Ratio"
# )
#
# fig_convergons.update_traces(
#     marker=dict(
#         size=10,
#         line=dict(width=1, color="black")
#     )
# )
#
# fig_convergons.update_xaxes(
#     dtick=1,
#     tick0=1,
#     title="Total time or Inc. #"
# )
#
# fig_convergons.update_yaxes(
#     title="Force Conv. Ratio"
# )
#
# fig_convergons.add_hline(
#     y=force_tolerance,
#     line_dash="dash",
#     line_color="red",
#     annotation_text=f"{force_tolerance:.2E} tolerance (EPSP)"
# )
#
# fig_convergons.update_coloraxes(
#     colorbar_title="Iteration"
# )
# --------------------------------------------------
# Convergons Timeline
# --------------------------------------------------

fig_convergons = px.scatter(
    df,
    x="INC",
    y="LOAD",

    hover_data=[
        "INC",
        "ITR",
        "TOT_ITR",
        "LOAD"
    ],

    title="Convergons Timeline - Force Residual Convergence Ratio"
)
fig_convergons_step = px.scatter(
    df,
    x="STEP",        # ✅ STEP (time)
    y="LOAD",

    hover_data=[
        "STEP",
        "INC",
        "ITR",
        "TOT_ITR",
        "LOAD"
    ],

    title="Convergons Timeline vs Time (STEP) - Force Residual"
)

fig_convergons_step.update_traces(
    marker=dict(
        size=10,
        color="#10b981",   # greenish (different from INC graph)
        line=dict(
            width=1,
            color="black"
        )
    )
)

fig_convergons_step.update_xaxes(
    title="Time (STEP)"
)

fig_convergons_step.update_yaxes(
    title="Force Conv. Ratio"
)

fig_convergons_step.add_hline(
    y=force_tolerance,
    line_dash="dash",
    line_color="red",
    annotation_text=f"{force_tolerance:.2E} tolerance (EPSP)"
)

fig_convergons.update_traces(
    marker=dict(
        size=10,
        color="#4F81BD",      # Same color for all points
        line=dict(
            width=1,
            color="black"
        )
    )
)

fig_convergons.update_xaxes(
    dtick=1,
    tick0=1,
    title="Inc"
)

fig_convergons.update_yaxes(
    title="Force Conv. Ratio"
)

fig_convergons.add_hline(
    y=force_tolerance,
    line_dash="dash",
    line_color="red",
    annotation_text=f"{force_tolerance:.2E} tolerance (EPSP)"
)

# --------------------------------------------------
# Dashboard
# --------------------------------------------------

app = Dash(__name__)

card_style = {

    "backgroundColor": "#1b2238",
    "padding": "25px",
    "margin": "6px",
    "borderRadius": "15px",
    "display": "inline-block",
    "width": "15%",
    "color": "white",
    "boxShadow": "0px 4px 12px rgba(0,0,0,0.35)"
}

app.layout = html.Div(

    style={
        "backgroundColor": "#0f172a",
        "padding": "20px"
    },

    children=[

        html.H1(
            "ConvergeIQ",
            style={
                "color": "white",
                "fontSize": "42px"
            }
        ),

        html.P(
            "Nonlinear Solver Analytics",
            style={
                "color": "#94a3b8",
                "fontSize": "18px"
            }
        ),
        html.Button(

            "Export Report",

            id="btn-export-report",

            style={
                "backgroundColor": "#2563eb",
                "color": "white",
                "padding": "12px 20px",
                "border": "none",
                "borderRadius": "10px",
                "fontWeight": "bold",
                "marginBottom": "20px"
            }
        ),

        dcc.Download(id="download-report"),

        html.Div([

            html.Div([
                html.H4("Increments"),
                html.H2(total_inc)
            ], style=card_style),

            html.Div([
                html.H4("Iterations"),
                html.H2(total_itr)
            ], style=card_style),

            html.Div([
                html.H4("Max Disp Conv Ratio"),
                html.H2(f"{max_disp:.3E}")
            ], style=card_style),

            html.Div([
                html.H4("Max Force Conv Ratio"),
                html.H2(f"{max_load:.3E}")
            ], style=card_style),

            html.Div([
                html.H4("Critical Increment"),
                html.H2(str(critical_increment))
            ], style=card_style),

            # html.Div(

            #     health,
            #
            #     style={
            #
            #         "backgroundColor": "#1b2238",
            #         "padding": "15px",
            #         "marginTop": "15px",
            #         "marginBottom": "20px",
            #         "borderRadius": "12px",
            #
            #         "textAlign": "center",
            #
            #         "fontSize": "24px",
            #
            #         "fontWeight": "bold",
            #
            #         "color": health_color
            #
            #     }
            # ),
            html.Div([

                html.H3(
                    "Solver Insight",
                    style={"color": "white"}
                ),

                html.P(

                    f"""
                    Simulation completed {total_inc} increments
                    with {total_itr} iterations.

                    Highest force residual occurred in
                    increment {critical_increment}.

                    Maximum force residual convergence ratio:
                    {max_load:.3E} (tolerance EPSP: {force_tolerance:.2E})

                    Maximum displacement convergence ratio:
                    {max_disp:.3E} (tolerance EPSU: {disp_tolerance:.2E})
                    """,

                    style={
                        "color": "#cbd5e1",
                        "fontSize": "18px"
                    }
                )

            ],

                style={

                    "backgroundColor": "#1b2238",
                    "padding": "20px",
                    "borderRadius": "12px",
                    "marginBottom": "20px"
                })

        ]),

        dcc.Graph(
            figure=fig_disp_ratio
        ),

        dcc.Graph(
            figure=fig_force_ratio
        ),

        dcc.Graph(
            figure=fig_convergons
        ),
        dcc.Graph(
            figure=fig_convergons_step
        ),


        html.H3(
            "Raw Data",
            style={"color": "white", "marginTop": "20px"}
        ),

        dash_table.DataTable(
            data=df.to_dict("records"),
            columns=[
                {"name": i, "id": i}
                for i in df.columns
            ],
            page_size=20,
            style_table={"overflowX": "auto"}
        )

    ]
)

# --------------------------------------------------
# Export Report Callback
# --------------------------------------------------

@callback(
    Output("download-report", "data"),
    Input("btn-export-report", "n_clicks"),
    prevent_initial_call=True
)
def export_report(n_clicks):

    # Embed the actual Plotly.js bundle that matches the installed plotly
    # package version. A mismatched/hardcoded CDN version can silently fail
    # to decode the binary-encoded trace data plotly>=5.x emits, leaving
    # charts looking empty (axes render, data does not).
    charts_html_parts = []
    for idx, fig in enumerate([fig_disp_ratio, fig_force_ratio, fig_convergons, fig_convergons_step]):
        charts_html_parts.append(
            fig.to_html(
                full_html=False,
                include_plotlyjs=("cdn" if idx == 0 else False)
            )
        )
    charts_html = "".join(charts_html_parts)

    table_html = df.to_html(index=False, border=0, classes="data-table")

    report_html = f"""
    <html>
    <head>
        <meta charset="utf-8">
        <title>ConvergeIQ Report</title>
        <style>
            body {{
                background-color: #0f172a;
                color: white;
                font-family: Arial, sans-serif;
                padding: 30px;
            }}
            h1 {{ font-size: 36px; }}
            .kpi-row {{
                display: flex;
                flex-wrap: wrap;
                gap: 12px;
                margin: 20px 0;
            }}
            .kpi-card {{
                background-color: #1b2238;
                padding: 20px;
                border-radius: 12px;
                min-width: 180px;
            }}
            .kpi-card h4 {{ margin: 0 0 8px 0; color: #94a3b8; }}
            .kpi-card h2 {{ margin: 0; }}
            .insight-box {{
                background-color: #1b2238;
                padding: 20px;
                border-radius: 12px;
                margin: 20px 0;
                font-size: 16px;
                line-height: 1.6;
                color: #cbd5e1;
            }}
            .health {{
                text-align: center;
                font-size: 22px;
                font-weight: bold;
                padding: 15px;
                background-color: #1b2238;
                border-radius: 12px;
                margin: 20px 0;
                color: {health_color};
            }}
            table.data-table {{
                width: 100%;
                border-collapse: collapse;
                margin-top: 20px;
                font-size: 13px;
            }}
            table.data-table th, table.data-table td {{
                border: 1px solid #334155;
                padding: 6px 10px;
                text-align: right;
            }}
            table.data-table th {{
                background-color: #1b2238;
            }}
        </style>
    </head>
    <body>
        <h1>ConvergeIQ - Solver Convergence Report</h1>
        <p>Nonlinear Solver Analytics</p>

        <div class="kpi-row">
            <div class="kpi-card"><h4>Increments</h4><h2>{total_inc}</h2></div>
            <div class="kpi-card"><h4>Iterations</h4><h2>{total_itr}</h2></div>
            <div class="kpi-card"><h4>Max Disp Conv Ratio</h4><h2>{max_disp:.3E}</h2></div>
            <div class="kpi-card"><h4>Max Force Conv Ratio</h4><h2>{max_load:.3E}</h2></div>
            <div class="kpi-card"><h4>Critical Increment</h4><h2>{critical_increment}</h2></div>
        </div>

        <div class="health">{health}</div>

        <div class="insight-box">
            <h3>Solver Insight</h3>
            <p>
                Simulation completed {total_inc} increments with {total_itr} iterations.<br>
                Highest force residual occurred in increment {critical_increment}.<br>
                Maximum force residual convergence ratio: {max_load:.3E} (tolerance EPSP: {force_tolerance:.2E})<br>
                Maximum displacement convergence ratio: {max_disp:.3E} (tolerance EPSU: {disp_tolerance:.2E})
            </p>
        </div>

        {charts_html}

        <h3>Raw Data</h3>
        {table_html}
    </body>
    </html>
    """

    return dict(content=report_html, filename="ConvergeIQ_Report.html")

if __name__ == "__main__":
    import random

    port = random.randint(8050, 9000)

    import webbrowser
    from threading import Timer

    def open_browser():
        import time

        url = f"http://127.0.0.1:{port}/?t={int(time.time())}"
        webbrowser.open(url)

    # ✅ delay is IMPORTANT so server starts first
    Timer(1.5, open_browser).start()

    app.run(
        debug=False,
        use_reloader=False,
        host="127.0.0.1",
        port=port
    )
    print("ROWS IN DASH:", len(df))
    html.H4(f"File: {os.path.basename(csv_file)}")

