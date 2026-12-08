"""Sidebar controls shared by the Streamlit pages."""

import streamlit as st

PAGES = ["Search Papers", "Summarize", "Compare"]


def render_sidebar() -> str:
    st.sidebar.title("ARIA")
    st.sidebar.caption("AI-Powered Scientific Research Assistant")
    return st.sidebar.radio("Navigate", PAGES)
