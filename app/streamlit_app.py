"""Where the Cart Leaks: product analytics workspace. Run: streamlit run app/streamlit_app.py"""
import streamlit as st

from ui import data, theme

st.set_page_config(page_title="Where the Cart Leaks", page_icon=":material/shopping_cart:", layout="wide", initial_sidebar_state="collapsed")
theme.current()
for name in list(st.session_state):  # keep choices when the visitor changes page
    if name.startswith("pick_") or name == "theme":
        st.session_state[name] = st.session_state[name]
theme.apply()
data.ready()

pages = [
    st.Page("views/overview.py", title="Overview", default=True),
    st.Page("views/funnel.py", title="Funnel"),
    st.Page("views/customers.py", title="Customers"),
    st.Page("views/cart_abandonment.py", title="Cart abandonment"),
    st.Page("views/product_and_price.py", title="Product and price"),
    st.Page("views/experiment_lab.py", title="Experiment lab"),
    st.Page("views/sql_and_method.py", title="SQL and method"),
]
here = st.navigation(pages, position="hidden")
with st.container(key="topbar", horizontal=True, vertical_alignment="center"):
    st.html('<div class="mark">Where the Cart Leaks</div>', width="content")
    with st.container(key="tabs", horizontal=True):
        for i, page in enumerate(pages):
            with st.container(key="tab_here" if page.title == here.title else f"tab_{i}", width="content"):
                st.page_link(page)
    st.radio("Theme", ["Light", "Dark"], key="theme", horizontal=True, label_visibility="collapsed", width="content")
here.run()
st.html('<div class="foot">Khushi Jain · Portfolio case study · REES46 multi-category store, October and November 2019 · '
        '<a href="https://github.com/jnkhushi/where-the-cart-leaks" target="_blank" rel="noopener">Code and SQL</a></div>')
