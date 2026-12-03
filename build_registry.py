"""Auto-index course folders into registry.json with rich, file-derived descriptions."""

import ast
import csv
import json
import re
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent
REGISTRY_PATH = ROOT / "registry.json"
LFS_PREFIX = "version https://git-lfs.github.com/spec/v1"

COURSE_DIRS = {
    "Affective Computing 2025": "Affective Computing 2025",
    "artificial_intelligent": "Artificial Intelligence",
    "bigdata": "Big Data Processing & Analysis",
    "computer_graphics_github": "Computer Graphics",
    "datamining": "Data Mining",
    "deep_learning": "Deep Learning 2024",
    "intro_to_social_network_analysis": "Social Network Analysis",
    "machine_vision": "Machine Vision",
    "mobile": "Mobile Computing",
    "multimodal": "Multimodal Systems",
    "optimal_control_reinforcement_learning": "Optimal Control & RL",
    "statistical_signal_processing": "Statistical Signal Processing",
    "Towards Data Mining 2025": "Towards Data Mining 2025",
}

EXT_TO_TYPE = {
    ".ipynb": "notebook",
    ".py": "code",
    ".r": "code",
    ".kt": "code",
    ".m": "code",
    ".glsl": "code",
    ".vert": "code",
    ".frag": "code",
    ".md": "markdown",
    ".csv": "dataset",
    ".png": "image",
    ".jpg": "image",
    ".jpeg": "image",
}

SKIP_DIRS = {".git", ".venv", "__pycache__", ".ipynb_checkpoints", "node_modules"}


def slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")


def humanize_filename(path: Path) -> str:
    stem = path.stem.replace("_", " ").replace("-", " ")
    return re.sub(r"\s+", " ", stem).strip().title()


def _is_lfs_pointer(path: Path) -> bool:
    try:
        return path.read_bytes()[:128].decode("utf-8", errors="ignore").startswith(LFS_PREFIX)
    except OSError:
        return False


def _first_prose_paragraph(lines: list[str]) -> str:
    """Extract the first meaningful prose paragraph from markdown lines."""
    buf: list[str] = []
    in_code = False
    for line in lines:
        s = line.strip()
        if s.startswith("```"):
            in_code = not in_code
            continue
        if in_code:
            continue
        if not s:
            if buf:
                break
            continue
        if s.startswith(("#", "---", "===", "|", "![", "\\[", "$$")):
            if buf:
                break
            continue
        if s.startswith(("- ", "* ")) and not buf:
            buf.append(s.lstrip("-* "))
            continue
        buf.append(s)
    text = " ".join(buf)
    return text[:260].rstrip() + ("..." if len(text) > 260 else "")


def _parse_readme_sections(course_dir: Path) -> dict[str, str]:
    """Parse README.md headings in a course folder into {normalized_key: summary}."""
    readme = course_dir / "README.md"
    if not readme.is_file():
        return {}
    sections: dict[str, list[str]] = {}
    current_key: str | None = None
    for line in readme.read_text(encoding="utf-8", errors="replace").splitlines():
        m = re.match(r"^#{1,4}\s+(.+)$", line.strip())
        if m:
            heading = m.group(1).strip()
            if heading.lower() not in {"objective", "overview", "contents", "tasks", "questions", "learning goals", "content overview"}:
                current_key = heading.lower()
                sections.setdefault(current_key, [])
                continue
        if current_key is not None:
            sections[current_key].append(line)

    summaries: dict[str, str] = {}
    for key, lines in sections.items():
        para = _first_prose_paragraph(lines)
        if para:
            summaries[key] = para
    return summaries


def _describe_code(path: Path) -> str:
    text = path.read_text(encoding="utf-8", errors="replace")
    ext = path.suffix.lower()
    if ext == ".py":
        try:
            tree = ast.parse(text)
            doc = ast.get_docstring(tree)
            if doc:
                first_line = doc.strip().splitlines()[0].strip()
                if first_line:
                    return first_line[:240]
            defs = [n.name for n in tree.body if isinstance(n, (ast.FunctionDef, ast.ClassDef))]
            if defs:
                preview = ", ".join(defs[:5]) + ("..." if len(defs) > 5 else "")
                return f"Python script defining {preview} ({path.name})."
        except SyntaxError:
            pass

    comments: list[str] = []
    for line in text.splitlines()[:25]:
        s = line.strip()
        if not s:
            if comments:
                break
            continue
        if s.startswith(("#", "//", "%")):
            cleaned = s.lstrip("#/% ").strip()
            if cleaned and not cleaned.startswith("!"):
                comments.append(cleaned)
        else:
            break
    if comments:
        joined = " ".join(comments)
        return joined[:240] + ("..." if len(joined) > 240 else "")
    return f"{ext.lstrip('.').upper()} source file in {path.parent.name} ({path.name})."


def _describe_markdown(path: Path) -> str:
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    para = _first_prose_paragraph(lines)
    if para:
        return para
    return f"Markdown documentation in {path.parent.name} ({path.name})."


