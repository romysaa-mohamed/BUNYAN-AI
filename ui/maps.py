"""Interactive map of buildings and earthquake events."""
import plotly.graph_objects as go
import streamlit as st

import config
from ui import theme
from ui.components import style_chart


def draw_map(buildings, priorities=None, info=None, events=(), key="map", height=420):
    offline = st.checkbox("عرض مبسط بدون خلفية خرائط (لا يحتاج إنترنت)", key=f"{key}_offline")
    trace = go.Scatter if offline else go.Scattermap

    def points(rows, name, color, size, text):
        coords = ([r.longitude for r in rows], [r.latitude for r in rows])
        xy = dict(x=coords[0], y=coords[1]) if offline else dict(lon=coords[0], lat=coords[1])
        return trace(**xy, mode="markers", name=name, text=text, hoverinfo="text",
                     marker=dict(size=size, color=color, opacity=.9))

    fig = go.Figure()
    if priorities:
        for key_, label in config.PRIORITIES.items():
            rows = [b for b in buildings if priorities.get(b.id) == key_]
            fig.add_trace(points(rows, label, theme.PRIORITY_COLOR[key_], 17,
                                 [f"{b.name}<br>{(info or {}).get(b.id, '')}" for b in rows]))
    else:
        fig.add_trace(points(buildings, "المباني", theme.CYAN, 14, [b.name for b in buildings]))
    if events:
        fig.add_trace(points(events, "زلازل", "#A48BD0", [max(10, e.magnitude * 5) for e in events],
                             [f"M{e.magnitude} {e.place} ({e.source})" for e in events]))
    style_chart(fig, height=height, legend=True)
    if not offline:
        lats = [b.latitude for b in buildings] or [30.0]
        lons = [b.longitude for b in buildings] or [31.2]
        fig.update_layout(map=dict(style="carto-darkmatter", zoom=6,
                                   center=dict(lat=sum(lats) / len(lats), lon=sum(lons) / len(lons))))
    st.plotly_chart(fig, width="stretch", key=key)
