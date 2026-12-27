from __future__ import annotations

import re
from datetime import datetime
from app.models.schemas import ParsedResume
from app.utils.text_cleaner import clean_text, sectionize, split_lines


EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
PHONE_RE = re.compile(r"(?:\+?\d{1,3}[\s.-]?)?(?:\(?\d{3,5}\)?[\s.-]?)?\d{3,5}[\s.-]?\d{4}")
LINKEDIN_RE = re.compile(r"(?:https?://)?(?:www\.)?linkedin\.com/[^\s,)]+", re.I)
GITHUB_RE = re.compile(r"(?:https?://)?(?:www\.)?github\.com/[^\s,)]+", re.I)

MONTH_MAP = {
    "jan": 1, "january": 1, "feb": 2, "february": 2, "mar": 3, "march": 3,
    "apr": 4, "april": 4, "may": 5, "jun": 6, "june": 6,
    "jul": 7, "july": 7, "aug": 8, "august": 8, "sep": 9, "sept": 9, "september": 9,
    "oct": 10, "october": 10, "nov": 11, "november": 11, "dec": 12, "december": 12,
}

DATE_RANGE_RE = re.compile(
    r"(?:(?P<sm>[A-Za-z]{3,9})\s+)?(?P<sy>20\d{2}|19\d{2})\s*(?:-|–|—|to)\s*(?:(?P<em_present>present|current|now)|(?:(?P<em>[A-Za-z]{3,9})\s+)?(?P<ey>20\d{2}|19\d{2}))",
    re.I,
)


