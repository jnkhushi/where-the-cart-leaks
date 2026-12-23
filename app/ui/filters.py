"""The filter line. Choices are shared by every page that shows the same filter."""
import streamlit as st

from . import data
from .format import BRANDS, PRICES, SPANS, USERS, label

ANY = {"span": "All 19 clean days", "main_category": "All categories", "price_band": "Any price", "brand_tier": "Any brand", "user_type": "All customers"}
NAMES = {"span": "Dates", "main_category": "Category", "price_band": "Price", "brand_tier": "Brand", "user_type": "Customer type"}


def values(dim):
    return {"span": SPANS, "price_band": PRICES, "brand_tier": BRANDS, "user_type": USERS}.get(dim) or data.categories()


def _clear(dims):
    for d in dims:
        st.session_state[f"pick_{d}"] = "All"


def bar(*dims):
    """Draw the filters and return the selection, with None for 'no filter'."""
    for d in dims:
        st.session_state.setdefault(f"pick_{d}", "All")
    with st.container(key="filters", horizontal=True, vertical_alignment="bottom", gap="small"):
        picked = {d: st.selectbox(NAMES[d], ["All", *values(d)], key=f"pick_{d}", width=196,
                                  format_func=lambda v, d=d: ANY[d] if v == "All" else label(v)) for d in dims}
        st.button("Clear filters", key="clear", on_click=_clear, args=(dims,), type="tertiary", disabled=set(picked.values()) == {"All"})
    return {d: None if v == "All" else v for d, v in picked.items()}


def switch(text, options, key, hidden=False):
    """A row of joined buttons."""
    return st.radio(text, list(options), key=key, horizontal=True, format_func=options.get if isinstance(options, dict) else str,
                    label_visibility="collapsed" if hidden else "visible", width="content")
