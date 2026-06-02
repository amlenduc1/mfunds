"""
Shared UI utilities — CSS loader and sidebar navigation for all pages.
"""
from pathlib import Path
import streamlit as st


def load_css():
    css_file = Path(__file__).parent.parent / "style.css"
    if css_file.exists():
        with open(css_file) as f:
            st.markdown(f'<style>{f.read()}</style>', unsafe_allow_html=True)


def render_sidebar_nav():
    """Render a Home button at the top of the sidebar for all subpages."""
    with st.sidebar:
        if st.button("← Home", key="_nav_home", use_container_width=True):
            st.switch_page("app.py")
        st.divider()
