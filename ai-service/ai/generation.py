"""Génération de quiz et de fiches à partir des passages retrouvés (RAG).

- le LLM doit répondre uniquement avec le contexte fourni et désigner le passage justificatif ;
- la source (document, page) est déduite du passage cité : elle ne vient jamais du LLM => traçabilité 100 % ;
- la sortie JSON est validée (Pydantic) ; en cas d'échec, nouvelle tentative (max_retries).
"""
import json
import random
import re
from typing import Callable, Optional

from pydantic import BaseModel, Field

from ai.errors import AppError
from ai.schemas import FicheContent, QuizQuestion, Source

DIFFICULTY_HELP = {
    "easy": "facile : définitions et rappels de cours",
    "medium": "moyenne : compréhension et reformulation",
    "hard": "difficile : application, analyse et cas concrets",
}


class GenerationFailed(AppError):
    def __init__(self, message: str, retries: int = 0, valid: int = 0, invalid: int = 0):
        super().__init__(502, "generation_failed", message)
        self.retries, self.valid, self.invalid = retries, valid, invalid


class RawQuestion(BaseModel):
    question: str = Field(min_length=3)
    options: list[str] = Field(min_length=4, max_length=4)
    correct_index: int = Field(ge=0, le=3)
    explanation: str = Field(min_length=1)
    passage: int = Field(ge=0)


class RawFiche(BaseModel):
    definitions: list[str] = []
    key_points: list[str] = []
    common_mistakes: list[str] = []
    summary: Optional[str] = None
    passages: list[int] = Field(min_length=1)


def parse_json(raw: str):
    text = raw.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text).strip()
    return json.loads(text)


def format_passages(passages: list[dict]) -> str:
    return "\n\n".join(f"[{i}] ({p['document']}, page {p['page']})\n{p['content']}" for i, p in enumerate(passages))


def _notion_label(notion: dict) -> str:
    return f"« {notion['name']} »" + (f" ({notion['description']})" if notion.get("description") else "")


def build_quiz_prompt(notion: dict, passages: list[dict], n: int, difficulty: str, already: list[str]) -> str:
    example = (
        '{"questions":[{"question":"...","options":["...","...","...","..."],'
        '"correct_index":0,"explanation":"...","passage":0}]}'
    )
    avoid = ("\nQuestions déjà posées (ne pas les répéter) :\n- " + "\n- ".join(already)) if already else ""
    return (
        f"Tu es un enseignant. Génère {n} questions à choix multiples (QCM) sur la notion {_notion_label(notion)}.\n"
        f"Difficulté : {DIFFICULTY_HELP[difficulty]}.\n"
        "RÈGLES STRICTES :\n"
        "- Utilise UNIQUEMENT les passages de cours ci-dessous, n'invente rien.\n"
        "- Chaque question a exactement 4 options distinctes et une seule bonne réponse.\n"
        '- "correct_index" est l\'index (0 à 3) de la bonne option.\n'
        '- "explanation" explique brièvement pourquoi la réponse est correcte.\n'
        '- "passage" est le numéro du passage qui justifie la réponse.\n'
        "- Rédige dans la langue des passages.\n"
        f"- Réponds UNIQUEMENT avec du JSON de la forme : {example}\n"
        f"{avoid}\n\nPASSAGES :\n{format_passages(passages)}\n"
    )


def build_fiche_prompt(notion: dict, passages: list[dict], type_: str) -> str:
    if type_ == "fiche":
        goal = "une fiche de révision (définitions, points clés, erreurs fréquentes)"
        example = '{"definitions":["..."],"key_points":["..."],"common_mistakes":["..."],"passages":[0]}'
    else:
        goal = "un résumé de 5 à 8 phrases avec quelques points clés"
        example = '{"summary":"...","key_points":["..."],"passages":[0]}'
    return (
        f"Tu es un enseignant. Rédige {goal} sur la notion {_notion_label(notion)}.\n"
        "RÈGLES STRICTES :\n"
        "- Utilise UNIQUEMENT les passages de cours ci-dessous, n'invente rien.\n"
        '- "passages" liste les numéros des passages réellement utilisés.\n'
        "- Rédige dans la langue des passages.\n"
        f"- Réponds UNIQUEMENT avec du JSON de la forme : {example}\n\n"
        f"PASSAGES :\n{format_passages(passages)}\n"
    )


