"""Pick and draw the right chart for each kind of answer.

Rules (from the data-viz method used for this project):
- the job of the data picks the form: change over time -> line, ranking -> horizontal bar,
  a single number -> no chart (the answer text already holds it);
- one series -> one color (blue), no legend; polarity (up/down) -> blue vs red;
- thin marks, recessive grid, hover tooltips on every mark, one y-axis only.
"""
import pandas as pd
import plotly.graph_objects as go

BLUE = "#257de0"
BLUE_BAND = "rgba(37, 125, 224, 0.15)"
RED = "#ec4647"
TEXT = "#666666"
GRID = "rgba(128, 128, 128, 0.18)"


def _layout(fig: go.Figure, title: str = "", height: int = 360) -> go.Figure:
    fig.update_layout(
        title={"text": title, "font": {"size": 15}, "x": 0, "xanchor": "left"},
        height=height,
        margin={"l": 10, "r": 10, "t": 48 if title else 16, "b": 10},
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font={"color": TEXT, "size": 12},
        showlegend=False,
        hoverlabel={"font_size": 12},
    )
    fig.update_xaxes(showgrid=False, linecolor=GRID, ticks="")
    fig.update_yaxes(gridcolor=GRID, zeroline=False, ticks="")
    return fig


def _pretty(column: str) -> str:
    return str(column).replace("_", " ").capitalize()


def _time_column(df: pd.DataFrame) -> str | None:
    for col in df.columns:
        if pd.api.types.is_datetime64_any_dtype(df[col]):
            return col
        if df[col].dtype == object and df[col].astype(str).str.match(r"^\d{4}-\d{2}").all():
            return col
    for col in df.columns:  # a year column (2016, 2017, 2018)
        if pd.api.types.is_integer_dtype(df[col]) and df[col].between(1990, 2100).all() and "year" in str(col).lower():
            return col
    return None


def _value_columns(df: pd.DataFrame, exclude: set) -> list[str]:
    return [
        c for c in df.columns
        if c not in exclude and pd.api.types.is_numeric_dtype(df[c]) and not pd.api.types.is_bool_dtype(df[c])
    ]


def monthly_chart(months: pd.DataFrame, value: str = "revenue", title: str = "") -> go.Figure:
    fig = go.Figure(go.Scatter(
        x=months["month"], y=months[value], mode="lines+markers",
        line={"color": BLUE, "width": 2}, marker={"size": 6, "color": BLUE},
        hovertemplate="%{x|%Y-%m}<br>%{y:,.0f}<extra></extra>",
    ))
    return _layout(fig, title)


def forecast_chart(history: pd.DataFrame, table: pd.DataFrame, metric: str, title: str = "") -> go.Figure:
    x_hist = history["month"]
    x_fc = pd.to_datetime(table["month"] + "-01")
    # connect the forecast to the last actual point so the line is continuous
    x_line = pd.concat([x_hist.tail(1), x_fc])
    y_line = pd.concat([history[metric].tail(1), table["forecast"]])
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=list(x_fc) + list(x_fc[::-1]),
        y=list(table["high_95"]) + list(table["low_95"][::-1]),
        fill="toself", fillcolor=BLUE_BAND, line={"width": 0}, mode="lines", hoverinfo="skip", name="95% range",
    ))
    fig.add_trace(go.Scatter(
        x=x_hist, y=history[metric], mode="lines+markers", name="actual",
        line={"color": BLUE, "width": 2}, marker={"size": 6, "color": BLUE},
        hovertemplate="%{x|%Y-%m}<br>actual %{y:,.0f}<extra></extra>",
    ))
    fig.add_trace(go.Scatter(
        x=x_line, y=y_line, mode="lines+markers", name="forecast",
        line={"color": BLUE, "width": 2, "dash": "dash"}, marker={"size": 8, "color": BLUE, "symbol": "circle-open"},
        hovertemplate="%{x|%Y-%m}<br>forecast %{y:,.0f}<extra></extra>",
    ))
    fig.add_annotation(x=x_fc.iloc[-1], y=table["forecast"].iloc[-1], text="forecast", showarrow=False,
                       yshift=14, font={"color": TEXT, "size": 11})
    return _layout(fig, title)


def root_cause_chart(table: pd.DataFrame, title: str = "") -> go.Figure:
    """One panel per dimension: each dimension on its own adds up to the whole change,
    so mixing them in one list would count the same money several times."""
    from plotly.subplots import make_subplots

    dims = list(dict.fromkeys(table["dimension"]))
    sizes = [len(table[table.dimension == d]) for d in dims]
    fig = make_subplots(rows=len(dims), cols=1, shared_xaxes=True, subplot_titles=[f"by {d}" for d in dims],
                        row_heights=sizes, vertical_spacing=0.08)
    for i, dim in enumerate(dims, start=1):
        df = table[table.dimension == dim].sort_values("change")
        fig.add_trace(go.Bar(
            x=df["change"], y=df["segment"].astype(str), orientation="h",
            marker={"color": [RED if v < 0 else BLUE for v in df["change"]], "cornerradius": 4},
            customdata=df["share_of_change_pct"],
            hovertemplate="%{y}<br>change %{x:,.0f}<br>%{customdata:.0f}% of total change<extra></extra>",
        ), row=i, col=1)
        fig.add_vline(x=0, line_color=TEXT, line_width=1, row=i, col=1)
    fig.update_annotations(font={"size": 12, "color": TEXT}, xanchor="left", x=0)
    return _layout(fig, title, height=max(320, 30 * sum(sizes) + 60 * len(dims)))


def answer_chart(state: dict) -> go.Figure | None:
    """The chart for one answer, or None when a chart would add nothing."""
    intent = state.get("intent")
    data = state.get("data")
    if intent == "forecast" and data is not None:
        from basira.insights.common import complete_months
        metric = "orders" if "orders" in state.get("method", "") else "revenue"
        return forecast_chart(complete_months(), data, metric)
    if intent == "why" and data is not None and len(data):
        return root_cause_chart(data)
    if data is None or data.empty or len(data) < 2:
        return None

    time_col = _time_column(data)
    values = _value_columns(data, {time_col} if time_col else set())
    if not values:
        return None
    value = values[0]
    if time_col:
        x = pd.to_datetime(data[time_col].astype(str).str[:7] + "-01", errors="coerce") \
            if "year" not in str(time_col).lower() else data[time_col]
        fig = go.Figure(go.Scatter(
            x=x, y=data[value], mode="lines+markers",
            line={"color": BLUE, "width": 2}, marker={"size": 6, "color": BLUE},
            hovertemplate="%{x}<br>%{y:,.2f}<extra></extra>",
        ))
        return _layout(fig, _pretty(value))

    labels = [c for c in data.columns if c not in values]
    if not labels or len(data) > 25:
        return None
    df = data.sort_values(value)
    fig = go.Figure(go.Bar(
        x=df[value], y=df[labels[0]].astype(str), orientation="h",
        marker={"color": BLUE, "cornerradius": 4},
        hovertemplate="%{y}<br>%{x:,.2f}<extra></extra>",
    ))
    return _layout(fig, _pretty(value), height=max(260, 28 * len(df) + 80))
