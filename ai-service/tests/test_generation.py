"""Tests unitaires : validation du JSON, traçabilité, nouvelle tentative, découpage."""
import json
import random

from ai.generation import GenerationFailed, generate_fiche_content, generate_quiz_questions, parse_json, validate_questions
from ai.pdf_ingest import chunk_pages, chunk_text
import pytest

NOTION = {"id": 1, "module_id": 1, "name": "TCP", "description": "Protocole de transport"}
PASSAGES = [
    {"document": "reseaux.pdf", "page": 12, "content": "TCP est orienté connexion."},
    {"document": "reseaux.pdf", "page": 13, "content": "Le handshake TCP comporte trois étapes."},
]


def question(i=0, passage=0, correct=0):
    return {
        "question": f"Question numéro {i} ?",
        "options": [f"a{i}", f"b{i}", f"c{i}", f"d{i}"],
        "correct_index": correct,
        "explanation": "Parce que.",
        "passage": passage,
    }


def fake_llm(*responses):
    calls = iter(responses)
    return lambda prompt: next(calls)


def test_parse_json_avec_balises_markdown():
    assert parse_json('```json\n{"a": 1}\n```') == {"a": 1}


def test_quiz_valide_avec_source_deduite_du_passage():
    llm = fake_llm(json.dumps({"questions": [question(0, passage=1), question(1, passage=0)]}))
    result = generate_quiz_questions(llm, NOTION, PASSAGES, 2, "medium", rng=random.Random(1))
    assert result["retries"] == 0 and result["valid"] == 2
    assert [(q.source.document, q.source.page) for q in result["questions"]] == [("reseaux.pdf", 13), ("reseaux.pdf", 12)]


def test_melange_conserve_la_bonne_reponse():
    llm = fake_llm(json.dumps({"questions": [question(0, correct=2)]}))
    q = generate_quiz_questions(llm, NOTION, PASSAGES, 1, "easy", rng=random.Random(7))["questions"][0]
    assert q.options[q.correct_index] == "c0"


def test_nouvelle_tentative_apres_sortie_invalide():
    llm = fake_llm("ceci n'est pas du JSON", json.dumps({"questions": [question(0)]}))
    result = generate_quiz_questions(llm, NOTION, PASSAGES, 1, "medium")
    assert result["retries"] == 1 and result["valid"] == 1


def test_questions_invalides_rejetees():
    bad = [
        {**question(0), "options": ["x", "y", "z"]},      # 3 options
        {**question(1), "correct_index": 5},               # index hors bornes
        {**question(2), "passage": 9},                     # passage inexistant
        {**question(3), "options": ["a", "a", "b", "c"]},  # options en double
    ]
    valid, invalid = validate_questions(bad + [question(4)], PASSAGES)
    assert len(valid) == 1 and invalid == 4


def test_echec_apres_les_tentatives():
    llm = fake_llm("x", "y", "z")
    with pytest.raises(GenerationFailed) as exc:
        generate_quiz_questions(llm, NOTION, PASSAGES, 1, "medium", max_retries=2)
    assert exc.value.retries == 2


def test_fiche_avec_sources():
    data = {"definitions": ["d"], "key_points": ["k"], "common_mistakes": ["e"], "passages": [0, 1, 1]}
    result = generate_fiche_content(fake_llm(json.dumps(data)), NOTION, PASSAGES, "fiche")
    assert len(result["sources"]) == 2 and result["content"].definitions == ["d"]


def test_fiche_sans_passage_cite_refusee():
    data = {"definitions": ["d"], "key_points": ["k"], "passages": [7]}
    with pytest.raises(GenerationFailed):
        generate_fiche_content(fake_llm(*[json.dumps(data)] * 3), NOTION, PASSAGES, "fiche")


def test_resume():
    data = {"summary": "Un résumé.", "key_points": ["k"], "passages": [0]}
    result = generate_fiche_content(fake_llm(json.dumps(data)), NOTION, PASSAGES, "resume")
    assert result["content"].summary == "Un résumé."


def test_chunking_conserve_la_page_et_la_taille():
    text = "mot " * 600
    chunks = chunk_pages([(3, text)], size=500, overlap=50)
    assert len(chunks) > 1 and all(c["page"] == 3 and len(c["content"]) <= 500 for c in chunks)


def test_chunk_court():
    assert chunk_text("court texte", 1000, 100) == ["court texte"]
