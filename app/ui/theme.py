"""Colour tokens for the two themes. Green always means 'carried on', amber always means 'left behind'."""
from pathlib import Path

import streamlit as st

TOKENS = {
    "Dark": dict(bg="#0c161c", panel="#122028", raise_="#1a2c36", line="#21343f", line2="#38525f", ink="#e9f1f3", ink2="#a6b9c1",
                 ink3="#7c939d", kept="#2aa893", lost="#cf7c2a", ctx="#466371", grid="#1c2e38", on="#08131a", onctx="#ffffff"),
    "Light": dict(bg="#f2f6f7", panel="#ffffff", raise_="#e5edf0", line="#d6e0e4", line2="#aebfc6", ink="#0f222b", ink2="#46606b",
                  ink3="#64808c", kept="#00806b", lost="#b75b0a", ctx="#a9bcc4", grid="#dfe8eb", on="#ffffff", onctx="#0f222b"),
}
_CSS = Path(__file__).with_name("style.css")


def current():
    if "theme" not in st.session_state:
        st.session_state["theme"] = "Light" if st.query_params.get("theme", "").lower() == "light" else "Dark"
    return st.session_state["theme"]


def token(name):
    return TOKENS[current()][name]


def apply():
    names = "".join(f"--{k.rstrip('_')}:{v};" for k, v in TOKENS[current()].items())
    st.html(f"<style>:root{{{names}color-scheme:{current().lower()}}}{_CSS.read_text(encoding='utf-8')}</style>")
