from app.core.config import Settings
from app.models.schemas import GapItem
from app.services.embedding_service import EmbeddingService


class SimilarityService:
    def __init__(self, embedding_service: EmbeddingService, settings: Settings):
        self.embedding_service = embedding_service
        self.settings = settings

    def requirement_matches(
        self, requirements: list[str], evidence: list[str]
    ) -> list[tuple[str, str | None, float, str]]:
        if not requirements:
            return []
        clean_evidence = [e for e in evidence if e and e.strip()]
        if not clean_evidence:
            return [(req, None, 0.0, "gap") for req in requirements]
        sim_matrix = self.embedding_service.pairwise_tfidf_similarity(requirements, clean_evidence)
        output: list[tuple[str, str | None, float, str]] = []
        for idx, req in enumerate(requirements):
            row = sim_matrix[idx]
            best_idx = int(row.argmax())
            best_score = float(row[best_idx])
            best_text = clean_evidence[best_idx]
            output.append((req, best_text, best_score, self.match_level(best_score)))
        return output

    def match_level(self, score: float) -> str:
        if score >= self.settings.strong_match_threshold:
            return "strong"
        if score >= self.settings.partial_match_threshold:
            return "partial"
        if score >= self.settings.weak_match_threshold:
            return "weak"
        return "gap"

    def to_gap_items(
        self,
        matches: list[tuple[str, str | None, float, str]],
        default_recommendation: str,
    ) -> list[GapItem]:
        return [
            GapItem(
                requirement=req,
                resume_evidence=evidence[:260] if evidence else None,
                match_level=level,  # type: ignore[arg-type]
                gap="No sufficient resume evidence found." if level == "gap" else "Evidence is related but incomplete.",
                recommendation=default_recommendation,
                similarity=round(score, 3),
            )
            for req, evidence, score, level in matches
            if level in {"partial", "weak", "gap"}
        ]
