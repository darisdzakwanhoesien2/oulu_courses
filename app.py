"""Unified University of Oulu Coursework Hub & Interactive Lab."""

from collections import Counter
from pathlib import Path
import sys

import cv2
import numpy as np
from PIL import Image
import streamlit as st

ROOT = Path(__file__).resolve().parent
if str(ROOT / "streamlit_app") not in sys.path:
    sys.path.insert(0, str(ROOT / "streamlit_app"))

from core.color import white_balance
from core.geometry import detect_circles
from core.imaging import apply_bokeh, apply_vignette
from core.segmentation import otsu_segment
from core.texture import lbp_texture
from loaders import load_registry
from renderers import render_entry

REGISTRY_PATH = ROOT / "registry.json"

st.set_page_config(
    page_title="Oulu Courses Hub",
    page_icon="🎓",
    layout="wide",
)


@st.cache_data
def get_projects() -> list[dict]:
    return load_registry(REGISTRY_PATH)


def page_overview() -> None:
    st.title("🎓 University of Oulu — Coursework Hub")
    st.caption("Unified portfolio of notebooks, code, datasets, visual outputs, and interactive labs.")

    projects = get_projects()
    courses = sorted({p["course"] for p in projects})
    type_counts = Counter(p.get("type", "other") for p in projects)

    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Courses", len(courses))
    c2.metric("Total Artifacts", len(projects))
    c3.metric("Notebooks", type_counts.get("notebook", 0))
    c4.metric("Code & Docs", type_counts.get("code", 0) + type_counts.get("markdown", 0))
    c5.metric("Visuals & Data", type_counts.get("image", 0) + type_counts.get("dataset", 0))

    st.divider()
    st.subheader("Courses")

    cols = st.columns(3)
    for idx, course_name in enumerate(courses):
        items = [p for p in projects if p["course"] == course_name]
        counts = Counter(p.get("type", "other") for p in items)
        summary = ", ".join(f"{v} {k}" for k, v in sorted(counts.items()))

        with cols[idx % 3]:
            with st.container(border=True):
                st.markdown(f"### {course_name}")
                st.caption(f"{len(items)} items — {summary}")
                if st.button("Explore", key=f"overview_go_{course_name}"):
                    st.session_state["explorer_course"] = course_name
                    st.switch_page(EXPLORER_PAGE)


def page_explorer() -> None:
    st.title("📚 Course Explorer")
    projects = get_projects()

    courses = ["All"] + sorted({p["course"] for p in projects})
    default_course = st.session_state.pop("explorer_course", "All")
    course_idx = courses.index(default_course) if default_course in courses else 0

    selected_course = st.sidebar.selectbox("Course", courses, index=course_idx)

    types = ["All"] + sorted({p.get("type", "other") for p in projects})
    selected_type = st.sidebar.selectbox("Type", types)

    query = st.sidebar.text_input("Search", placeholder="Filter by title or tag...").strip().lower()

    filtered = [
        p
        for p in projects
        if (selected_course == "All" or p["course"] == selected_course)
        and (selected_type == "All" or p.get("type") == selected_type)
        and (
            not query
            or query in p.get("title", "").lower()
            or query in p.get("description", "").lower()
            or any(query in t.lower() for t in p.get("tags", []))
        )
    ]

    if not filtered:
        st.info("No matching items found. Try adjusting the sidebar filters.")
        return

    st.sidebar.caption(f"Showing {len(filtered)} item(s)")

    if "selected_override" in st.session_state:
        selected = st.session_state.pop("selected_override")
    else:
        selected = st.sidebar.selectbox(
            "Select Item",
            filtered,
            format_func=lambda x: f"[{x.get('type', '?')}] {x['title']}",
        )

    render_entry(ROOT, selected, projects)