def validate_questions(items: list, passages: list[dict], rng=random) -> tuple[list[QuizQuestion], int]:
    """Valide chaque question ; les options sont mélangées (le LLM place souvent la bonne réponse en premier)."""
    valid, invalid = [], 0
    for item in items:
        try:
            raw = RawQuestion.model_validate(item)
            options = [o.strip() for o in raw.options]
            if "" in options or len({o.lower() for o in options}) != 4:
                raise ValueError("options vides ou en double")
            if raw.passage >= len(passages):
                raise ValueError("passage inexistant")
            order = list(range(4))
            rng.shuffle(order)
            passage = passages[raw.passage]
            valid.append(
                QuizQuestion(
                    question=raw.question.strip(),
                    options=[options[i] for i in order],
                    correct_index=order.index(raw.correct_index),
                    explanation=raw.explanation.strip(),
                    source=Source(document=passage["document"], page=passage["page"]),
                )
            )
        except ValueError:  # ValidationError de Pydantic en est une sous-classe
            invalid += 1
    return valid, invalid


def generate_quiz_questions(
    llm_fn: Callable[[str], str],
    notion: dict,
    passages: list[dict],
    n: int,
    difficulty: str,
    max_retries: int = 2,
    rng=random,
) -> dict:
    valid: list[QuizQuestion] = []
    seen: set[str] = set()
    invalid = attempts = 0
    for _ in range(max_retries + 1):
        attempts += 1
        need = n - len(valid)
        raw = llm_fn(build_quiz_prompt(notion, passages, need, difficulty, [q.question for q in valid]))
        try:
            data = parse_json(raw)
            items = data.get("questions") if isinstance(data, dict) else data
            if not isinstance(items, list):
                raise ValueError("liste de questions absente")
        except ValueError:
            invalid += need
            continue
        new, bad = validate_questions(items, passages, rng)
        invalid += bad
        for q in new:
            if q.question.lower() not in seen:
                seen.add(q.question.lower())
                valid.append(q)
        if len(valid) >= n:
            break
    if not valid:
        raise GenerationFailed("Le LLM n'a pas fourni de QCM valide", attempts - 1, 0, invalid)
    questions = valid[:n]
    return {"questions": questions, "retries": attempts - 1, "valid": len(questions), "invalid": invalid}


def validate_fiche(data, passages: list[dict], type_: str) -> tuple[FicheContent, list[Source]]:
    if not isinstance(data, dict):
        raise ValueError("objet JSON attendu")
    raw = RawFiche.model_validate(data)
    sources: list[Source] = []
    for i in raw.passages:
        if 0 <= i < len(passages):
            src = Source(document=passages[i]["document"], page=passages[i]["page"])
            if src not in sources:
                sources.append(src)
    if not sources:
        raise ValueError("aucun passage valide cité")
    clean = lambda items: [s.strip() for s in items if s and s.strip()]
    if type_ == "fiche":
        content = FicheContent(
            definitions=clean(raw.definitions), key_points=clean(raw.key_points), common_mistakes=clean(raw.common_mistakes)
        )
        if not content.definitions or not content.key_points:
            raise ValueError("définitions et points clés requis")
    else:
        if not (raw.summary and raw.summary.strip()):
            raise ValueError("résumé requis")
        content = FicheContent(summary=raw.summary.strip(), key_points=clean(raw.key_points))
    return content, sources


def generate_fiche_content(
    llm_fn: Callable[[str], str], notion: dict, passages: list[dict], type_: str, max_retries: int = 2
) -> dict:
    attempts = 0
    for _ in range(max_retries + 1):
        attempts += 1
        raw = llm_fn(build_fiche_prompt(notion, passages, type_))
        try:
            content, sources = validate_fiche(parse_json(raw), passages, type_)
            return {"content": content, "sources": sources, "retries": attempts - 1}
        except ValueError:
            continue
    raise GenerationFailed("Le LLM n'a pas fourni de fiche valide", attempts - 1)
