"""
Swiggy Sales dashboard: a Plotly Dash rebuild of "Swiggy Sales.pbix".

The whole dashboard lives in this one file, read top to bottom:
  1. Load the data            (like Power BI's "Get data")
  2. Add calculated columns   (like Power BI measures)
  3. Build each chart         (one small function per visual)
  4. Lay out the two pages    (tabs, like Power BI's page tabs)
  5. Wire up the filters      (like slicers: a "callback" redraws charts)

Run it:   py dashboard.py      then open http://127.0.0.1:8051 in a browser.
Stop it:  press Ctrl+C in the terminal.

Power BI pages it copies:
  Overview
    - Cards: Number of Cities, Order Count, Total Revenue, Total Order Value
    - City slicer
    - Map: Order Value across Indian cities
    - Top Restaurants by Average Ratings
    - Average Customer Ratings by Area
    - Restaurant Count by Food Category (pie)
  Operational Overview
    - Slicers: Order Value, Delivery Mode, City, Month, Payment Mode
    - Operational Cost vs Revenue (100% stacked bar)
    - Average Delivery Time by City
    - Profit/Loss by City
    - Platform Fees by Month
    - Card: Gross Profit
"""

from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from dash import Dash, Input, Output, dcc, html

# ---------------------------------------------------------------------------
# 1. LOAD THE DATA
# ---------------------------------------------------------------------------
HERE = Path(__file__).parent
# read_excel needs the "openpyxl" package (it is in requirements.txt).
df = pd.read_excel(HERE / "Swiggy Sales.xlsx", sheet_name="Sheet1")

# Excel sometimes stores dates as plain numbers (days since 1899-12-30).
# If that happened, turn them back into real dates.
if not pd.api.types.is_datetime64_any_dtype(df["Order Date"]):
    df["Order Date"] = pd.to_datetime(df["Order Date"], unit="D", origin="1899-12-30")
df["Month"] = df["Order Date"].dt.to_period("M").dt.to_timestamp()

# ---------------------------------------------------------------------------
# 2. CALCULATED COLUMNS (the Power BI measures)
# ---------------------------------------------------------------------------
# NOTE: the exact DAX formulas for these two measures are stored inside the
# .pbix model and can't be read from here. These are our best reading of the
# columns; open the .pbix in Power BI (Modeling > the measure) and change
# these two lines if your formulas were different.
df["Gross Profit"] = df["Swiggy Revenue"] - df["Operational_Costs"]
df["Net Profit"] = df["Gross Profit"] - df["Discount_Applied"]

# "Food type" holds lists like "Biryani,Chinese,North Indian". We keep the
# first cuisine as the restaurant's main food category.
df["Main Food Type"] = df["Food type"].str.split(",").str[0].str.strip()

# Rough centre of each city, so the map knows where to draw the bubbles.
CITY_LOCATION = {
    "Ahmedabad": (23.02, 72.57), "Bangalore": (12.97, 77.59),
    "Chennai": (13.08, 80.27),   "Delhi": (28.61, 77.21),
    "Hyderabad": (17.39, 78.49), "Kolkata": (22.57, 88.36),
    "Mumbai": (19.08, 72.88),    "Pune": (18.52, 73.86),
    "Surat": (21.17, 72.83),
}

# ---------------------------------------------------------------------------
# COLOURS AND STYLE
# ---------------------------------------------------------------------------
ORANGE = "#f47230"     # Swiggy-style orange: header and main bars
BLUE = "#257de0"       # second series
RED = "#ec4647"        # losses
PIE_COLOURS = ["#257de0", "#f47230", "#00b894", "#f2a600",
               "#ee7fac", "#008a17", "#6a4ce2", "#c2c2c2"]  # last = "Other"

INK = "#191919"
INK_SOFT = "#666666"
GRID = "#e7e7e7"
PAGE = "#f9f9f9"
CARD = "#ffffff"
FONT = 'system-ui, -apple-system, "Segoe UI", sans-serif'


def style_figure(fig, title):
    """Give every chart the same clean look (like a Power BI theme file)."""
    fig.update_layout(
        title={"text": title, "x": 0.02, "font": {"size": 15, "color": INK}},
        font={"family": FONT, "color": INK_SOFT, "size": 12},
        paper_bgcolor=CARD,
        plot_bgcolor=CARD,
        margin={"l": 50, "r": 20, "t": 50, "b": 40},
        legend={"orientation": "h", "y": -0.2, "title": None},
        hoverlabel={"font_family": FONT},
    )
    fig.update_xaxes(showgrid=False, linecolor="#c2c2c2", title=None)
    fig.update_yaxes(gridcolor=GRID, zeroline=False, title=None)
    return fig


