"""Schémas Pydantic alignés sur docs/openapi-core-service.yaml."""
from datetime import date, datetime
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field

Level = Literal["gap", "in_progress", "mastered"]
Difficulty = Literal["easy", "medium", "hard"]
Role = Literal["learner", "teacher", "admin"]


class Source(BaseModel):
    document: str
    page: int = Field(ge=1)


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=72)
    full_name: Optional[str] = None


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    email: str
    full_name: Optional[str] = None
    role: Role
    teaching_module: Optional[str] = None


class UserUpdate(BaseModel):
    full_name: Optional[str] = None
    password: Optional[str] = Field(default=None, min_length=8, max_length=72)
    teaching_module: Optional[str] = Field(default=None, max_length=200)

class AdminUserOut(UserOut):
    is_active: bool
    created_at: Optional[datetime] = None


class AdminUserCreate(RegisterRequest):
    role: Role = "learner"
    teaching_module: Optional[str] = Field(default=None, max_length=200)


class AdminUserUpdate(UserUpdate):
    email: Optional[EmailStr] = None
    role: Optional[Role] = None
    is_active: Optional[bool] = None


class ModuleCreate(BaseModel):
    name: str
    description: Optional[str] = None


class ModuleOut(ModuleCreate):
    model_config = ConfigDict(from_attributes=True)
    id: int


class NotionCreate(BaseModel):
    module_id: int
    name: str
    description: Optional[str] = None
    prerequisite_ids: list[int] = []


class NotionOut(NotionCreate):
    id: int


class DocumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    module_id: int
    filename: str
    status: Literal["pending", "indexed", "error"]
    uploaded_at: Optional[datetime] = None


class GenerateQuizRequest(BaseModel):
    notion_id: int
    n_questions: int = Field(default=10, ge=1, le=20)
    difficulty: Difficulty = "medium"


class QuizQuestionPublic(BaseModel):
    question: str
    options: list[str] = Field(min_length=4, max_length=4)


class QuizPublic(BaseModel):
    quiz_id: str
    notion_id: int
    difficulty: Difficulty
    questions: list[QuizQuestionPublic]


class AnswerItem(BaseModel):
    question_index: int = Field(ge=0)
    chosen_index: int = Field(ge=0, le=3)


class AttemptSubmit(BaseModel):
    quiz_id: str
    answers: list[AnswerItem]


class CorrectionItem(BaseModel):
    question_index: int
    chosen_index: int
    correct_index: int
    correct: bool
    explanation: str
    source: Source


class MasteryItem(BaseModel):
    notion_id: int
    notion_name: Optional[str] = None
    score: float = Field(ge=0, le=1)
    level: Level
    updated_at: Optional[datetime] = None


class AttemptResult(BaseModel):
    attempt_id: str
    score: float = Field(ge=0, le=1)
    is_placement: bool
    correction: list[CorrectionItem]
    mastery: MasteryItem


class AttemptSummary(BaseModel):
    attempt_id: str
    quiz_id: Optional[str] = None
    notion_id: int
    score: float = Field(ge=0, le=1)
    is_placement: Optional[bool] = None
    created_at: datetime


class FicheRequest(BaseModel):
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


class NextStep(BaseModel):
    notion_id: int
    notion_name: Optional[str] = None
    activity: Literal["fiche", "quiz"]
    difficulty: Optional[Difficulty] = None
    reason: str


class Resource(BaseModel):
    resource_id: int
    notion_id: Optional[int] = None
    title: str
    url: Optional[str] = None
    description: Optional[str] = None
    level: Optional[Level] = None
    source_type: Literal["course_extract", "admin_reference"]
    score: float


class RecommendationGroup(BaseModel):
    notion_id: int
    notion_name: str
    resources: list[Resource]


class EvolutionPoint(BaseModel):
    date: date
    average_score: float


class Dashboard(BaseModel):
    mastery: list[MasteryItem]
    history: list[AttemptSummary]
    evolution: list[EvolutionPoint]
    to_review: list[MasteryItem]
