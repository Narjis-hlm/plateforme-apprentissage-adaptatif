"""Pages de l’apprenant : parcours, quiz, fiches, recommandations, tableau de bord."""
import time

import pandas as pd
import streamlit as st

import api
import ui


def _go(page_key: str) -> None:
    st.switch_page(st.session_state["_pages"][page_key])


# --------------------------------------------------------------------------- parcours
def parcours():
    st.title("Mon parcours")
    step = api.get("/path/next")
    mastery = api.get("/mastery")

    st.subheader("Prochaine étape conseillée")
    if step is None:
        if mastery:
            st.success("Bravo : toutes les notions disponibles sont maîtrisées !")
        else:
            st.info("Aucune notion n’est disponible pour le moment. Demandez à votre enseignant de déposer un cours.")
    else:
        with st.container(border=True):
            st.markdown(f"### {step['notion_name']}")
            st.write(step["reason"])
            if step["activity"] == "fiche":
                st.write("Activité conseillée : **lire la fiche de révision**.")
                if st.button("Ouvrir la fiche", type="primary"):
                    st.session_state.update(target_notion=step["notion_id"], auto_fiche=True)
                    _go("fiches")
            else:
                level = ui.DIFFICULTY_LABELS.get(step.get("difficulty") or "medium", "Moyenne")
                st.write(f"Activité conseillée : **passer un quiz** (difficulté : {level.lower()}).")
                if st.button("Passer le quiz", type="primary"):
                    st.session_state.update(target_notion=step["notion_id"], target_difficulty=step.get("difficulty") or "medium")
                    _go("quiz")

    st.subheader("Ma maîtrise par notion")
    if not mastery:
        st.caption("Vous n’avez pas encore passé de quiz. Le premier quiz sur une notion sert de test de positionnement.")
    for m in mastery:
        left, right = st.columns([4, 1])
        left.progress(m["score"], text=f"{m['notion_name']} : {ui.percent(m['score'])}")
        right.write(ui.LEVEL_LABELS[m["level"]])


# --------------------------------------------------------------------------- quiz
def _show_result(quiz: dict, result: dict) -> None:
    mastery = result["mastery"]
    ok_count = sum(c["correct"] for c in result["correction"])
    c1, c2, c3 = st.columns(3)
    c1.metric("Score", ui.percent(result["score"]))
    c2.metric("Bonnes réponses", f"{ok_count} / {len(result['correction'])}")
    c3.metric("Niveau sur la notion", ui.LEVEL_LABELS[mastery["level"]])
    if result["is_placement"]:
        st.info("C’était votre test de positionnement sur cette notion.")
    st.progress(mastery["score"], text=f"Maîtrise de « {mastery['notion_name']} » : {ui.percent(mastery['score'])}")

    st.subheader("Correction")
    for corr in result["correction"]:
        i = corr["question_index"]
        q = quiz["questions"][i]
        with st.expander(f"{'✅' if corr['correct'] else '❌'} Question {i + 1} : {q['question']}", expanded=not corr["correct"]):
            st.write(f"Votre réponse : {q['options'][corr['chosen_index']]}")
            if not corr["correct"]:
                st.write(f"Bonne réponse : **{q['options'][corr['correct_index']]}**")
            st.write(f"Explication : {corr['explanation']}")
            st.caption(f"Source : {corr['source']['document']}, page {corr['source']['page']}")

    b1, b2 = st.columns(2)
    if b1.button("Nouveau quiz"):
        st.session_state.pop("quiz", None)
        st.session_state.pop("quiz_result", None)
        st.rerun()
    if b2.button("Voir mon parcours"):
        _go("parcours")


def quiz():
    st.title("Passer un quiz")
    notions = ui.notion_choices()
    if not notions:
        st.info("Aucune notion n’est disponible pour le moment. Demandez à votre enseignant de déposer un cours.")
        return

    target = st.session_state.pop("target_notion", None)
    if target in notions:
        st.session_state["quiz_notion"] = target
    difficulty = st.session_state.pop("target_difficulty", None)
    if difficulty in ui.DIFFICULTY_LABELS:
        st.session_state["quiz_difficulty"] = difficulty

    c1, c2, c3 = st.columns([3, 1, 1])
    notion_id = c1.selectbox("Notion", list(notions), format_func=notions.get, key="quiz_notion")
    difficulty = c2.selectbox("Difficulté", list(ui.DIFFICULTY_LABELS), index=1,
                              format_func=ui.DIFFICULTY_LABELS.get, key="quiz_difficulty")
    n_questions = c3.slider("Questions", 1, 20, 10, key="quiz_n")

    if st.button("Générer le quiz", type="primary"):
        with st.spinner("Génération du quiz en cours (jusqu’à 30 secondes)…"):
            started = time.perf_counter()
            generated = api.post("/quizzes/generate", timeout=180,
                                 json={"notion_id": notion_id, "n_questions": n_questions, "difficulty": difficulty})
        st.session_state.update(quiz=generated, quiz_result=None, quiz_seconds=time.perf_counter() - started)

    current, result = st.session_state.get("quiz"), st.session_state.get("quiz_result")
    if not current:
        return
    if result:
        _show_result(current, result)
        return

    n = len(current["questions"])
    st.caption(f"Quiz généré en {st.session_state.get('quiz_seconds', 0):.0f} s · {n} question{'s' if n > 1 else ''}"
               + (f" (vous en aviez demandé {n_questions})" if n != n_questions else ""))
    with st.form("quiz_form"):
        choices = []
        for i, q in enumerate(current["questions"]):
            choices.append(st.radio(f"**{i + 1}. {q['question']}**", list(range(len(q["options"]))),
                                    format_func=lambda j, q=q: q["options"][j], index=None,
                                    key=f"{current['quiz_id']}_{i}"))
        submitted = st.form_submit_button("Envoyer mes réponses", type="primary")
    if submitted:
        if any(c is None for c in choices):
            st.warning("Répondez à toutes les questions avant d’envoyer.")
        else:
            answers = [{"question_index": i, "chosen_index": c} for i, c in enumerate(choices)]
            st.session_state["quiz_result"] = api.post("/attempts", json={"quiz_id": current["quiz_id"], "answers": answers})
            st.rerun()