def short(x):
    """Format big numbers for cards: 2.61M, 412.6K."""
    if abs(x) >= 1_000_000:
        return f"{x / 1_000_000:,.2f}M"
    if abs(x) >= 1_000:
        return f"{x / 1_000:,.1f}K"
    return f"{x:,.0f}"


# ---------------------------------------------------------------------------
# 3a. OVERVIEW PAGE VISUALS
# ---------------------------------------------------------------------------

def city_map(data):
    """Map: one bubble per city, bubble size = total order value."""
    city = data.groupby("City", as_index=False)["Order_Value"].sum()
    city["lat"] = city["City"].map(lambda c: CITY_LOCATION[c][0])
    city["lon"] = city["City"].map(lambda c: CITY_LOCATION[c][1])
    fig = px.scatter_geo(city, lat="lat", lon="lon", size="Order_Value",
                         hover_name="City", size_max=40,
                         hover_data={"lat": False, "lon": False,
                                     "Order_Value": ":,.0f"})
    fig.update_traces(marker={"color": ORANGE, "line": {"color": CARD, "width": 2}})
    # Zoom the world map in on India.
    fig.update_geos(lataxis_range=[6, 36], lonaxis_range=[66, 98],
                    showcountries=True, countrycolor="#c2c2c2",
                    showland=True, landcolor="#f3f3f3",
                    showocean=False, showframe=False)
    style_figure(fig, "Order Value Distribution Across Indian Cities")
    fig.update_layout(margin={"l": 0, "r": 0, "t": 50, "b": 0}, height=520)
    return fig


def top_restaurants(data, n=10):
    """Top 10 restaurants by their average rating.

    Power BI summed the ratings (a restaurant with more orders looked better).
    Here we take the average, which is what the title promises. Bars, not a
    line, because restaurants are separate things, not points in time.
    """
    r = (data.groupby("Restaurant", as_index=False)
             .agg(rating=("Avg ratings", "mean"), orders=("ID", "count"))
             .sort_values(["rating", "orders"], ascending=False)
             .head(n)
             .sort_values("rating"))          # best ends up at the top
    fig = px.bar(r, x="rating", y="Restaurant", orientation="h",
                 hover_data={"orders": True, "rating": ":.2f"})
    fig.update_traces(marker_color=ORANGE, marker_cornerradius=4)
    fig.update_xaxes(range=[0, 5])
    return style_figure(fig, "Top Restaurants by Average Rating")


def ratings_by_area(data, n=10, min_orders=20):
    """Average customer rating for the 10 best-rated areas (columns).

    There are 800+ areas, many with only one or two orders. An area with a
    single 5-star order would top the chart by luck, so we only rank areas
    with at least 20 orders (or all areas, if a filter leaves fewer).
    """
    a = data.groupby("Area", as_index=False).agg(
        **{"Avg ratings": ("Avg ratings", "mean"), "orders": ("ID", "count")})
    busy = a[a["orders"] >= min_orders]
    a = (busy if len(busy) else a).sort_values("Avg ratings", ascending=False).head(n)
    fig = px.bar(a, x="Area", y="Avg ratings", text="Avg ratings")
    fig.update_traces(marker_color=BLUE, marker_cornerradius=4,
                      texttemplate="%{y:.2f}", textposition="outside")
    fig.update_yaxes(range=[0, 5])
    return style_figure(fig, "Average Customer Ratings by Area (top 10, 20+ orders)")


def food_pie(data, n=7):
    """Pie: how many restaurants serve each main food type.

    Only the 7 biggest slices get their own colour; the rest are "Other",
    because a pie with dozens of thin slices can't be read.
    """
    counts = (data.drop_duplicates("Restaurant")["Main Food Type"]
                  .value_counts())
    top = counts.head(n)
    if len(counts) > n:
        top = pd.concat([top, pd.Series({"Other": counts.iloc[n:].sum()})])
    fig = go.Figure(go.Pie(labels=top.index, values=top.values, hole=0.45,
                           sort=False,
                           marker={"colors": PIE_COLOURS[:len(top)],
                                   "line": {"color": CARD, "width": 2}}))
    return style_figure(fig, "Restaurant Count by Food Category")


# ---------------------------------------------------------------------------
# 3b. OPERATIONAL OVERVIEW PAGE VISUALS
# ---------------------------------------------------------------------------

