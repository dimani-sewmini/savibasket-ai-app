from __future__ import annotations
# savibasket_app.py  --  SaviBasket AI | Main entry point
"""Main Streamlit entry point: page setup, CSS, sidebar navigation, routing."""

import streamlit as st

from ui_common import setup_page, inject_css, init_state, render_sidebar, header, disclaimer, go_to

# 1. Page configuration MUST be the first Streamlit command
setup_page()

# 2. Session state
init_state()

# 3. Sidebar + navigation
page = render_sidebar()

# 4. CSS injection (after sidebar so it applies everywhere)
inject_css(page)

# 5. Header
header()

# 6. Route to the selected page
if page == "dashboard":
    from pages_main import render_dashboard
    render_dashboard()
elif page == "pantry":
    from pages_main import render_pantry
    render_pantry()
elif page == "subs":
    from pages_main import render_subs
    render_subs()
elif page == "compare":
    from pages_main import render_compare
    render_compare()
elif page == "why":
    from pages_extra import render_why
    render_why()
elif page == "shock":
    from pages_extra import render_shock
    render_shock()
elif page == "resilience":
    from pages_extra import render_resilience
    render_resilience()
elif page == "trends":
    from pages_extra import render_trends
    render_trends()
elif page == "database":
    from pages_extra import render_database
    render_database()
elif page == "about":
    from pages_extra import render_about
    render_about()
else:
    st.error(f"Unknown page: {page}")

# 7. Footer disclaimer
disclaimer()