# --------------------------------------------------------------------------- fiches
def _show_fiche(fiche: dict, title: str) -> None:
    content = fiche["content"]
    st.subheader(f"{'Fiche de révision' if fiche['type'] == 'fiche' else 'Résumé'} : {title}")
    if content.get("summary"):
        st.write(content["summary"])
    for label, key in (("Définitions", "definitions"), ("Points clés", "key_points"), ("Erreurs fréquentes", "common_mistakes")):
        if content.get(key):
            st.markdown(f"**{label}**")
            st.markdown("\n".join(f"- {item}" for item in content[key]))
    st.caption("Sources : " + " ; ".join(f"{s['document']}, page {s['page']}" for s in fiche["sources"]))


def fiches():
    st.title("Fiches de révision")
    notions = ui.notion_choices()
    if not notions:
        st.info("Aucune notion n’est disponible pour le moment. Demandez à votre enseignant de déposer un cours.")
        return

    target = st.session_state.pop("target_notion", None)
    if target in notions:
        st.session_state["fiche_notion"] = target
    auto = st.session_state.pop("auto_fiche", False)

    c1, c2 = st.columns([3, 2])
    notion_id = c1.selectbox("Notion", list(notions), format_func=notions.get, key="fiche_notion")
    kind = c2.radio("Type de contenu", ["fiche", "resume"], horizontal=True, key="fiche_type",
                    format_func={"fiche": "Fiche de révision", "resume": "Résumé"}.get)

    if st.button("Générer", type="primary") or auto:
        with st.spinner("Génération en cours…"):
            st.session_state["fiche"] = api.post("/fiches/generate", timeout=180, json={"notion_id": notion_id, "type": kind})

    fiche = st.session_state.get("fiche")
    if fiche:
        _show_fiche(fiche, notions.get(fiche["notion_id"], ""))


# --------------------------------------------------------------------------- recommandations
def recommandations():
    st.title("Ressources recommandées")
    groups = api.get("/recommendations")
    if not groups:
        st.info("Aucune lacune détectée pour le moment. Si une notion passe en « lacune » après un quiz, "
                "des ressources à relire seront proposées ici.")
        return
    kinds = {"course_extract": "Extrait du cours", "admin_reference": "Référence de l’enseignant"}
    for group in groups:
        st.subheader(group["notion_name"])
        if not group["resources"]:
            st.caption("Aucune ressource trouvée pour cette notion.")
        for r in group["resources"]:
            with st.container(border=True):
                title = f"[{r['title']}]({r['url']})" if r.get("url") else r["title"]
                st.markdown(f"**{title}**  \n{kinds.get(r['source_type'], '')} · pertinence {ui.percent(r['score'])}")
                if r.get("description"):
                    st.caption(r["description"])


# --------------------------------------------------------------------------- tableau de bord
def dashboard():
    st.title("Tableau de bord")
    data = api.get("/dashboard")
    mastery, history = data["mastery"], data["history"]
    if not history:
        st.info("Passez un premier quiz pour voir apparaître votre progression.")
        return

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Notions travaillées", len(mastery))
    c2.metric("Notions maîtrisées", sum(m["level"] == "mastered" for m in mastery))
    c3.metric("Quiz passés", len(history))
    c4.metric("Score moyen", ui.percent(sum(h["score"] for h in history) / len(history)))

    names = {m["notion_id"]: m["notion_name"] for m in mastery}
    st.subheader("Maîtrise par notion")
    st.bar_chart(pd.DataFrame({"Notion": [m["notion_name"] for m in mastery],
                               "Maîtrise (%)": [round(m["score"] * 100) for m in mastery]}).set_index("Notion"))

    st.subheader("Évolution dans le temps")
    evo = pd.DataFrame(data["evolution"])
    if not evo.empty:
        evo["date"] = pd.to_datetime(evo["date"])
        evo["Score moyen (%)"] = (evo["average_score"] * 100).round()
        st.line_chart(evo.set_index("date")[["Score moyen (%)"]])

    st.subheader("Notions à retravailler")
    if not data["to_review"]:
        st.success("Aucune : toutes vos notions sont maîtrisées.")
    for m in data["to_review"]:
        left, right = st.columns([4, 1])
        left.progress(m["score"], text=f"{m['notion_name']} : {ui.percent(m['score'])}")
        right.write(ui.LEVEL_LABELS[m["level"]])

    st.subheader("Historique des tentatives")
    rows = [{"Date": pd.to_datetime(h["created_at"]).strftime("%d/%m/%Y %H:%M"),
             "Notion": names.get(h["notion_id"], h["notion_id"]),
             "Score (%)": round(h["score"] * 100),
             "Type": "Positionnement" if h.get("is_placement") else "Quiz"} for h in history]
    st.dataframe(pd.DataFrame(rows), hide_index=True)