def cost_vs_revenue(data):
    """100% stacked bar: per city, how revenue compares with operating cost."""
    c = data.groupby("City", as_index=False)[["Operational_Costs", "Swiggy Revenue"]].sum()
    total = c["Operational_Costs"] + c["Swiggy Revenue"]
    fig = go.Figure()
    for col, colour, name in [("Swiggy Revenue", BLUE, "Revenue"),
                              ("Operational_Costs", ORANGE, "Operational cost")]:
        fig.add_bar(y=c["City"], x=c[col] / total * 100, name=name,
                    orientation="h", marker_color=colour,
                    customdata=c[col],
                    hovertemplate="%{y}: %{x:.1f}% (%{customdata:,.0f})<extra>" + name + "</extra>")
    fig.update_layout(barmode="stack", bargap=0.3)
    fig.update_xaxes(ticksuffix="%", range=[0, 100])
    return style_figure(fig, "Operational Cost vs Revenue")


def delivery_time(data):
    """Average delivery time (minutes) per city, slowest first."""
    d = (data.groupby("City", as_index=False)["Delivery time"].mean()
             .sort_values("Delivery time", ascending=False))
    fig = px.bar(d, x="City", y="Delivery time", text="Delivery time")
    fig.update_traces(marker_color=BLUE, marker_cornerradius=4,
                      texttemplate="%{y:.0f} min", textposition="outside")
    return style_figure(fig, "Average Delivery Time by City")


def profit_loss(data):
    """Net profit per city. Blue = profit, red = loss."""
    p = (data.groupby("City", as_index=False)["Net Profit"].sum()
             .sort_values("Net Profit", ascending=False))
    colours = [BLUE if v >= 0 else RED for v in p["Net Profit"]]
    fig = go.Figure(go.Bar(x=p["City"], y=p["Net Profit"], marker_color=colours,
                           marker_cornerradius=4,
                           hovertemplate="%{x}: %{y:,.0f}<extra></extra>"))
    fig.update_yaxes(zeroline=True, zerolinecolor="#c2c2c2")
    return style_figure(fig, "Profit/Loss by City")


def platform_fees(data):
    """Total platform fees collected each month."""
    m = data.groupby("Month", as_index=False)["Platform_Fee"].sum()
    fig = px.bar(m, x="Month", y="Platform_Fee")
    fig.update_traces(marker_color=ORANGE, marker_cornerradius=4,
                      hovertemplate="%{x|%b %Y}: %{y:,.0f}<extra></extra>")
    fig.update_xaxes(dtick="M1", tickformat="%b")
    return style_figure(fig, "Platform Fees by Month")


# ---------------------------------------------------------------------------
# 4. LAYOUT: a header, then two tabs (the two Power BI pages)
# ---------------------------------------------------------------------------
BOX = {"background": CARD, "borderRadius": "8px", "padding": "8px",
       "boxShadow": "0 0 0 1px rgba(11,11,11,0.10)"}
GRID_STYLE = {"display": "grid", "gap": "16px",
              "gridTemplateColumns": "repeat(auto-fit, minmax(380px, 1fr))"}


def stat_card(label, value_id):
    """A KPI card: small grey label on top, big number underneath."""
    return html.Div(style={**BOX, "padding": "16px 20px"}, children=[
        html.Div(label, style={"color": INK_SOFT}),
        html.Div(id=value_id, style={"fontSize": "32px", "fontWeight": 600}),
    ])


def slicer(label, component):
    """A labelled filter box for the filter row."""
    return html.Div(style={"minWidth": "180px", "flex": "1"}, children=[
        html.Label(label, style={"color": INK_SOFT}), component])


cities = sorted(df["City"].unique())
months = sorted(df["Month"].unique())
lo, hi = int(df["Order_Value"].min()), int(df["Order_Value"].max())

overview = html.Div(style={"padding": "16px 0"}, children=[
    html.Div(style={"display": "flex", "gap": "16px", "marginBottom": "16px"}, children=[
        slicer("City", dcc.Dropdown(id="ov-city", options=cities, multi=True,
                                    placeholder="All cities")),
    ]),
    html.Div(style={**GRID_STYLE, "gridTemplateColumns":
                    "repeat(auto-fit, minmax(200px, 1fr))", "marginBottom": "16px"},
             children=[stat_card("Number of Cities", "kpi-cities"),
                       stat_card("Order Count", "kpi-orders"),
                       stat_card("Total Revenue", "kpi-revenue"),
                       stat_card("Total Order Value", "kpi-value")]),
    html.Div(style=GRID_STYLE, children=[
        html.Div(dcc.Graph(id="ov-map"), style=BOX),
        html.Div(dcc.Graph(id="ov-restaurants"), style=BOX),
        html.Div(dcc.Graph(id="ov-areas"), style=BOX),
        html.Div(dcc.Graph(id="ov-food"), style=BOX),
    ]),
])

