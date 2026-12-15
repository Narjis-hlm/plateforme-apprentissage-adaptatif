"""Schémas Pydantic alignés sur docs/openapi-ai-service.yaml."""
from typing import Literal, Optional

from pydantic import BaseModel, Field

Level = Literal["gap", "in_progress", "mastered"]
Difficulty = Literal["easy", "medium", "hard"]


class Source(BaseModel):
    document: str
    page: int = Field(ge=1)


class IngestResult(BaseModel):
    document_id: int
    status: Literal["indexed", "error"]
    chunks_count: int
    pages_count: Optional[int] = None


class GenerateQuizRequest(BaseModel):
    notion_id: int
    n_questions: int = Field(default=10, ge=1, le=20)
    difficulty: Difficulty = "medium"


class QuizQuestion(BaseModel):
    question: str
    options: list[str] = Field(min_length=4, max_length=4)
    correct_index: int = Field(ge=0, le=3)
    explanation: str
    source: Source


class Quiz(BaseModel):
    quiz_id: str
    notion_id: int
    difficulty: Difficulty
    questions: list[QuizQuestion] = Field(min_length=1)


class GenerateFicheRequest(BaseModel):
    notion_id: int
    type: Literal["fiche", "resume"] = "fiche"


class FicheContent(BaseModel):
    definitions: list[str] = []
    key_points: list[str] = []
    common_mistakes: list[str] = []
    summary: Optional[str] = None


class Fiche(BaseModel):
    fiche_id: str
    notion_id: int
    type: Literal["fiche", "resume"]
    content: FicheContent
    sources: list[Source] = Field(min_length=1)


class Resource(BaseModel):
    resource_id: int
    notion_id: Optional[int] = None
    title: str
    url: Optional[str] = None
    description: Optional[str] = None
    level: Optional[Level] = None
    source_type: Literal["course_extract", "admin_reference"]
    score: float
