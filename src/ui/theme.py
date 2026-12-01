"""Page setup: puts style.css and the colours of the chosen theme on the page.

The CSS rules are in style.css. The colours are in tokens.py; they are written here as --nb-* variables,
which is what lets one stylesheet serve both themes.
"""

from pathlib import Path

import streamlit as st

from .tokens import THEMES, css_var

CSS_FILE = Path(__file__).with_name("style.css")

KEY_PANEL = "nbpanel_"  # st.container keys starting with this get the panel frame (see style.css)


def get_palette_css(theme: str) -> str:
    """The theme's colours as CSS variables: :root{--nb-bg:#E3F1E1;--nb-ink:#2B2B2B;...}"""
    colors = "".join(f"{css_var(name)}:{value};" for name, value in THEMES[theme].items())
    return ":root{" + colors + "}"


def setup_page(title: str, theme: str) -> None:
    """Call once, as the first Streamlit call of app.py."""
    st.set_page_config(page_title=title, layout="wide", initial_sidebar_state="collapsed")
    st.html(f"<style>{get_palette_css(theme)}{CSS_FILE.read_text()}</style>")
