"""Utilitaires d’affichage partagés par les pages."""
import streamlit as st

import api

LEVEL_LABELS = {"gap": "🔴 Lacune", "in_progress": "🟠 En cours", "mastered": "🟢 Maîtrisé"}
DIFFICULTY_LABELS = {"easy": "Facile", "medium": "Moyenne", "hard": "Difficile"}
ROLE_LABELS = {"learner": "Étudiant", "teacher": "Enseignant", "admin": "Administrateur"}
STATUS_LABELS = {"indexed": "✅ Indexé", "error": "❌ Erreur", "pending": "⏳ En attente"}


def flash(message: str) -> None:
    """Message affiché (en notification) au prochain rechargement de la page."""
    st.session_state["flash"] = message


def percent(score: float) -> str:
    return f"{round(score * 100)} %"


def module_names() -> dict[int, str]:
    return {m["id"]: m["name"] for m in api.get("/modules")}


def notion_choices() -> dict[int, str]:
    """{id de la notion: « Module · Notion »}."""
    modules = module_names()
    return {n["id"]: f"{modules.get(n['module_id'], '?')} · {n['name']}" for n in api.get("/notions")}
