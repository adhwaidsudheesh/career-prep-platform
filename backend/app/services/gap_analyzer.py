from __future__ import annotations

import statistics
import uuid
from app.core.config import Settings
from app.models.schemas import (
    AnalysisResponse,
    Evidence,
    MatchedSkill,
    MissingSkill,
    PartialMatch,
    Recommendation,
    ResumeImprovement,
    ScoreBreakdown,
)
from app.services.embedding_service import EmbeddingService
from app.services.interview_service import InterviewService
from app.services.jd_parser import JDParser
from app.services.resume_parser import ResumeParser
from app.services.similarity_service import SimilarityService
from app.services.skill_extractor import SkillExtractor
from app.services.vector_store import VectorStore
from app.utils.text_cleaner import chunks_by_section


class GapAnalyzer:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.skill_extractor = SkillExtractor(settings.skill_kb_path)
        self.resume_parser = ResumeParser()
        self.jd_parser = JDParser(self.skill_extractor)
        self.embedding_service = EmbeddingService(settings)
        self.vector_store = VectorStore(settings)
        self.similarity = SimilarityService(self.embedding_service, settings)
        self.interviews = InterviewService()

    async def analyze(self, resume_text: str, jd_text: str) -> AnalysisResponse:
        resume = self.resume_parser.parse(resume_text[: self.settings.max_text_chars])
        jd = self.jd_parser.parse(jd_text[: self.settings.max_text_chars])
        resume_skills = self.skill_extractor.extract(resume.raw_text)
        resume_skill_names = {item["name"] for item in resume_skills}
        jd_skill_names = set(jd.required_skills) | set(jd.tools_technologies)

        analysis_id = str(uuid.uuid4())
        self._index_document(analysis_id, "resume_chunks", "resume", resume.sections)
        self._index_document(analysis_id, "job_description_chunks", "jd", jd.sections)

        matched, partial, missing = self._skill_matches(
            jd_skill_names, resume_skill_names, resume.raw_text, jd.raw_text
        )
        resume_evidence = (
            list(resume.sections.values())
            + resume.work_experience
            + resume.internships
            + resume.projects
            + resume.education
        )
        responsibility_matches = self.similarity.requirement_matches(jd.responsibilities, resume_evidence)
        experience_matches = self.similarity.requirement_matches(jd.experience_requirements, resume_evidence)
        education_matches = self.similarity.requirement_matches(
            jd.education_requirements, resume.education or [resume.raw_text]
        )

        responsibility_gaps = self.similarity.to_gap_items(
            responsibility_matches,
            "Add a resume bullet that directly connects your work to this responsibility, if truthful.",
        )
        experience_gaps = self.similarity.to_gap_items(
            experience_matches,
            "Clarify duration, scope, tools, and level of ownership for matching experience.",
        )
        education_gaps = self.similarity.to_gap_items(
            education_matches,
            "If this is a preferred requirement, emphasize equivalent coursework, certifications, or projects.",
        )

        semantic_score = self._semantic_score(resume.raw_text, jd.raw_text)
        scores = ScoreBreakdown(
            skills=self._ratio_score(len(matched) + 0.5 * len(partial), max(1, len(jd_skill_names))),
            experience=self._match_score(experience_matches),
            education=self._match_score(education_matches) if jd.education_requirements else 100,
            responsibilities=self._match_score(responsibility_matches),
            semantic_similarity=semantic_score,
        )
        overall = round(
            scores.skills * self.settings.score_weight_skills
            + scores.experience * self.settings.score_weight_experience
            + scores.responsibilities * self.settings.score_weight_responsibilities
            + scores.education * self.settings.score_weight_education
            + scores.semantic_similarity * self.settings.score_weight_semantic
        )

        retrieved = self._retrieve_context(analysis_id, jd.raw_text)
        recommendations = self._recommendations(missing, partial, retrieved)
        improvements = self._resume_improvements(resume, jd, missing)
        questions = self.interviews.generate(resume, jd, missing)

        return AnalysisResponse(
            analysis_id=analysis_id,
            jd_title=jd.job_title,
            label="AI-generated job fit estimate",
            overall_score=max(0, min(100, overall)),
            scores=scores,
            matched_skills=matched,
            partial_matches=partial,
            missing_skills=missing,
            experience_gaps=experience_gaps,
            education_gaps=education_gaps,
            responsibility_gaps=responsibility_gaps,
            recommendations=recommendations,
            resume_improvements=improvements,
            interview_questions=questions,
            retrieved_context=retrieved,
            parsed_resume=resume,
            parsed_jd=jd,
        )

    def _index_document(self, analysis_id: str, collection: str, document_type: str, sections: dict[str, str]) -> None:
        chunks = chunks_by_section(sections)
        texts = [chunk.text for chunk in chunks]
        if not texts:
            return
        embeddings = self.embedding_service.embed_texts(texts)
        metadatas = [
            {
                "analysis_id": analysis_id,
                "document_type": document_type,
                "section": chunk.section,
                "chunk_index": chunk.index,
                "source": document_type,
            }
            for chunk in chunks
        ]
        self.vector_store.upsert(collection, texts, embeddings, metadatas)

    def _skill_matches(self, jd_skills: set[str], resume_skills: set[str], resume_text: str, jd_text: str):
        matched: list[MatchedSkill] = []
        partial: list[PartialMatch] = []
        missing: list[MissingSkill] = []
        unmatched_skills: list[str] = []
        for skill in sorted(jd_skills):
            if skill in resume_skills:
                category = self.skill_extractor.category_for(skill)
                matched.append(
                    MatchedSkill(
                        skill=skill,
                        confidence=0.95,
                        evidence=self._evidence_sentence(resume_text, skill),
                        category=category,
                    )
                )
            else:
                unmatched_skills.append(skill)

        if unmatched_skills:
            # Check prerequisite / related skill overlap via lightweight KB + TF-IDF
            sim_matrix = self.embedding_service.pairwise_tfidf_similarity(
                [f"{s} experience project" for s in unmatched_skills],
                [resume_text[:4000]],
            )
            for idx, skill in enumerate(unmatched_skills):
                category = self.skill_extractor.category_for(skill)
                score = float(sim_matrix[idx, 0])
                if score >= self.settings.partial_match_threshold:
                    partial.append(
                        PartialMatch(
                            skill=skill,
                            confidence=round(score, 3),
                            resume_evidence="Resume contains related terminology but does not clearly name this skill.",
                            jd_requirement=self._evidence_sentence(jd_text, skill),
                            recommendation=self.skill_extractor.recommendation_for(skill),
                        )
                    )
                else:
                    missing.append(
                        MissingSkill(
                            skill=skill,
                            importance="high",
                            reason="Required or emphasized in the JD but not sufficiently demonstrated in the resume.",
                            recommendation=self.skill_extractor.recommendation_for(skill),
                            category=category,
                        )
                    )
        return matched, partial, missing

    def _retrieve_context(self, analysis_id: str, jd_text: str) -> list[Evidence]:
        query_embedding = self.embedding_service.embed_text(jd_text[:4000])
        rows = self.vector_store.query("resume_chunks", query_embedding, n_results=6, where={"analysis_id": analysis_id})
        return [
            Evidence(
                source="resume",
                section=row["metadata"].get("section", "unknown"),
                text=row["text"][:320],
                similarity=round(row["similarity"], 3),
            )
            for row in rows
        ]

    def _recommendations(
        self, missing: list[MissingSkill], partial: list[PartialMatch], evidence: list[Evidence]
    ) -> list[Recommendation]:
        output: list[Recommendation] = []
        for item in missing[:6]:
            output.append(
                Recommendation(
                    priority=item.importance,
                    title=f"Close the {item.skill} gap",
                    rationale=item.reason,
                    action=item.recommendation,
                    evidence=evidence[:2],
                )
            )
        for item in partial[:4]:
            output.append(
                Recommendation(
                    priority="medium",
                    title=f"Make {item.skill} evidence explicit",
                    rationale=item.resume_evidence,
                    action=item.recommendation,
                    evidence=evidence[:2],
                )
            )
        return output

    def _resume_improvements(self, resume, jd, missing: list[MissingSkill]) -> list[ResumeImprovement]:
        improvements = []
        if missing:
            improvements.append(
                ResumeImprovement(
                    area="Missing JD keywords",
                    current_evidence=None,
                    suggestion="Add truthful evidence for: " + ", ".join(item.skill for item in missing[:8]),
                    rationale="These skills appear in the JD but were not strongly supported by resume evidence.",
                )
            )
        bullets = resume.work_experience + resume.projects
        weak = next((line for line in bullets if not any(char.isdigit() for char in line)), None)
        if weak:
            improvements.append(
                ResumeImprovement(
                    area="Measurable impact",
                    current_evidence=weak[:200],
                    suggestion="Add a verified metric, scale, accuracy, latency, cost, or outcome if you can substantiate it.",
                    rationale="Specific outcomes make resume evidence stronger without fabricating metrics.",
                )
            )
        if jd.responsibilities and not resume.projects:
            improvements.append(
                ResumeImprovement(
                    area="Relevant projects",
                    current_evidence=None,
                    suggestion="Highlight one project that maps directly to the JD responsibilities.",
                    rationale="Project evidence helps bridge experience gaps for early-career roles.",
                )
            )
        return improvements

    def _semantic_score(self, resume_text: str, jd_text: str) -> int:
        mat = self.embedding_service.pairwise_tfidf_similarity([resume_text[:5000]], [jd_text[:5000]])
        score = float(mat[0, 0]) if mat.size else 0.0
        return max(0, min(100, round(score * 100)))

    def _match_score(self, matches: list[tuple[str, str | None, float, str]]) -> int:
        if not matches:
            return 100
        adjusted = [
            100 if level == "strong" else 70 if level == "partial" else 45 if level == "weak" else max(0, round(score * 100))
            for _, _, score, level in matches
        ]
        return round(statistics.mean(adjusted))

    def _ratio_score(self, numerator: float, denominator: int) -> int:
        return max(0, min(100, round((numerator / denominator) * 100)))

    def _evidence_sentence(self, text: str, skill: str) -> str:
        for sentence in text.replace("\n", ". ").split("."):
            if skill.lower() in sentence.lower():
                return sentence.strip()[:240]
        return "Mentioned in document."