operational = html.Div(style={"padding": "16px 0"}, children=[
    html.Div(style={"display": "flex", "gap": "16px", "flexWrap": "wrap",
                    "marginBottom": "16px"}, children=[
        slicer("Order Value", dcc.RangeSlider(
            id="op-value", min=lo, max=hi, value=[lo, hi],
            tooltip={"placement": "bottom", "always_visible": False})),
        slicer("Delivery Mode", dcc.Dropdown(
            id="op-delivery", options=sorted(df["Delivery Mode"].unique()),
            multi=True, placeholder="All")),
        slicer("City", dcc.Dropdown(id="op-city", options=cities, multi=True,
                                    placeholder="All")),
        slicer("Month", dcc.Dropdown(
            id="op-month",
            options=[{"label": pd.Timestamp(m).strftime("%b %Y"),
                      "value": pd.Timestamp(m).isoformat()} for m in months],
            multi=True, placeholder="All")),
        slicer("Payment Mode", dcc.Dropdown(
            id="op-payment", options=sorted(df["Payment Mode"].unique()),
            multi=True, placeholder="All")),
    ]),
    html.Div(style={**GRID_STYLE, "marginBottom": "16px"},
             children=[stat_card("Gross Profit", "kpi-gross")]),
    html.Div(style=GRID_STYLE, children=[
        html.Div(dcc.Graph(id="op-cost"), style=BOX),
        html.Div(dcc.Graph(id="op-delivery-time"), style=BOX),
        html.Div(dcc.Graph(id="op-profit"), style=BOX),
        html.Div(dcc.Graph(id="op-fees"), style=BOX),
    ]),
])

app = Dash(__name__, title="Swiggy Sales")

app.layout = html.Div(
    style={"background": PAGE, "fontFamily": FONT, "color": INK,
           "padding": "16px", "minHeight": "100vh"},
    children=[
        # Orange banner across the top, like the shape in the Power BI header.
        html.Div("Swiggy Sales Dashboard",
                 style={"background": ORANGE, "color": "#ffffff",
                        "padding": "20px 24px", "borderRadius": "8px",
                        "fontSize": "28px", "fontWeight": 600}),
        dcc.Tabs(value="overview", children=[
            dcc.Tab(label="Overview", value="overview", children=overview),
            dcc.Tab(label="Operational Overview", value="ops", children=operational),
        ]),
    ],
)


# ---------------------------------------------------------------------------
# 5. CALLBACKS: one per page
# ---------------------------------------------------------------------------
# Dash runs the function whenever one of its Inputs changes, and puts the
# returned values into the Outputs, in the same order.

@app.callback(
    Output("kpi-cities", "children"),
    Output("kpi-orders", "children"),
    Output("kpi-revenue", "children"),
    Output("kpi-value", "children"),
    Output("ov-map", "figure"),
    Output("ov-restaurants", "figure"),
    Output("ov-areas", "figure"),
    Output("ov-food", "figure"),
    Input("ov-city", "value"),
)
def update_overview(chosen_cities):
    data = df[df["City"].isin(chosen_cities)] if chosen_cities else df
    return (
        data["City"].nunique(),             # Power BI showed Min(City); a count fits the title
        f"{len(data):,}",
        short(data["Swiggy Revenue"].sum()),
        short(data["Order_Value"].sum()),
        city_map(data), top_restaurants(data), ratings_by_area(data), food_pie(data),
    )


@app.callback(
    Output("kpi-gross", "children"),
    Output("op-cost", "figure"),
    Output("op-delivery-time", "figure"),
    Output("op-profit", "figure"),
    Output("op-fees", "figure"),
    Input("op-value", "value"),
    Input("op-delivery", "value"),
    Input("op-city", "value"),
    Input("op-month", "value"),
    Input("op-payment", "value"),
)
def update_operational(value_range, delivery, chosen_cities, chosen_months, payment):
    data = df[df["Order_Value"].between(*value_range)]
    if delivery:
        data = data[data["Delivery Mode"].isin(delivery)]
    if chosen_cities:
        data = data[data["City"].isin(chosen_cities)]
    if chosen_months:
        data = data[data["Month"].isin(pd.to_datetime(chosen_months))]
    if payment:
        data = data[data["Payment Mode"].isin(payment)]
    return (short(data["Gross Profit"].sum()),
            cost_vs_revenue(data), delivery_time(data),
            profit_loss(data), platform_fees(data))


if __name__ == "__main__":
    app.run(debug=True, port=8051)
