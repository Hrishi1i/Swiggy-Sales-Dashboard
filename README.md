# Swiggy Sales Dashboard

`Swiggy Sales.pbix` is the original Power BI dashboard. `dashboard.py` rebuilds it as a
Plotly Dash web app in a single file, using the same data (`Swiggy Sales.xlsx`), with
the same two pages (Overview, Operational Overview) as tabs. Comments in the file
explain each part.

Run it (PowerShell, in this folder):

```powershell
py -m venv .venv                     # one time: make a private Python for this project
.\.venv\Scripts\Activate.ps1         # every time: switch to it (prompt shows (.venv))
pip install -r requirements.txt      # one time: install Dash, pandas, Plotly, openpyxl
py dashboard.py                      # start the dashboard
```

Open http://127.0.0.1:8051 in a browser. Press `Ctrl+C` in the terminal to stop it.

Note: Gross Profit and Net Profit are worked out in `dashboard.py` (section 2). The
original DAX formulas live inside the `.pbix`, so check them in Power BI and change
those two lines if they differ.
