"""Auto-index course folders into registry.json while preserving curated entries."""

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent
REGISTRY_PATH = ROOT / "registry.json"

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


def build_registry() -> list[dict]:
    existing: list[dict] = []
    if REGISTRY_PATH.exists():
        with REGISTRY_PATH.open("r", encoding="utf-8") as f:
            existing = json.load(f).get("projects", [])

    known_paths = {p.get("path") for p in existing if p.get("path")}
    known_ids = {p.get("id") for p in existing if p.get("id")}
    projects = list(existing)

    for folder_name, course_title in COURSE_DIRS.items():
        course_dir = ROOT / folder_name
        if not course_dir.is_dir():
            continue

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
                    "description": f"{doc_type.title()} from {course_title} ({file_path.name}).",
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
