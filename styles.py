import streamlit as st

CSS = """
/* Main page background */
.stApp,
[data-testid="stAppViewContainer"],
[data-testid="stMain"],
[data-testid="stHeader"],
[data-testid="stBottom"] > div {
    background-color: #0B1220 !important;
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
