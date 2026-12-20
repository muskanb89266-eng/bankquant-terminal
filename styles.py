import streamlit as st

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;600;700&family=JetBrains+Mono:wght@500;700&display=swap');

/* ---------- Theme variables (force dark on every PC) ---------- */
:root, .stApp {
    --text-color: #E6EDF7 !important;
    --background-color: #0B1220 !important;
    --secondary-background-color: #111A2E !important;
    --primary-color: #2563EB !important;
    color-scheme: dark !important;
}

html, body, [class*="css"] { font-family: 'Inter', sans-serif; }

/* ---------- Page + text colors ---------- */
.stApp, [data-testid="stAppViewContainer"], [data-testid="stMain"],
[data-testid="stHeader"], [data-testid="stBottom"] > div {
    background-color: #0B1220 !important;
    color: #E6EDF7 !important;
}
.stApp h1, .stApp h2, .stApp h3, .stApp h4, .stApp p, .stApp label,
.stApp span, .stApp li, [data-testid="stMarkdownContainer"],
[data-testid="stWidgetLabel"] p {
    color: #E6EDF7 !important;
}
.block-container { padding-top: 2rem; max-width: 1400px; }

/* ---------- Sidebar ---------- */
section[data-testid="stSidebar"], section[data-testid="stSidebar"] > div {
    background-color: #0E1628 !important;
    border-right: 1px solid #1F2A44;
}
[data-testid="stSidebarNav"] a, [data-testid="stSidebarNav"] span,
[data-testid="stSidebarNavLink"], [data-testid="stSidebarNavLink"] span,
[data-testid="stSidebar"] p, [data-testid="stSidebar"] label,
[data-testid="stSidebar"] span {
    color: #E6EDF7 !important;
}

/* ---------- Metric cards ---------- */
[data-testid="stMetric"] {
    background: #111A2E;
    border: 1px solid #1F2A44;
    border-radius: 12px;
    padding: 16px 18px;
}
[data-testid="stMetricLabel"], [data-testid="stMetricLabel"] * {
    color: #8FA3BF !important;
    text-transform: uppercase;
    letter-spacing: 0.06em;
    font-size: 0.75rem;
}
[data-testid="stMetricValue"], [data-testid="stMetricValue"] * {
    color: #E6EDF7 !important;
}
[data-testid="stMetricValue"] {
    font-family: 'JetBrains Mono', monospace;
    font-size: 1.25rem !important;
}
[data-testid="stMetricValue"] > div {
    overflow: visible !important;
    text-overflow: clip !important;
    white-space: nowrap;
}
[data-testid="stMetric"] *, [data-testid="stMetricDelta"] * { opacity: 1 !important; }
[data-testid="stMetricDelta"], [data-testid="stMetricDelta"] div {
    background: transparent !important;
}

/* ---------- Bordered containers / cards ---------- */
[data-testid="stVerticalBlockBorderWrapper"] {
    background: #111A2E;
    border-color: #1F2A44 !important;
    border-radius: 12px;
}

