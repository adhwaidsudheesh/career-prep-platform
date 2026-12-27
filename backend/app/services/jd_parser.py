from __future__ import annotations

import re
from typing import TYPE_CHECKING
from app.models.schemas import ParsedJD
from app.utils.text_cleaner import clean_text, sectionize, split_lines

if TYPE_CHECKING:
    from app.services.skill_extractor import SkillExtractor


class JDParser:
    def __init__(self, skill_extractor: SkillExtractor | None = None):
        self.skill_extractor = skill_extractor

    def parse(self, text: str) -> ParsedJD:
        cleaned = clean_text(text)
        sections = sectionize(cleaned)
        lines = split_lines(cleaned)
        mandatory = self._requirement_lines(cleaned, required=True)
        preferred = self._requirement_lines(cleaned, required=False)
        responsibilities = self._items(sections.get("responsibilities", "")) or self._lines_with_verbs(lines)
        education = [
            line for line in lines
            if re.search(r"\b(degree|bachelor|master|phd|b\.?tech|m\.?tech|b\.?s\.?|m\.?s\.?|computer science|engineering)\b", line, re.I)
        ]
        experience = [
            line for line in lines
            if re.search(r"\b\d\+?\s*(years?|yrs?)|experience\b", line, re.I)
        ]

        jd = ParsedJD(
            job_title=self._guess_title(lines),
            company=self._guess_company(lines),
            required_skills=[],
            preferred_skills=[],
            education_requirements=education[:20],
            experience_requirements=experience[:20],
            responsibilities=responsibilities[:30],
            tools_technologies=[],
            soft_skills=[],
            domain_knowledge=[],
            mandatory_requirements=mandatory[:30],
            preferred_requirements=preferred[:30],
            raw_text=cleaned,
            sections=sections or {"unknown": cleaned},
        )
        # Fixed weakness: populate required_skills directly if extractor is supplied
        if self.skill_extractor is not None:
            jd = self.skill_extractor.enrich_jd(jd)
        return jd

    def _guess_title(self, lines: list[str]) -> str | None:
        for line in lines[:8]:
            if re.search(r"\b(engineer|developer|scientist|analyst|manager|architect|intern|specialist|designer)\b", line, re.I):
                return line[:120]
        return lines[0][:120] if lines else None

    def _guess_company(self, lines: list[str]) -> str | None:
        for line in lines[:10]:
            match = re.search(r"(?:at|company:)\s+([A-Z][A-Za-z0-9 &.-]{2,})", line)
            if match:
                return match.group(1).strip().rstrip(".")
        return None

    def _requirement_lines(self, text: str, required: bool) -> list[str]:
        cue = r"required|must|required qualifications|minimum" if required else r"preferred|nice to have|bonus|plus"
        output: list[str] = []
        active = False
        for line in split_lines(text):
            if re.search(cue, line, re.I):
                active = True
                if len(line) > 20:
                    output.append(line)
                continue
            if active and re.match(r"^[A-Z][A-Za-z ]{2,}:?$", line) and len(line.split()) < 6:
                active = False
            elif active:
                output.append(line)
        return output

    def _items(self, text: str) -> list[str]:
        return split_lines(text)[:40] if text else []

    def _lines_with_verbs(self, lines: list[str]) -> list[str]:
        verbs = r"build|develop|design|manage|analyze|deploy|collaborate|create|lead|implement|maintain|test"
        return [line for line in lines if re.search(rf"\b({verbs})\b", line, re.I)][:25]


def build_synthetic_jd(
    title: str,
    company: str,
    department: str,
    level: str | None = None,
    min_exp: float | None = None,
    region: str | None = None,
    work_mode: str | None = None,
    skills: list[str] | None = None,
) -> str:
    """Build a synthetic JD from workbook metadata (no employer page scraping)."""
    parts = [f"{title} at {company}.", f"Department: {department}."]
    if level:
        parts.append(f"Level: {level}.")
    if min_exp is not None:
        exp_str = f"{int(min_exp)}" if float(min_exp).is_integer() else f"{min_exp}"
        parts.append(f"Required experience: {exp_str}+ years.")
    else:
        parts.append("Required experience: Not specified in workbook.")
    if region:
        parts.append(f"Region: {region}.")
    if work_mode:
        parts.append(f"Work mode: {work_mode}.")
    skill_list = [s for s in (skills or []) if s]
    if skill_list:
        parts.append(f"Required skills: {', '.join(skill_list)}.")
    else:
        parts.append("Skills: Limited skill metadata available in the workbook.")
    parts.append(
        "Note: Generated from job workbook tags only. Paste the full job description for a deeper analysis."
    )
    return "\n".join(parts)
