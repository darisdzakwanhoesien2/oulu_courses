"""Standalone Course Documentation Hub entry point."""

from pathlib import Path
import streamlit as st

from loaders import load_registry
from renderers import render_entry

ROOT = Path(__file__).parents[1]
REGISTRY_PATH = ROOT / "registry.json"

st.set_page_config(
    page_title="📚 Course Documentation Hub",
    layout="wide",
)

st.title("📘 University Coursework Documentation")
st.caption("Indexed notebooks, code, datasets, and visuals")

projects = load_registry(REGISTRY_PATH)

courses = ["All"] + sorted({p["course"] for p in projects})
selected_course = st.sidebar.selectbox("Course", courses)

types = ["All"] + sorted({p.get("type", "other") for p in projects})
selected_type = st.sidebar.selectbox("Type", types)

filtered = [
    p
    for p in projects
    if (selected_course == "All" or p["course"] == selected_course)
    and (selected_type == "All" or p.get("type") == selected_type)
]

if not filtered:
    st.info("No matching items found.")
else:
    if "selected_override" in st.session_state:
        selected = st.session_state.pop("selected_override")
    else:
        selected = st.sidebar.selectbox(
            "Select Document",
            filtered,
            format_func=lambda x: f"[{x.get('type', '?')}] {x['title']}",
        )
    render_entry(ROOT, selected, projects)
