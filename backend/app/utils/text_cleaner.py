import re
from dataclasses import dataclass


SECTION_ALIASES = {
    "summary": ["summary", "profile", "objective", "professional summary", "about me", "career objective"],
    "skills": ["skills", "technical skills", "core competencies", "technologies", "tech stack", "tools and technologies"],
    "education": ["education", "academic background", "academics", "qualifications"],
    "experience": ["experience", "work experience", "employment", "professional experience", "career history"],
    "internships": ["internship", "internships", "industrial training"],
    "projects": ["projects", "academic projects", "personal projects", "key projects", "selected projects"],
    "certifications": ["certifications", "certificates", "licenses", "courses"],
    "achievements": ["achievements", "awards", "honors", "accomplishments"],
    "requirements": ["requirements", "required qualifications", "what you bring", "must have", "minimum qualifications"],
    "preferred": ["preferred", "preferred qualifications", "nice to have", "bonus", "plus"],
    "responsibilities": ["responsibilities", "what you will do", "duties", "role", "key responsibilities"],
}


def clean_text(text: str) -> str:
    text = text.replace("\x00", " ")
    text = re.sub(r"[\t\r]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    text = re.sub(r"[ ]{2,}", " ", text)
    return text.strip()


def split_lines(text: str) -> list[str]:
    return [line.strip(" -•*\t") for line in text.splitlines() if line.strip(" -•*\t")]


def chunk_text(text: str, chunk_size: int = 900, overlap: int = 120) -> list[str]:
    words = text.split()
    if not words:
        return []
    chunks: list[str] = []
    start = 0
    while start < len(words):
        end = min(start + chunk_size, len(words))
        chunks.append(" ".join(words[start:end]))
        if end == len(words):
            break
        start = max(0, end - overlap)
    return chunks


@dataclass(frozen=True)
class TextChunk:
    text: str
    section: str
    index: int


def sectionize(text: str) -> dict[str, str]:
    lines = text.splitlines()
    sections: dict[str, list[str]] = {"unknown": []}
    current = "unknown"
    alias_to_section = {alias: key for key, aliases in SECTION_ALIASES.items() for alias in aliases}
    for line in lines:
        normalized = re.sub(r"[^a-z ]", "", line.lower()).strip()
        if normalized in alias_to_section:
            current = alias_to_section[normalized]
            sections.setdefault(current, [])
            continue
        sections.setdefault(current, []).append(line)
    return {key: clean_text("\n".join(value)) for key, value in sections.items() if clean_text("\n".join(value))}


def chunks_by_section(sections: dict[str, str]) -> list[TextChunk]:
    output: list[TextChunk] = []
    for section, content in sections.items():
        for index, chunk in enumerate(chunk_text(content)):
            output.append(TextChunk(text=chunk, section=section, index=index))
    return output