class ResumeParser:
    def parse(self, text: str) -> ParsedResume:
        cleaned = clean_text(text)
        sections = sectionize(cleaned)
        lines = split_lines(cleaned)
        email = self._first_match(EMAIL_RE, cleaned)
        phone = self._first_match(PHONE_RE, cleaned)
        linkedin = self._first_match(LINKEDIN_RE, cleaned)
        github = self._first_match(GITHUB_RE, cleaned)
        name = self._guess_name(lines, email)

        return ParsedResume(
            name=name,
            email=email,
            phone=phone,
            linkedin=linkedin,
            github=github,
            summary=sections.get("summary"),
            skills=self._items_from_section(sections.get("skills", "")),
            education=self._items_from_section(sections.get("education", "")),
            work_experience=self._items_from_section(sections.get("experience", "")),
            internships=self._items_from_section(sections.get("internships", "")),
            projects=self._items_from_section(sections.get("projects", "")),
            certifications=self._items_from_section(sections.get("certifications", "")),
            achievements=self._items_from_section(sections.get("achievements", "")),
            raw_text=cleaned,
            sections=sections or {"unknown": cleaned},
        )

    def estimate_education_status(self, parsed: ParsedResume) -> dict:
        """Detect college year range (e.g. 2023–2027) and whether the candidate is a student/fresher."""
        now_year = datetime.now().year
        edu_text = " ".join(parsed.education) or parsed.sections.get("education", "")
        college_years = None
        grad_year = None
        is_current_student = False

        range_match = re.search(r"\b(20\d{2})\s*(?:-|–|—|to)\s*(20\d{2})\b", edu_text)
        if range_match:
            start_y, end_y = int(range_match.group(1)), int(range_match.group(2))
            if 1995 <= start_y <= end_y <= now_year + 6:
                college_years = f"{start_y}–{end_y}"
                grad_year = end_y
                is_current_student = end_y >= now_year
        else:
            single_years = [int(y) for y in re.findall(r"\b(20\d{2})\b", edu_text)]
            if single_years:
                grad_year = max(single_years)
                college_years = str(grad_year)
                is_current_student = grad_year >= now_year

        internship_count = self._count_internships(parsed)
        return {
            "college_years": college_years,
            "graduation_year": grad_year,
            "is_current_student": is_current_student,
            "internship_count": internship_count,
        }

    def _count_internships(self, parsed: ParsedResume) -> int:
        exp_lines = split_lines("\n".join(parsed.work_experience) or parsed.sections.get("experience", ""))
        inline_count = sum(1 for line in exp_lines if re.search(r"\bintern(ship)?\b", line, re.I))
        intern_text = "\n".join(parsed.internships) or parsed.sections.get("internships", "")
        if intern_text:
            range_hits = len(list(DATE_RANGE_RE.finditer(intern_text)))
            explicit_count = range_hits if range_hits > 0 else max(1, len(split_lines(intern_text)) // 2)
        else:
            explicit_count = 0
        return inline_count + explicit_count

    def estimate_years_experience(self, parsed: ParsedResume) -> float | None:
        """Estimate years from experience date ranges; internships count as 0.5 each."""
        now = datetime.now()
        exp_text = "\n".join(parsed.work_experience) or parsed.sections.get("experience", "")
        intern_text = "\n".join(parsed.internships) or parsed.sections.get("internships", "")

        total_months = 0.0
        found_any = False

        # Separate internship lines inside experience section
        exp_lines = split_lines(exp_text)
        non_intern_lines: list[str] = []
        inline_intern_count = 0
        for line in exp_lines:
            if re.search(r"\bintern(ship)?\b", line, re.I):
                inline_intern_count += 1
            else:
                non_intern_lines.append(line)

        for match in DATE_RANGE_RE.finditer("\n".join(non_intern_lines)):
            sy = int(match.group("sy"))
            sm = MONTH_MAP.get((match.group("sm") or "").lower(), 1)
            if match.group("em_present"):
                ey, em = now.year, now.month
            else:
                ey = int(match.group("ey"))
                em = MONTH_MAP.get((match.group("em") or "").lower(), 12)
            months = (ey - sy) * 12 + (em - sm)
            if 0 < months <= 480:
                total_months += months
                found_any = True

        # Count explicit internships
        intern_count = inline_intern_count
        if intern_text:
            range_hits = len(list(DATE_RANGE_RE.finditer(intern_text)))
            intern_count += range_hits if range_hits > 0 else max(1, len(split_lines(intern_text)) // 2)
        if intern_count > 0:
            total_months += intern_count * 6.0  # 0.5 year each
            found_any = True

        # Fallback: look for explicit "X years of experience" in summary/raw
        if not found_any:
            exp_claim = re.search(r"\b(\d+(?:\.\d+)?)\+?\s*(?:years?|yrs?)\s+(?:of\s+)?experience\b", parsed.raw_text, re.I)
            if exp_claim:
                val = float(exp_claim.group(1))
                if 0 <= val <= 45:
                    return round(val, 1)
            # If user clearly lists education/projects only with no experience section -> likely fresher (0.0)
            if parsed.education and not parsed.work_experience and not parsed.internships:
                return 0.0
            return None

        return round(total_months / 12.0, 1)

    def _first_match(self, pattern: re.Pattern[str], text: str) -> str | None:
        match = pattern.search(text)
        return match.group(0) if match else None

    def _guess_name(self, lines: list[str], email: str | None) -> str | None:
        for line in lines[:8]:
            lower = line.lower()
            if email and email in line:
                continue
            if any(token in lower for token in ["resume", "curriculum", "linkedin", "github", "@", "http"]):
                continue
            words = line.split()
            if 1 < len(words) <= 4 and all(word[:1].isalpha() for word in words):
                return line
        return None

    def _items_from_section(self, text: str) -> list[str]:
        if not text:
            return []
        parts: list[str] = []
        for line in split_lines(text):
            if "," in line and len(line) < 220 and not re.search(r"\b(20\d{2}|19\d{2})\b", line):
                # Strip leading category label like "Languages: Python, SQL"
                cleaned_line = re.sub(r"^[A-Za-z &/]+:\s*", "", line)
                parts.extend([item.strip() for item in cleaned_line.split(",") if item.strip()])
            else:
                parts.append(line)
        return parts[:60]