/* ---------- Inputs, dropdowns, number boxes ---------- */
.stTextInput input, .stNumberInput input, textarea,
div[data-baseweb="select"], div[data-baseweb="select"] > div,
div[data-baseweb="select"] div,
div[data-baseweb="input"], div[data-baseweb="base-input"] {
    background-color: #0B1220 !important;
    color: #E6EDF7 !important;
    border-color: #1F2A44 !important;
    border-radius: 8px;
}
div[data-baseweb="select"] svg { fill: #E6EDF7 !important; }
div[data-baseweb="popover"] *, ul[role="listbox"] {
    background-color: #111A2E !important;
    color: #E6EDF7 !important;
}
.stNumberInput button {
    background-color: #111A2E !important;
    color: #E6EDF7 !important;
}

/* ---------- Buttons ---------- */
.stButton > button, .stDownloadButton > button {
    background-color: #111A2E !important;
    color: #E6EDF7 !important;
    border: 1px solid #1F2A44 !important;
    border-radius: 8px;
}
.stButton > button:hover { border-color: #3B82F6 !important; color: #3B82F6 !important; }
.stButton > button[kind="primary"] {
    background-color: #2563EB !important;
    color: #FFFFFF !important;
    border: none !important;
}

/* ---------- Pills and segmented buttons ---------- */
[data-testid^="stBaseButton-pills"], [data-testid^="stBaseButton-segmented_control"] {
    background-color: #111A2E !important;
    color: #E6EDF7 !important;
    border: 1px solid #1F2A44 !important;
}
[data-testid="stBaseButton-pillsActive"], [data-testid="stBaseButton-segmented_controlActive"] {
    background-color: #2563EB !important;
    color: #FFFFFF !important;
}
[data-testid^="stBaseButton-pills"] *, [data-testid^="stBaseButton-segmented_control"] * {
    color: inherit !important;
}

/* ---------- Alert boxes ---------- */
[data-testid="stAlert"], [data-testid="stAlertContainer"] {
    background-color: #1F2A44 !important;
    border: 1px solid #FFB020 !important;
    border-radius: 10px;
}
[data-testid="stAlert"] *, [data-testid="stAlertContainer"] * {
    color: #FFD580 !important;
}

/* ---------- Tabs, expanders, tables ---------- */
button[data-baseweb="tab"] { color: #8FA3BF !important; }
button[data-baseweb="tab"][aria-selected="true"] { color: #E6EDF7 !important; }
[data-testid="stExpander"] {
    background: #111A2E;
    border: 1px solid #1F2A44;
    border-radius: 10px;
}
[data-testid="stDataFrame"] {
    background: #111A2E;
    border: 1px solid #1F2A44;
    border-radius: 10px;
}

/* ---------- Header icons, chart toolbar, help icons ---------- */
[data-testid="stHeader"] *, [data-testid="stToolbar"] * {
    color: #E6EDF7 !important;
    fill: #E6EDF7 !important;
}
[data-testid="stElementToolbar"] {
    background-color: #111A2E !important;
    border: 1px solid #1F2A44;
}
[data-testid="stElementToolbar"] * {
    color: #E6EDF7 !important;
    fill: #E6EDF7 !important;
}
[data-testid="stTooltipIcon"] svg { fill: #8FA3BF !important; }

/* ---------- Pills / segmented controls (robust selectors) ---------- */
[data-testid="stButtonGroup"] button,
[data-testid="stPills"] button,
button[kind="pills"], button[kind="segmented_control"] {
    background-color: #111A2E !important;
    color: #E6EDF7 !important;
    border: 1px solid #1F2A44 !important;
}
[data-testid="stButtonGroup"] button *, [data-testid="stPills"] button *,
button[kind="pills"] *, button[kind="segmented_control"] * {
    color: #E6EDF7 !important;
}
[data-testid="stButtonGroup"] button:hover, [data-testid="stPills"] button:hover {
    border-color: #3B82F6 !important;
}
[data-testid="stButtonGroup"] button[kind$="Active"],
[data-testid="stButtonGroup"] button[aria-checked="true"],
[data-testid="stButtonGroup"] button[aria-pressed="true"],
button[kind="pillsActive"], button[kind="segmented_controlActive"] {
    background-color: #2563EB !important;
    border-color: #3B82F6 !important;
}
[data-testid="stButtonGroup"] button[kind$="Active"] *,
[data-testid="stButtonGroup"] button[aria-checked="true"] *,
button[kind="pillsActive"] *, button[kind="segmented_controlActive"] * {
    color: #FFFFFF !important;
}

/* ---------- Tooltips (hover help, page-name hints) ---------- */
[data-testid="stTooltipContent"], div[data-baseweb="tooltip"], div[role="tooltip"],
[data-testid="stTooltipContent"] *, div[data-baseweb="tooltip"] *, div[role="tooltip"] * {
    background-color: #111A2E !important;
    color: #E6EDF7 !important;
    border-color: #1F2A44 !important;
}
[data-testid="stTooltipContent"], div[data-baseweb="tooltip"] > div {
    border: 1px solid #1F2A44 !important;
    border-radius: 8px !important;
}

/* ---------- Hide default Streamlit chrome ---------- */
#MainMenu, footer { visibility: hidden; }
</style>
"""

def apply_theme():
    st.markdown(CSS, unsafe_allow_html=True)
