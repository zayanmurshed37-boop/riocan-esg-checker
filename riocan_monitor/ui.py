"""Presentation helpers for the local research workspace."""
from html import escape

import streamlit as st


def apply_styles():
    st.markdown("""<style>
    :root { --rc-ink: #182d3d; --rc-muted: #627282; --rc-line: #e1e6eb; }
    .stApp { background: #f7f8fa; color: var(--rc-ink); }
    .block-container { max-width: 1440px; padding-top: 4.5rem; padding-bottom: 3rem; }
    h1, h2, h3 { color: var(--rc-ink); letter-spacing: -.025em; }
    h1 { font-size: 2.1rem !important; font-weight: 650 !important; }
    h2 { font-size: 1.4rem !important; }
    h3 { font-size: 1.12rem !important; }
    [data-testid="stSidebar"] { background: #eef1f4; border-right: 1px solid var(--rc-line); }
    [data-testid="stSidebar"] .stRadio label { border-radius: 7px; padding: .35rem .5rem; }
    [data-testid="stSidebar"] .stRadio label:has(input:checked) { background: #fff; box-shadow: 0 1px 3px #172d3d12; }
    [data-testid="stSidebar"] [data-testid="stRadioGroup"] > div { width: 100%; }
    [data-testid="stSidebar"] [data-testid="stRadioOption"] { width: 100%; border-left: 3px solid transparent; padding: .55rem .7rem; }
    [data-testid="stSidebar"] [data-testid="stRadioOption"][data-selected="true"] { border-left-color: #bd1935; }
    [data-testid="stSidebar"] [data-testid="stRadioOption"] > div > div:first-child { display: none; }
    [data-testid="stSidebar"] [data-testid="stRadioOption"]:hover { background: #fff; }
    [data-testid="stSidebar"] hr { margin: 1.2rem 0; }
    [data-testid="stCaptionContainer"] { color: var(--rc-muted); }
    [data-testid="stCaptionContainer"] p { color: var(--rc-muted); }
    [data-testid="stVerticalBlockBorderWrapper"] > div { border-color: var(--rc-line) !important; border-radius: 10px !important; }
    .st-key-rc_guidance, .st-key-rc_evidence, .st-key-rc_followup, .st-key-rc_review, .st-key-rc_empty { background: #fff; }
    [data-testid="stAppDeployButton"] { display: none; }
    [data-testid="stExpander"] { background: #fff; border-radius: 9px; border-color: var(--rc-line); }
    [data-testid="stExpander"] summary { padding-top: .85rem; padding-bottom: .85rem; }
    [data-testid="stForm"] { background: #fff; }
    [data-testid="stMetric"] { background: #fff; border: 1px solid var(--rc-line); border-radius: 9px; padding: 1rem 1.2rem; }
    [data-testid="stMetricLabel"] { color: var(--rc-muted); }
    [data-testid="stMetricValue"] { font-size: 1.9rem; font-weight: 650; color: var(--rc-ink); }
    .stButton > button, .stDownloadButton > button { border-radius: 7px; font-weight: 550; }
    .stTextInput input, .stTextArea textarea { background: #fff; }
    .rc-brand { color: #bd1935; font-size: 1.8rem; font-weight: 800; letter-spacing: -.07em; margin: 0; }
    .rc-brand-sub { color: #627282; font-size: .72rem; letter-spacing: .13em; text-transform: uppercase; margin: .1rem 0 1.5rem; }
    .rc-eyebrow { color: #627282; font-size: .72rem; font-weight: 650; letter-spacing: .13em; text-transform: uppercase; margin-bottom: .55rem; }
    .rc-context { display: flex; flex-wrap: wrap; align-items: center; gap: .65rem; font-size: .8rem; color: #627282; margin: 1rem 0 1.2rem; }
    .rc-header h1 { margin: .2rem 0 .5rem; padding: 0; }
    .rc-header p { margin: 0; }
    .rc-pill { display: inline-block; border: 1px solid #d9e1e8; background: #fff; border-radius: 5px; padding: .22rem .55rem; font-weight: 550; color: #42586a; }
    .rc-finding { background: #fff; border: 1px solid #e1e6eb; border-left: 4px solid #bd1935; border-radius: 8px; padding: 1rem 1.3rem; margin: .7rem 0 1.3rem; }
    .rc-finding strong { display: block; font-size: 1.3rem; margin-top: .25rem; }
    .rc-kicker { color: #627282; font-size: .72rem; font-weight: 650; text-transform: uppercase; letter-spacing: .1em; }
    @media(max-width: 760px) {
      .block-container { padding: 4rem 1rem 2rem; }
      h1 { font-size: 1.7rem !important; }
      [data-testid="stMetric"] { padding: .7rem; }
    }
    </style>""", unsafe_allow_html=True)


def page_header(title, description, offline, run):
    mode = "Sample mode · offline" if offline else "Live mode · public sources"
    when = "No source check recorded" if not run else f"Last source check: {run['time']} · {run['mode']}"
    st.markdown(f'<div class="rc-header"><div class="rc-eyebrow">Intelligence workspace / {escape(title)}</div>'
                f'<h1>{escape(title)}</h1><p>{escape(description)}</p>'
                f'<div class="rc-context"><span class="rc-pill">{escape(mode)}</span><span>{escape(when)}</span></div></div>', unsafe_allow_html=True)


def finding_banner(finding):
    st.markdown('<div class="rc-finding"><span class="rc-kicker">Screening suggestion</span><strong>'
                + escape(finding) + '</strong></div>', unsafe_allow_html=True)
