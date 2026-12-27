from __future__ import annotations

import json
import re
from pathlib import Path
from app.models.schemas import ParsedJD


DEFAULT_SKILLS_FALLBACK = [
    {"name": "Python", "aliases": ["python3"], "category": "Programming Languages", "departments": ["Software Engineering", "Data Science", "Data Engineering"]},
    {"name": "SQL", "aliases": ["structured-query-language"], "category": "Data", "departments": ["Data Analytics", "Data Engineering", "Backend"]},
    {"name": "Machine Learning", "aliases": ["ml", "machine-learning"], "category": "ML/AI", "departments": ["ML & AI", "Data Science"]},
    {"name": "PostgreSQL", "aliases": ["postgres"], "category": "Databases", "departments": ["Backend", "Data Engineering"]},
    {"name": "Docker", "aliases": ["containers"], "category": "Cloud/DevOps", "departments": ["DevOps", "SRE", "Backend"]},
    {"name": "AWS", "aliases": ["amazon-web-services"], "category": "Cloud/DevOps", "departments": ["DevOps", "Backend", "Data Engineering"]},
    {"name": "CI/CD", "aliases": ["ci-cd", "cicd"], "category": "Cloud/DevOps", "departments": ["DevOps", "SRE"]},
    {"name": "Kubernetes", "aliases": ["k8s"], "category": "Cloud/DevOps", "departments": ["DevOps", "SRE"]},
]


def _tag_key(raw: str) -> str:
    """Normalize a tag string for alias lookup (case/whitespace/hyphen tolerant)."""
    cleaned = raw.strip().lower()
    cleaned = re.sub(r"[\s_/]+", "-", cleaned)
    cleaned = re.sub(r"-{2,}", "-", cleaned)
    return cleaned.strip("-")


class SkillExtractor:
    def __init__(self, kb_path: Path | None = None):
        self.skills = self._load_skills(kb_path)
        self.by_name: dict[str, dict] = {}
        self.alias_to_skill: dict[str, dict] = {}
        self.tag_to_skill: dict[str, dict] = {}
        for item in self.skills:
            self.by_name[item["name"].lower()] = item
            for alias in [item["name"], *item.get("aliases", [])]:
                low = alias.lower().strip()
                if not low:
                    continue
                self.alias_to_skill[low] = item
                self.tag_to_skill[_tag_key(low)] = item
                # Also index space-separated variant of hyphenated aliases
                if "-" in low:
                    self.alias_to_skill[low.replace("-", " ")] = item

    def extract(self, text: str) -> list[dict]:
        found: dict[str, dict] = {}
        normalized_text = f" {text.lower()} "
        # Check longer aliases first to avoid partial shadowing issues
        for alias in sorted(self.alias_to_skill.keys(), key=len, reverse=True):
            item = self.alias_to_skill[alias]
            if item["name"] in found:
                continue
            # Avoid matching 1-char skill like "C" or "R" unless clearly isolated
            if len(alias) == 1:
                pattern = r"(?<![a-z0-9+#.])" + re.escape(alias) + r"(?![a-z0-9+#.])"
                # Require uppercase token in original text for single-letter languages (C, R)
                if not re.search(r"(?<![A-Za-z0-9+#.])" + re.escape(alias.upper()) + r"(?![A-Za-z0-9+#.])", text):
                    continue
                if alias == "c" and re.search(r"\bc\+\+|\bc#", normalized_text):
                    # Verify standalone C exists
                    if not re.search(r"(?<![A-Za-z0-9+#.])C(?![+#A-Za-z0-9])", text):
                        continue
            elif alias == "ai":
                # Keep "ai" strict so words like "said" never trigger it
                pattern = r"(?<![a-z0-9])ai(?![a-z0-9])"
            else:
                pattern = r"(?<![a-z0-9+#.])" + re.escape(alias) + r"(?![a-z0-9+#])"
            if re.search(pattern, normalized_text):
                found[item["name"]] = {
                    "name": item["name"],
                    "category": item.get("category"),
                    "matched_alias": alias,
                }
        return sorted(found.values(), key=lambda x: x["name"])

    def normalize_tag(self, raw_tag: str) -> str:
        """Map a workbook skill tag to its canonical KB skill name, or preserve normalized raw tag."""
        cleaned = raw_tag.strip()
        if not cleaned:
            return ""
        item = self.tag_to_skill.get(_tag_key(cleaned)) or self.alias_to_skill.get(cleaned.lower())
        if item:
            return item["name"]
        return _tag_key(cleaned)

    def normalize_tags(self, raw_tags: list[str]) -> list[str]:
        seen: set[str] = set()
        result: list[str] = []
        for tag in raw_tags:
            norm = self.normalize_tag(tag)
            if not norm:
                continue
            key = norm.lower()
            if key not in seen:
                seen.add(key)
                result.append(norm)
        return result

    def enrich_jd(self, jd: ParsedJD) -> ParsedJD:
        extracted = self.extract(jd.raw_text)
        hard = {skill["name"] for skill in extracted if skill.get("category") != "Soft Skills"}
        soft = {skill["name"] for skill in extracted if skill.get("category") == "Soft Skills"}
        jd.required_skills = sorted(hard)
        jd.soft_skills = sorted(soft)
        jd.tools_technologies = sorted(
            {
                s["name"]
                for s in extracted
                if s.get("category") in {"Cloud/DevOps", "Cloud", "Databases", "Tools", "ML/AI", "AI"}
            }
        )
        return jd

    def recommendation_for(self, skill: str) -> str:
        item = self.by_name.get(skill.lower())
        if item and item.get("learning_recommendations"):
            return item["learning_recommendations"][0]
        if item and item.get("example_projects"):
            return f"Build a focused project: {item['example_projects'][0]}."
        return f"Add verifiable hands-on evidence for {skill}, such as a project, certification, or work bullet."

    def category_for(self, skill: str) -> str | None:
        item = self.by_name.get(skill.lower())
        return item.get("category") if item else None

    def departments_for(self, skill: str) -> list[str]:
        item = self.by_name.get(skill.lower())
        return list(item.get("departments", [])) if item else []

    def _load_skills(self, path: Path | None) -> list[dict]:
        if path and path.exists():
            return json.loads(path.read_text(encoding="utf-8"))
        return DEFAULT_SKILLS_FALLBACK