def page_mv_lab() -> None:
    st.title("🧠 Machine Vision Interactive Lab")
    st.caption("Test image-processing modules from `core/` on uploaded or sample course images.")

    sample_candidates = [
        ("Coins (Hough Circles)", "machine_vision/Programming Assignment/A7-Hough/coins.jpg"),
        ("Incorrect White Balance", "machine_vision/Programming Assignment/A2-Color_Daris_2406778/incorrect_wb.jpg"),
        ("Puzzle (Segmentation)", "machine_vision/Programming Assignment/A3-Segmentation_Daris_2406778/puzzle.jpg"),
        ("Stereo Left", "machine_vision/Programming Assignment/A8-Triangulation/left.jpg"),
    ]
    available_samples = [(label, ROOT / rel) for label, rel in sample_candidates if (ROOT / rel).exists()]

    source_mode = st.sidebar.radio("Image Source", ["Sample Image", "Upload Image"])
    image: Image.Image | None = None

    if source_mode == "Upload Image":
        uploaded = st.file_uploader("Upload an image", type=["jpg", "png", "jpeg"])
        if uploaded:
            image = Image.open(uploaded).convert("RGB")
    elif available_samples:
        choice = st.sidebar.selectbox(
            "Choose Sample",
            available_samples,
            format_func=lambda x: x[0],
        )
        image = Image.open(choice[1]).convert("RGB")

    module = st.sidebar.selectbox(
        "Select Module",
        ["Original", "Bokeh", "Vignette", "White Balance", "Segmentation", "Texture (LBP)", "Hough Circles"],
    )

    if image is None:
        st.info("Upload an image or select a sample to start.")
        return

    img = np.array(image)
    result = img.copy()

    if module == "Bokeh":
        k = st.sidebar.slider("Blur Kernel", 5, 51, 15, step=2)
        result = apply_bokeh(img, k)
    elif module == "Vignette":
        s = st.sidebar.slider("Strength", 0.0001, 0.01, 0.002, format="%.4f")
        result = apply_vignette(img, s)
    elif module == "White Balance":
        result = white_balance(img)
    elif module == "Segmentation":
        mask = otsu_segment(img)
        result = cv2.cvtColor(mask, cv2.COLOR_GRAY2RGB)
    elif module == "Texture (LBP)":
        gray = cv2.cvtColor(img, cv2.COLOR_RGB2GRAY)
        lbp = lbp_texture(gray)
        result = cv2.applyColorMap((lbp * 32).astype(np.uint8), cv2.COLORMAP_JET)
    elif module == "Hough Circles":
        result = detect_circles(img)

    col1, col2 = st.columns(2)
    col1.image(img, caption="Original", use_container_width=True)
    col2.image(result, caption=module, use_container_width=True)


def page_gallery() -> None:
    st.title("🖼️ Course Visual Gallery")
    st.caption("Browse plots, figures, and visual outputs across all courses.")

    projects = get_projects()
    images = [p for p in projects if p.get("type") == "image" and (ROOT / p["path"]).exists()]

    courses = ["All"] + sorted({p["course"] for p in images})
    selected_course = st.sidebar.selectbox("Filter by Course", courses, key="gallery_course")

    filtered = [p for p in images if selected_course == "All" or p["course"] == selected_course]
    st.caption(f"Showing {len(filtered)} image(s)")

    cols = st.columns(3)
    for idx, item in enumerate(filtered[:60]):
        with cols[idx % 3]:
            with st.container(border=True):
                st.image(str(ROOT / item["path"]), use_container_width=True)
                st.caption(f"**{item['title']}** ({item['course']})")


OVERVIEW_PAGE = st.Page(page_overview, title="Overview", icon="🏠", default=True)
EXPLORER_PAGE = st.Page(page_explorer, title="Course Explorer", icon="📚")
MV_LAB_PAGE = st.Page(page_mv_lab, title="Machine Vision Lab", icon="🧠")
GALLERY_PAGE = st.Page(page_gallery, title="Visual Gallery", icon="🖼️")

nav = st.navigation([OVERVIEW_PAGE, EXPLORER_PAGE, MV_LAB_PAGE, GALLERY_PAGE])
nav.run()
