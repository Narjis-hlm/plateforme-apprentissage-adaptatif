"""Tests unitaires : calcul de maîtrise et choix de la notion prioritaire (profils simulés)."""
from core.mastery_logic import choose_next_step, compute_score, level_for


def test_score_aucune_tentative():
    assert compute_score([]) == 0.0


def test_score_une_tentative():
    assert compute_score([0.6]) == 0.6


def test_score_favorise_les_tentatives_recentes():
    progression = compute_score([1.0, 0.0])
    regression = compute_score([0.0, 1.0])
    assert progression > 0.5 > regression


def test_niveaux_et_seuils():
    assert level_for(0.49, 0.5, 0.8) == "gap"
    assert level_for(0.5, 0.5, 0.8) == "in_progress"
    assert level_for(0.79, 0.5, 0.8) == "in_progress"
    assert level_for(0.8, 0.5, 0.8) == "mastered"


NOTIONS = [1, 2, 3, 4]
PREREQS = {1: [], 2: [1], 3: [1], 4: [2, 3]}


def m(score, level):
    return {"score": score, "level": level}


def test_profil_debutant_commence_par_la_premiere_notion():
    step = choose_next_step(NOTIONS, PREREQS, {}, set())
    assert (step["notion_id"], step["activity"], step["difficulty"]) == (1, "quiz", "medium")


def test_profil_prerequis_acquis_notion_la_plus_faible():
    mastery = {1: m(0.9, "mastered"), 2: m(0.6, "in_progress"), 3: m(0.2, "gap")}
    step = choose_next_step(NOTIONS, PREREQS, mastery, set())
    assert step["notion_id"] == 3 and step["activity"] == "fiche"


def test_apres_la_fiche_quiz_de_difficulte_ajustee():
    mastery = {1: m(0.9, "mastered"), 2: m(0.6, "in_progress"), 3: m(0.2, "gap")}
    step = choose_next_step(NOTIONS, PREREQS, mastery, {3})
    assert (step["notion_id"], step["activity"], step["difficulty"]) == (3, "quiz", "easy")


def test_notion_a_prerequis_non_acquis_est_ignoree():
    mastery = {1: m(0.3, "gap")}
    assert choose_next_step(NOTIONS, PREREQS, mastery, set())["notion_id"] == 1


def test_notion_maitrisee_est_depassee():
    mastery = {1: m(0.95, "mastered"), 2: m(0.9, "mastered"), 3: m(0.85, "mastered")}
    assert choose_next_step(NOTIONS, PREREQS, mastery, set())["notion_id"] == 4


def test_tout_maitrise_retourne_none():
    mastery = {n: m(0.9, "mastered") for n in NOTIONS}
    assert choose_next_step(NOTIONS, PREREQS, mastery, set()) is None
