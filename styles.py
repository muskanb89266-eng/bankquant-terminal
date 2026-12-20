import streamlit as st

CSS = """
/* Force page + text colors regardless of system theme */
.stApp, [data-testid="stAppViewContainer"], [data-testid="stMain"],
[data-testid="stHeader"], [data-testid="stBottom"] > div {
    background-color: #0B1220 !important;
    color: #E6EDF7 !important;
}
.stApp h1, .stApp h2, .stApp h3, .stApp h4, .stApp p, .stApp label,
.stApp span, .stApp li, [data-testid="stMarkdownContainer"],
[data-testid="stWidgetLabel"] p, section[data-testid="stSidebar"] * {
    color: #E6EDF7 !important;
}
[data-testid="stMetricValue"], [data-testid="stMetricValue"] * { color: #E6EDF7 !important; }
[data-testid="stMetricLabel"], [data-testid="stMetricLabel"] * { color: #8FA3BF !important; }

/* Inputs, dropdowns, number boxes */
.stTextInput input, .stNumberInput input, textarea,
div[data-baseweb="select"] > div, div[data-baseweb="input"],
div[data-baseweb="base-input"] {
    background-color: #0B1220 !important;
    color: #E6EDF7 !important;
    border-color: #1F2A44 !important;
}
div[data-baseweb="popover"] *, ul[role="listbox"] {
    background-color: #111A2E !important;
    color: #E6EDF7 !important;
}
.stNumberInput button { background-color: #111A2E !important; color: #E6EDF7 !important; }

/* Buttons */
.stButton > button, .stDownloadButton > button {
    background-color: #111A2E !important;
    color: #E6EDF7 !important;
    border: 1px solid #1F2A44 !important;
}
.stButton > button[kind="primary"] { background-color: #2563EB !important; border: none !important; }

/* Alert boxes (the yellow note) */
[data-testid="stAlert"] {
    background-color: #1F2A44 !important;
    border: 1px solid #FFB020 !important;
    border-radius: 10px;
}
[data-testid="stAlert"] * { color: #FFD580 !important; }

/* Tabs, expanders, tables */
button[data-baseweb="tab"] { color: #8FA3BF !important; }
button[data-baseweb="tab"][aria-selected="true"] { color: #E6EDF7 !important; }
[data-testid="stExpander"] { background: #111A2E; border: 1px solid #1F2A44; border-radius: 10px; }
[data-testid="stDataFrame"] { background: #111A2E; }
}
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;600;700&family=JetBrains+Mono:wght@500;700&display=swap');

html, body, [class*="css"] { font-family: 'Inter', sans-serif; }

/* Sidebar */
section[data-testid="stSidebar"] {
    background-color: #0E1628;
    border-right: 1px solid #1F2A44;
}

/* Metric cards */
[data-testid="stMetric"] {
    background: #111A2E;
    border: 1px solid #1F2A44;
    border-radius: 12px;
    padding: 16px 18px;
}
[data-testid="stMetricLabel"] {
    color: #8FA3BF;
    text-transform: uppercase;
    letter-spacing: 0.06em;
    font-size: 0.75rem;
}
[data-testid="stMetricValue"] {
    font-family: 'JetBrains Mono', monospace;
    font-size: 1.6rem;          /* smaller so values stop showing "..." */
    overflow: visible;
    text-overflow: clip;
}
[data-testid="stMetricValue"] > div { overflow: visible; text-overflow: clip; }

/* Bordered containers / cards */
[data-testid="stVerticalBlockBorderWrapper"] {
    background: #111A2E;
    border-color: #1F2A44 !important;
    border-radius: 12px;
}

/* Buttons */
.stButton > button {
    background: #111A2E;
    color: #E6EDF7;
    border: 1px solid #1F2A44;
    border-radius: 8px;
}
.stButton > button:hover { border-color: #3B82F6; color: #3B82F6; }
.stButton > button[kind="primary"] { background: #3B82F6; color: white; border: none; }

/* Inputs */
.stTextInput input, .stSelectbox div[data-baseweb="select"] > div {
    background-color: #0B1220;
    border: 1px solid #1F2A44;
    border-radius: 8px;
}

/* Tables */
[data-testid="stDataFrame"] { border: 1px solid #1F2A44; border-radius: 10px; }

/* Hide default Streamlit chrome */
#MainMenu, footer { visibility: hidden; }
header[data-testid="stHeader"] { background: transparent; }
.block-container { padding-top: 2rem; max-width: 1400px; }
</style>
"""

def apply_theme():
    st.markdown(CSS, unsafe_allow_html=True)
