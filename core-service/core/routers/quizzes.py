from typing import Optional

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from core import ai_client
from core.database import get_db, get_mongo
from core.deps import get_current_user
from core.errors import AppError
from core.models import Notion, User
from core.schemas import (
    AttemptResult,
    AttemptSubmit,
    AttemptSummary,
    CorrectionItem,
    GenerateQuizRequest,
    QuizPublic,
    QuizQuestionPublic,
)
from core.services import find_by_id, log_event, mastery_item, notion_names, now, recompute_mastery

router = APIRouter(tags=["Quiz et tentatives"])


def to_public(quiz: dict, quiz_id: str) -> QuizPublic:
    """Retire correct_index, explanation et source : renvoyés seulement avec la correction."""
    return QuizPublic(
        quiz_id=quiz_id,
        notion_id=quiz["notion_id"],
        difficulty=quiz["difficulty"],
        questions=[QuizQuestionPublic(question=q["question"], options=q["options"]) for q in quiz["questions"]],
    )


@router.post("/quizzes/generate", response_model=QuizPublic, summary="Générer un quiz sur une notion")
def generate_quiz(body: GenerateQuizRequest, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    if db.get(Notion, body.notion_id) is None:
        raise AppError(404, "notion_not_found", "Notion introuvable")
    quiz = ai_client.generate_quiz(body.notion_id, body.n_questions, body.difficulty)
    try:
        public = to_public(quiz, str(quiz["quiz_id"]))
    except (KeyError, ValueError):
        raise AppError(502, "generation_failed", "Quiz invalide renvoyé par l'ai-service")
    log_event(get_mongo(), user.id, "quiz_started", {"notion_id": body.notion_id, "quiz_id": public.quiz_id})
    return public


@router.get("/quizzes/{quiz_id}", response_model=QuizPublic, summary="Récupérer un quiz existant (sans les réponses)")
def get_quiz(quiz_id: str, _: User = Depends(get_current_user)):
    quiz = find_by_id(get_mongo().quizzes, quiz_id)
    if quiz is None:
        raise AppError(404, "quiz_not_found", "Quiz introuvable")
    return to_public(quiz, str(quiz["_id"]))


@router.post("/attempts", status_code=201, response_model=AttemptResult, summary="Envoyer les réponses d'un quiz et obtenir la correction")
def submit_attempt(body: AttemptSubmit, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    mongo = get_mongo()
    quiz = find_by_id(mongo.quizzes, body.quiz_id)
    if quiz is None:
        raise AppError(404, "quiz_not_found", "Quiz introuvable")

    questions = quiz["questions"]
    chosen = {a.question_index: a.chosen_index for a in body.answers}
    if len(chosen) != len(body.answers) or set(chosen) != set(range(len(questions))):
        raise AppError(422, "invalid_answers", f"Il faut exactement une réponse pour chacune des {len(questions)} questions")

    notion_id = quiz["notion_id"]
    corrections, stored_answers = [], []
    for i, q in enumerate(questions):
        is_correct = chosen[i] == q["correct_index"]
        stored_answers.append({"question_index": i, "chosen_index": chosen[i], "correct": is_correct})
        corrections.append(
            CorrectionItem(
                question_index=i,
                chosen_index=chosen[i],
                correct_index=q["correct_index"],
                correct=is_correct,
                explanation=q["explanation"],
                source=q["source"],
            )
        )
    score = round(sum(a["correct"] for a in stored_answers) / len(questions), 4)

    is_placement = mongo.attempts.count_documents({"user_id": user.id, "notion_id": notion_id}, limit=1) == 0
    inserted = mongo.attempts.insert_one(
        {
            "user_id": user.id,
            "quiz_id": str(quiz["_id"]),
            "notion_id": notion_id,
            "is_placement": is_placement,
            "answers": stored_answers,
            "score": score,
            "created_at": now(),
        }
    )
    mastery_row = recompute_mastery(db, mongo, user.id, notion_id)
    log_event(mongo, user.id, "quiz_completed", {"notion_id": notion_id, "score": score, "is_placement": is_placement})

    return AttemptResult(
        attempt_id=str(inserted.inserted_id),
        score=score,
        is_placement=is_placement,
        correction=corrections,
        mastery=mastery_item(mastery_row, notion_names(db)),
    )


@router.get("/attempts", response_model=list[AttemptSummary], summary="Historique des tentatives de l'utilisateur connecté")
def list_attempts(notion_id: Optional[int] = None, user: User = Depends(get_current_user)):
    query = {"user_id": user.id}
    if notion_id is not None:
        query["notion_id"] = notion_id
    return [
        AttemptSummary(
            attempt_id=str(a["_id"]),
            quiz_id=a.get("quiz_id"),
            notion_id=a["notion_id"],
            score=a["score"],
            is_placement=a.get("is_placement"),
            created_at=a["created_at"],
        )
        for a in get_mongo().attempts.find(query).sort("created_at", -1)
    ]