def _describe_dataset(path: Path) -> str:
    if _is_lfs_pointer(path):
        return f"CSV dataset stored in Git LFS ({path.name})."
    try:
        with path.open("r", encoding="utf-8", errors="replace", newline="") as f:
            reader = csv.reader(f)
            headers = next(reader, [])
            row_count = sum(1 for _ in reader)
        cols_preview = ", ".join(h.strip() for h in headers[:6] if h.strip())
        if len(headers) > 6:
            cols_preview += f", +{len(headers) - 6} more"
        if cols_preview:
            return f"CSV dataset with {row_count:,} rows and {len(headers)} columns ({cols_preview})."
        return f"CSV dataset with {row_count:,} rows ({path.name})."
    except Exception:
        return f"Tabular CSV dataset ({path.name})."


def _describe_image(path: Path, course_title: str) -> str:
    dims = ""
    try:
        with Image.open(path) as im:
            dims = f"{im.width}×{im.height}px "
    except Exception:
        pass
    folder = path.parent.name.replace("_", " ")
    label = humanize_filename(path)
    return f"{dims}{path.suffix.lstrip('.').upper()} visual ('{label}') in {course_title} / {folder}."


def _describe_notebook(path: Path, course_title: str, readme_sections: dict[str, str]) -> str:
    if not _is_lfs_pointer(path):
        try:
            nb = json.loads(path.read_text(encoding="utf-8"))
            for cell in nb.get("cells", []):
                if cell.get("cell_type") == "markdown":
                    para = _first_prose_paragraph("".join(cell.get("source", [])).splitlines())
                    if para:
                        return para
        except Exception:
            pass

    name_l = path.name.lower()
    stem_l = path.stem.lower()
    for key, summary in readme_sections.items():
        if name_l in key or stem_l in key:
            return summary
        # Match "exercise 1" / "exercise1" style headings
        m = re.search(r"exercise[_\s-]*(\d+)", stem_l)
        if m and re.search(rf"exercise\s*{m.group(1)}\b", key):
            return summary

    folder = path.parent.name.replace("_", " ")
    return f"Jupyter notebook '{humanize_filename(path)}' in {course_title} ({folder})."


def describe_file(path: Path, doc_type: str, course_title: str, readme_sections: dict[str, str]) -> str:
    if doc_type == "code":
        return _describe_code(path)
    if doc_type == "markdown":
        return _describe_markdown(path)
    if doc_type == "dataset":
        return _describe_dataset(path)
    if doc_type == "image":
        return _describe_image(path, course_title)
    if doc_type == "notebook":
        return _describe_notebook(path, course_title, readme_sections)
    return f"{doc_type.title()} in {course_title} ({path.name})."


def _is_generic_description(desc: str) -> bool:
    if not desc or not desc.strip():
        return True
    return bool(re.match(r"^(Notebook|Code|Markdown|Dataset|Image) from .+ \(.+\)\.$", desc.strip()))


def build_registry() -> list[dict]:
    existing: list[dict] = []
    if REGISTRY_PATH.exists():
        with REGISTRY_PATH.open("r", encoding="utf-8") as f:
            existing = json.load(f).get("projects", [])

    readme_cache: dict[str, dict[str, str]] = {
        folder_name: _parse_readme_sections(ROOT / folder_name)
        for folder_name in COURSE_DIRS
        if (ROOT / folder_name).is_dir()
    }

    # Refresh empty or generic descriptions on existing entries
    for entry in existing:
        rel = entry.get("path")
        if not rel or not _is_generic_description(entry.get("description", "")):
            continue
        fp = ROOT / rel
        if fp.is_file():
            top_folder = Path(rel).parts[0]
            entry["description"] = describe_file(
                fp,
                entry.get("type", "other"),
                entry.get("course", top_folder),
                readme_cache.get(top_folder, {}),
            )

    known_paths = {p.get("path") for p in existing if p.get("path")}
    known_ids = {p.get("id") for p in existing if p.get("id")}
    projects = list(existing)

    for folder_name, course_title in COURSE_DIRS.items():
        course_dir = ROOT / folder_name
        if not course_dir.is_dir():
            continue
        sections = readme_cache.get(folder_name, {})

        for file_path in sorted(course_dir.rglob("*")):
            if not file_path.is_file():
                continue
            if any(part in SKIP_DIRS for part in file_path.parts):
                continue

            ext = file_path.suffix.lower()
            doc_type = EXT_TO_TYPE.get(ext)
            if not doc_type:
                continue

            rel_path = file_path.relative_to(ROOT).as_posix()
            if rel_path in known_paths:
                continue

            entry_id = slugify(f"{folder_name}_{file_path.stem}_{ext.lstrip('.')}")
            if entry_id in known_ids:
                entry_id = slugify(rel_path)
            known_ids.add(entry_id)
            known_paths.add(rel_path)

            projects.append(
                {
                    "id": entry_id,
                    "title": humanize_filename(file_path),
                    "course": course_title,
                    "type": doc_type,
                    "path": rel_path,
                    "tags": [doc_type, ext.lstrip(".")],
                    "description": describe_file(file_path, doc_type, course_title, sections),
                }
            )

    return projects


def main() -> None:
    projects = build_registry()
    with REGISTRY_PATH.open("w", encoding="utf-8") as f:
        json.dump({"projects": projects}, f, indent=2, ensure_ascii=False)
        f.write("\n")
    print(f"Indexed {len(projects)} total entries into {REGISTRY_PATH.name}.")


if __name__ == "__main__":
    main()
