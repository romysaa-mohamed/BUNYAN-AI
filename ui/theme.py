"""Design system: navy and steel blue for structure; red, amber and green only for priority."""
import streamlit as st

INK, PANEL, LINE = "#0F1720", "#17222E", "#2A3A4A"
TEXT, MUTED = "#E6EBF0", "#93A3B3"
CYAN, AMBER, RED, GREEN, BLUE = "#6BA6CC", "#D99A3D", "#D9605A", "#4FA57F", "#3D7EAA"
PRIORITY_COLOR = {"high": RED, "medium": AMBER, "routine": GREEN}

CSS = f"""
<style>
.stApp {{ direction: rtl; background:{INK}; }}
[data-testid="stMarkdownContainer"], [data-testid="stHeading"], [data-testid="stCaptionContainer"],
.stApp h1, .stApp h2, .stApp h3 {{ text-align:right; }}
.stApp button [data-testid="stMarkdownContainer"] {{ text-align:center; }}
.stApp input, .stApp textarea {{ text-align:right; }}
.stPlotlyChart, [data-testid="stSlider"], .ltr, code {{ direction:ltr; }}
[data-testid="stHeader"] {{ background:transparent; }}
[data-testid="stSidebar"] {{ background:{PANEL}; border-left:1px solid {LINE}; }}
[data-testid="stSidebar"][data-collapsed="true"] {{ visibility:hidden; width:0 !important; min-width:0 !important;
  max-width:0 !important; overflow:hidden; border:0; }}
.block-container {{ padding-top:2.4rem; max-width:1250px; }}
h1,h2,h3 {{ letter-spacing:0 !important; }}

.title {{ margin:0 0 1.3rem; padding-right:16px; border-right:5px solid {CYAN}; }}
.title h1 {{ font-size:2rem; font-weight:900; margin:0; padding:0 !important; line-height:1.5; }}
.title p {{ color:{MUTED}; margin:0; }}

.tiles {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(145px,1fr)); gap:12px; margin-bottom:1.2rem; }}
.tile {{ background:{PANEL}; border:1px solid {LINE};
  border-radius:8px; padding:14px 18px; border-top:3px solid var(--c); }}
.tile b {{ display:block; font-size:2.1rem; font-weight:900; line-height:1.35; }}
.tile span {{ color:{MUTED}; font-size:.9rem; }}

.card {{ background:{PANEL}; border:1px solid {LINE}; border-radius:12px; padding:14px 18px; margin-bottom:10px; }}
.card.accent {{ border-right:4px solid var(--c); }}
.card small {{ color:{MUTED}; }}
.badge {{ display:inline-block; padding:1px 12px; border-radius:999px; font-size:.8rem; font-weight:700;
  color:var(--c); border:1px solid var(--c); background:color-mix(in srgb, var(--c) 14%, transparent); }}
.sim {{ border:2px dashed {AMBER}; color:{AMBER}; padding:6px 14px; border-radius:8px; font-weight:700; text-align:center; margin:8px 0; }}
.reason {{ display:flex; gap:12px; align-items:center; padding:9px 0; border-bottom:1px solid {LINE}; }}
.reason i {{ font-style:normal; font-weight:900; color:{CYAN}; min-width:44px; direction:ltr; text-align:center; }}
.meter {{ height:9px; background:#243241; border-radius:9px; overflow:hidden; }}
.meter div {{ height:100%; background:var(--c); border-radius:9px; }}

.hero h1 {{ font-size:clamp(2.8rem,6vw,5rem); font-weight:900; margin:0; padding:0 !important; line-height:1.2; direction:ltr; text-align:right; }}
.hero h2 {{ font-size:1.5rem; font-weight:700; color:{CYAN}; margin:.2rem 0 1rem; padding:0 !important; }}
.hero p {{ color:{MUTED}; font-size:1.05rem; line-height:2; max-width:34rem; }}
.scan {{ animation:scan 5s ease-in-out infinite alternate; }}
@keyframes scan {{ from {{ transform:translateY(0); }} to {{ transform:translateY(250px); }} }}
.pulse {{ animation:pulse 1.8s ease-in-out infinite; }}
@keyframes pulse {{ 50% {{ opacity:.25; }} }}
@media (prefers-reduced-motion:reduce) {{ .scan,.pulse {{ animation:none; }} }}

[data-testid="stForm"] {{ background:{PANEL}; border-radius:8px; }}
[data-testid="stImage"] img {{ border-radius:10px; border:1px solid {LINE}; }}
.stButton button, .stFormSubmitButton button, .stDownloadButton button {{ font-weight:700; }}
.panel {{ background:{PANEL}; border:1px solid {LINE}; border-radius:8px; padding:4px 18px; margin-bottom:1rem; }}
.row {{ display:flex; align-items:center; gap:14px; padding:12px 0; border-bottom:1px solid {LINE}; }}
.row:last-child {{ border-bottom:0; }}
.row .main {{ flex:1; min-width:0; }} .row small {{ display:block; color:{MUTED}; }}
.row .score {{ width:110px; }} .row .score b {{ display:block; direction:ltr; text-align:right; }}
.split {{ display:flex; gap:2px; height:12px; margin:14px 0 8px; }}
.legend {{ display:flex; justify-content:space-between; padding-bottom:10px; }}
.legend i {{ display:inline-block; width:9px; height:9px; border-radius:2px; margin-left:6px; }}
</style>
"""


def inject():
    st.markdown(CSS, unsafe_allow_html=True)
