"""Renderers for notebooks, code, markdown, datasets, images, and courses."""

import base64
import json
from pathlib import Path

import pandas as pd
import streamlit as st

LANG_BY_EXT = {
    ".py": "python",
    ".r": "r",
    ".kt": "kotlin",
    ".m": "matlab",
    ".glsl": "glsl",
    ".vert": "glsl",
    ".frag": "glsl",
}


def render_metadata(entry: dict) -> None:
    """Display title, course, tags, and learning objectives for an entry."""
    st.markdown(f"## {entry['title']}")
    if entry.get("description"):
        st.write(entry["description"])

    meta_parts = [f"**Course:** {entry['course']}", f"**Type:** `{entry.get('type', 'unknown')}`"]
    if entry.get("tags"):
        meta_parts.append("**Tags:** " + ", ".join(f"`{t}`" for t in entry["tags"]))
    st.markdown("  |  ".join(meta_parts))

    objectives = entry.get("learning_objectives")
    if objectives:
        with st.expander("Learning Objectives", expanded=False):
            for obj in objectives:
                st.markdown(f"- {obj}")

    st.divider()


def _render_notebook_outputs(outputs: list[dict]) -> None:
    """Render standard Jupyter cell outputs (text, images, HTML, errors)."""
    for out in outputs:
        out_type = out.get("output_type")
        if out_type == "stream":
            text = "".join(out.get("text", []))
            if text.strip():
                st.code(text, language="text")
        elif out_type in {"display_data", "execute_result"}:
            data = out.get("data", {})
            if "image/png" in data:
                raw = base64.b64decode("".join(data["image/png"]))
                st.image(raw)
            elif "image/jpeg" in data:
                raw = base64.b64decode("".join(data["image/jpeg"]))
                st.image(raw)
            elif "text/html" in data:
                html = "".join(data["text/html"])
                st.components.v1.html(html, height=300, scrolling=True)
            elif "text/plain" in data:
                text = "".join(data["text/plain"])
                if text.strip():
                    st.code(text, language="text")
        elif out_type == "error":
            ename = out.get("ename", "Error")
            evalue = out.get("evalue", "")
            st.error(f"{ename}: {evalue}")


LFS_PREFIX = "version https://git-lfs.github.com/spec/v1"


def _is_lfs_pointer(path: Path) -> bool:
    """Return True if the file is an un-fetched Git LFS pointer."""
    try:
        head = path.read_bytes()[:128].decode("utf-8", errors="ignore")
        return head.startswith(LFS_PREFIX)
    except OSError:
        return False


def render_notebook(path: Path) -> None:
    """Render a .ipynb notebook natively without nbformat/nbconvert."""
    if path.suffix.lower() != ".ipynb":
        render_code(path)
        return

    if _is_lfs_pointer(path):
        st.warning(
            f"`{path.name}` is stored in Git LFS and could not be loaded "
            "(the repository's GitHub LFS quota is currently exceeded)."
        )
        return

    try:
        with path.open("r", encoding="utf-8") as f:
            nb = json.load(f)
    except json.JSONDecodeError as exc:
        st.error(f"Could not parse `{path.name}` as a Jupyter notebook: {exc}")
        return

    cells = nb.get("cells", [])
    if not cells:
        st.info("This notebook has no cells.")
        return

    for idx, cell in enumerate(cells, start=1):
        cell_type = cell.get("cell_type")
        source = "".join(cell.get("source", []))
        if not source.strip():
            continue

        if cell_type == "markdown":
            st.markdown(source)
        elif cell_type == "code":
            st.caption(f"Cell {idx}")
            st.code(source, language="python")
            outputs = cell.get("outputs", [])
            if outputs:
                _render_notebook_outputs(outputs)
        else:
            st.text(source)


def render_code(path: Path) -> None:
    """Render source code with syntax highlighting."""
    lang = LANG_BY_EXT.get(path.suffix.lower(), "text")
    content = path.read_text(encoding="utf-8", errors="replace")
    st.code(content, language=lang, line_numbers=True)


def render_markdown(path: Path) -> None:
    """Render a markdown document."""
    content = path.read_text(encoding="utf-8", errors="replace")
    st.markdown(content)


def render_dataset(path: Path) -> None:
    """Render a CSV dataset with preview table and quick summary."""
    df = pd.read_csv(path)
    c1, c2, c3 = st.columns(3)
    c1.metric("Rows", f"{len(df):,}")
    c2.metric("Columns", f"{df.shape[1]}")
    c3.metric("Missing Values", f"{int(df.isna().sum().sum()):,}")

    st.dataframe(df.head(200), use_container_width=True)

    numeric_cols = df.select_dtypes(include="number").columns.tolist()
    if numeric_cols:
        with st.expander("Numeric Summary & Quick Plot", expanded=False):
            st.dataframe(df[numeric_cols].describe(), use_container_width=True)
            col_to_plot = st.selectbox("Plot column", numeric_cols, key=f"plot_{path}")
            st.line_chart(df[col_to_plot].dropna().head(500))


def render_image(path: Path, caption: str | None = None) -> None:
    """Render an image file."""
    st.image(str(path), caption=caption or path.name, use_container_width=True)


def render_assets(root: Path, assets: list[str]) -> None:
    """Render associated image/media assets listed on an entry."""
    img_exts = {".png", ".jpg", ".jpeg", ".gif", ".webp"}
    images = [root / a for a in assets if Path(a).suffix.lower() in img_exts and (root / a).exists()]
    if not images:
        return
    with st.expander(f"Associated Visual Assets ({len(images)})", expanded=False):
        cols = st.columns(min(3, len(images)))
        for i, img_path in enumerate(images):
            with cols[i % len(cols)]:
                st.image(str(img_path), caption=img_path.name, use_container_width=True)


def render_course(entry: dict, all_projects: list[dict]) -> None:
    """Render a course overview with clickable child entries."""
    st.subheader("Assignments & Materials")

    children = entry.get("children", [])
    lookup = {p["id"]: p for p in all_projects}

    cols = st.columns(2)
    for i, cid in enumerate(children):
        child = lookup.get(cid)
        if not child:
            continue

        with cols[i % 2]:
            with st.container(border=True):
                st.markdown(f"### {child['title']}")
                if child.get("description"):
                    st.caption(child["description"])
                if st.button("Open", key=f"open_{cid}"):
                    st.session_state["selected_override"] = child
                    st.rerun()


def render_entry(root: Path, entry: dict, all_projects: list[dict]) -> None:
    """Dispatch rendering based on entry type."""
    render_metadata(entry)
    doc_type = entry.get("type")

    if doc_type == "course":
        render_course(entry, all_projects)
        return

    rel_path = entry.get("path")
    if not rel_path:
        st.warning("No file path specified for this entry.")
        return

    file_path = root / rel_path
    if not file_path.exists():
        st.error(f"File not found: `{rel_path}`")
        return

    if doc_type == "notebook":
        render_notebook(file_path)
    elif doc_type == "code":
        render_code(file_path)
    elif doc_type == "markdown":
        render_markdown(file_path)
    elif doc_type == "dataset":
        render_dataset(file_path)
    elif doc_type == "image":
        render_image(file_path, caption=entry.get("title"))
    else:
        st.warning(f"Unsupported document type: `{doc_type}`")

    if entry.get("assets"):
        render_assets(root, entry["assets"])
