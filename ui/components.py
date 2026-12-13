"""Reusable UI pieces. All user text is escaped before going into HTML."""
from html import escape

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import config
from database.models import Building
from database.operations import fetch
from ui import theme


def html(markup):
    st.markdown(markup, unsafe_allow_html=True)


def title(text, sub=""):
    html(f'<div class="title"><h1>{escape(text)}</h1><p>{escape(sub)}</p></div>')


def tiles(items):
    """items: [(label, value, color)]"""
    html('<div class="tiles">' + "".join(
        f'<div class="tile" style="--c:{c}"><b>{escape(str(v))}</b><span>{escape(l)}</span></div>'
        for l, v, c in items) + "</div>")


def badge(text, color):
    return f'<span class="badge" style="--c:{color}">{escape(text)}</span>'


def priority_badge(priority):
    return badge(config.PRIORITIES[priority], theme.PRIORITY_COLOR[priority])


def card(heading, body="", color=None, extra=""):
    """heading/body are escaped; extra is trusted markup (badges)."""
    cls, style = ("card accent", f'style="--c:{color}"') if color else ("card", "")
    html(f'<div class="{cls}" {style}><b>{escape(str(heading))}</b> {extra}<br>'
         f'<small>{escape(str(body))}</small></div>')


def meter(percent, color=theme.CYAN):
    html(f'<div class="meter" style="--c:{color}"><div style="width:{int(percent)}%"></div></div>')


def simulated_banner():
    html('<div class="sim">SIMULATED DATA — بيانات محاكاة وليست قياسات حقيقية</div>')


def pick_building(label="المبنى", key="building"):
    """Building selector that remembers the choice across pages."""
    buildings = fetch(Building, order=Building.code)
    if not buildings:
        st.info("لا توجد مبانٍ بعد. أضف مبنى من صفحة إدارة المباني.")
        st.stop()
    by_id = {b.id: b for b in buildings}
    ids = list(by_id)
    saved = st.session_state.get("building_id")
    chosen = st.selectbox(label, ids, index=ids.index(saved) if saved in ids else 0,
                          format_func=lambda i: f"{by_id[i].code}  |  {by_id[i].name}", key=key)
    st.session_state["building_id"] = chosen
    return by_id[chosen]


def table(rows):
    if rows:
        st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True)
    else:
        st.info("لا توجد بيانات مسجلة بعد.")


def style_chart(fig, height=300, legend=False):
    fig.update_layout(
        height=height, margin=dict(l=10, r=10, t=10, b=10), showlegend=legend,
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Cairo, sans-serif", color=theme.MUTED),
        legend=dict(orientation="h", y=1.15),
        hoverlabel=dict(bgcolor=theme.PANEL, font_color=theme.TEXT))
    fig.update_xaxes(gridcolor="#2A3A4A", zeroline=False)
    fig.update_yaxes(gridcolor="#2A3A4A", zeroline=False)
    return fig


def chart(fig, **kw):
    st.plotly_chart(style_chart(fig, **kw), width="stretch", config={"displayModeBar": False})


def bar(labels, values, colors=theme.BLUE, height=280):
    chart(go.Figure(go.Bar(x=labels, y=values, marker_color=colors, text=values,
                           textposition="outside", cliponaxis=False,
                           marker_cornerradius=4)), height=height)


def tower_svg(floors, marks=None, scan=False, height=380):
    """Isometric building. marks: {floor_index: (color, count)} -> the digital twin."""
    marks = marks or {}
    floors = max(1, min(int(floors), 16))
    fh = min(30, 300 // floors)
    cx, base, w, d = 200, 350, 100, 52
    parts = [f'<svg viewBox="0 0 420 420" style="width:100%;max-height:{height}px;direction:ltr" '
             'role="img" aria-label="مجسم المبنى">']
    parts.append(f'<ellipse cx="{cx}" cy="{base + 22}" rx="170" ry="40" fill="#6BA6CC" opacity=".07"/>')
    for i in range(floors):
        y = base - i * fh
        color, number = marks.get(i, (None, 0))
        edge = color or "#4A6478"
        fill = color or "#22384A"
        opacity = ".42" if color else ".55"
        left = f"{cx - w},{y - d / 2} {cx},{y} {cx},{y - fh} {cx - w},{y - d / 2 - fh}"
        right = f"{cx},{y} {cx + w},{y - d / 2} {cx + w},{y - d / 2 - fh} {cx},{y - fh}"
        parts.append(f'<polygon points="{left}" fill="{fill}" fill-opacity="{opacity}" stroke="{edge}"/>')
        parts.append(f'<polygon points="{right}" fill="{fill}" fill-opacity=".22" stroke="{edge}"/>')
        for k in (0.2, 0.45, 0.7):  # windows
            x, wy = cx - w + k * w, y - d / 2 + k * d / 2
            parts.append(f'<path d="M{x} {wy - fh * .25}l12 6v{-fh * .45}l-12-6z" fill="#6BA6CC" opacity=".35"/>')
            parts.append(f'<path d="M{cx + k * w} {y - k * d / 2 - fh * .25}l12-6v{-fh * .45}l-12 6z" fill="#6BA6CC" opacity=".18"/>')
        if color:
            py = y - d / 2 - fh / 2
            parts.append(
                f'<line x1="{cx + w}" y1="{py}" x2="{cx + w + 34}" y2="{py}" stroke="{color}"/>'
                f'<circle class="pulse" cx="{cx + w + 46}" cy="{py}" r="12" fill="{color}"/>'
                f'<text x="{cx + w + 46}" y="{py + 4}" font-size="12" font-weight="700" '
                f'text-anchor="middle" fill="#0F1720">{number}</text>')
        parts.append(f'<text x="{cx - w - 12}" y="{y - d / 2 - fh / 2 + 4}" font-size="10" '
                     f'text-anchor="end" fill="#93A3B3">F{i}</text>')
    top = base - floors * fh
    parts.append(f'<polygon points="{cx - w},{top - d / 2} {cx},{top} {cx + w},{top - d / 2} '
                 f'{cx},{top - d}" fill="#2C475C" stroke="#6BA6CC"/>')
    if scan:
        y0 = top - 20
        parts.append(f'<g class="scan"><path d="M{cx - w - 14} {y0 - d / 2 + 14}L{cx} {y0 + 14}'
                     f'L{cx + w + 14} {y0 - d / 2 + 14}" fill="none" stroke="#6BA6CC" '
                     'stroke-width="2.5" /></g>')
    return "".join(parts) + "</svg>"
