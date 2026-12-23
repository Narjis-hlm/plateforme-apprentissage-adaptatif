"""Pages de l’administrateur (enseignant) : modules, notions et documents."""
import pandas as pd
import streamlit as st

import api
import ui


def catalogue():
    st.title("Modules et notions")
    modules = api.get("/modules")
    notions = api.get("/notions")
    names = {m["id"]: m["name"] for m in modules}
    notion_names = {n["id"]: n["name"] for n in notions}
    tab_modules, tab_notions = st.tabs(["Modules", "Notions"])

    with tab_modules:
        with st.form("module_form", clear_on_submit=True):
            name = st.text_input("Nom du module", placeholder="Réseaux")
            description = st.text_area("Description (facultative)")
            created = st.form_submit_button("Créer le module", type="primary")
        if created:
            if not name.strip():
                st.warning("Indiquez un nom de module.")
            else:
                api.post("/modules", json={"name": name.strip(), "description": description.strip() or None})
                ui.flash(f"Module « {name.strip()} » créé.")
                st.rerun()
        if modules:
            st.dataframe(pd.DataFrame(modules).rename(columns={"id": "ID", "name": "Nom", "description": "Description"}),
                         hide_index=True)
        else:
            st.info("Aucun module pour le moment.")

    with tab_notions:
        if not modules:
            st.info("Créez d’abord un module.")
        else:
            with st.form("notion_form", clear_on_submit=True):
                module_id = st.selectbox("Module", list(names), format_func=names.get)
                name = st.text_input("Nom de la notion", placeholder="Protocole TCP")
                description = st.text_area(
                    "Description",
                    help="Elle sert à retrouver les bons passages du cours : soyez précis (mots-clés, vocabulaire du cours).",
                    placeholder="Protocole de transport orienté connexion, handshake en trois étapes, fiabilité…")
                prereqs = st.multiselect("Prérequis (notions à maîtriser avant celle-ci)", list(notion_names),
                                         format_func=lambda i: f"{names.get(next(n['module_id'] for n in notions if n['id'] == i))} · {notion_names[i]}")
                created = st.form_submit_button("Créer la notion", type="primary")
            if created:
                if not name.strip():
                    st.warning("Indiquez un nom de notion.")
                else:
                    api.post("/notions", json={"module_id": module_id, "name": name.strip(),
                                               "description": description.strip() or None, "prerequisite_ids": prereqs})
                    ui.flash(f"Notion « {name.strip()} » créée.")
                    st.rerun()
        if notions:
            st.dataframe(pd.DataFrame([{"ID": n["id"], "Module": names.get(n["module_id"], "?"), "Notion": n["name"],
                                        "Description": n.get("description") or "",
                                        "Prérequis": ", ".join(notion_names.get(p, str(p)) for p in n["prerequisite_ids"])}
                                       for n in notions]), hide_index=True)


def documents():
    st.title("Documents de cours")
    modules = ui.module_names()
    if not modules:
        st.info("Créez d’abord un module dans « Modules et notions ».")
        return

    with st.form("upload_form"):
        module_id = st.selectbox("Module", list(modules), format_func=modules.get)
        file = st.file_uploader("PDF du cours (avec du texte, pas un scan)", type=["pdf"])
        sent = st.form_submit_button("Déposer et indexer", type="primary")
    if sent:
        if file is None:
            st.warning("Choisissez un fichier PDF.")
        else:
            with st.spinner("Indexation en cours : cela peut prendre une à deux minutes pour un long cours…"):
                doc = api.post("/documents", timeout=300, files={"file": (file.name, file.getvalue(), "application/pdf")},
                               data={"module_id": module_id})
            if doc["status"] == "indexed":
                ui.flash(f"« {doc['filename']} » est indexé.")
                st.rerun()
            st.error("Le document est enregistré mais son indexation a échoué (PDF scanné, trop long ou service IA indisponible). "
                     "Supprimez-le puis réessayez.")

    st.subheader("Documents déposés")
    docs = api.get("/documents")
    if not docs:
        st.caption("Aucun document pour le moment.")
    for d in docs:
        c1, c2, c3, c4, c5 = st.columns([4, 2, 2, 1, 1])
        c1.write(d["filename"])
        c2.write(modules.get(d["module_id"], "?"))
        c3.write(ui.STATUS_LABELS.get(d["status"], d["status"]))
        if c4.button("Consulter", key=f"view_{d['id']}"):
            st.session_state["viewing_doc"] = d["id"]
        if c5.button("Supprimer", key=f"del_{d['id']}"):
            if st.session_state.get("viewing_doc") == d["id"]:
                st.session_state.pop("viewing_doc")
            api.delete(f"/documents/{d['id']}")
            ui.flash(f"« {d['filename']} » supprimé.")
            st.rerun()

    viewed = next((d for d in docs if d["id"] == st.session_state.get("viewing_doc")), None)
    if viewed:
        _viewer(viewed)


def _viewer(doc: dict) -> None:
    """Aperçu du PDF d’origine, avec téléchargement."""
    st.divider()
    title, close = st.columns([6, 1])
    title.subheader(f"Aperçu : {doc['filename']}")
    if close.button("Fermer", key="close_view"):
        st.session_state.pop("viewing_doc", None)
        st.rerun()
    try:
        pdf = api.get(f"/documents/{doc['id']}/file", raw=True, timeout=120)
    except api.ApiError as exc:
        if exc.status == 404:
            st.info(exc.message)
            return
        raise
    st.download_button("Télécharger le PDF", pdf, file_name=doc["filename"], mime="application/pdf")
    st.pdf(pdf, height=700)
