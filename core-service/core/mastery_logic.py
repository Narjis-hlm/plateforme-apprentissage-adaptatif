"""Logique métier pure : calcul de maîtrise et choix de la prochaine étape."""
from typing import Optional

from core import config


def compute_score(scores_recent_first: list[float], decay: float = config.RECENCY_DECAY) -> float:
    """Moyenne pondérée : la tentative la plus récente a le poids 1, puis decay, decay^2, etc."""
    if not scores_recent_first:
        return 0.0
    weights = [decay**i for i in range(len(scores_recent_first))]
    total = sum(s * w for s, w in zip(scores_recent_first, weights))
    return round(total / sum(weights), 4)


def level_for(
    score: float,
    gap_threshold: float = config.GAP_THRESHOLD,
    mastered_threshold: float = config.MASTERED_THRESHOLD,
) -> str:
    if score < gap_threshold:
        return "gap"
    if score < mastered_threshold:
        return "in_progress"
    return "mastered"


_DIFFICULTY_BY_LEVEL = {"gap": "easy", "in_progress": "medium", "mastered": "hard"}


def choose_next_step(
    notion_ids: list[int],
    prerequisites: dict[int, list[int]],
    mastery: dict[int, dict],
    fiche_done: set[int],
) -> Optional[dict]:
    candidates = []
    for nid in sorted(notion_ids):
        m = mastery.get(nid)
        if m and m["level"] == "mastered":
            continue
        if any(mastery.get(p, {}).get("level") != "mastered" for p in prerequisites.get(nid, [])):
            continue
        candidates.append((m["score"] if m else 0.0, nid))
    if not candidates:
        return None

    _, nid = min(candidates)
    m = mastery.get(nid)
    if m is None:
        return {
            "notion_id": nid,
            "activity": "quiz",
            "difficulty": "medium",
            "reason": "Test de positionnement : notion à prérequis acquis jamais évaluée",
        }
    if nid not in fiche_done:
        return {
            "notion_id": nid,
            "activity": "fiche",
            "difficulty": None,
            "reason": "Notion la plus faible dont les prérequis sont acquis : réviser d'abord la fiche",
        }
    return {
        "notion_id": nid,
        "activity": "quiz",
        "difficulty": _DIFFICULTY_BY_LEVEL[m["level"]],
        "reason": "Fiche consultée : nouveau quiz de difficulté ajustée au niveau actuel",
    }
