"""Pages de l’administrateur : gestion des comptes."""
import pandas as pd
import streamlit as st

import api
import ui

ROLES = list(ui.ROLE_LABELS)


def utilisateurs():
    st.title("Gestion des utilisateurs")
    users = api.get("/admin/users")
    for col, role in zip(st.columns(len(ROLES)), ROLES):
        col.metric(f"{ui.ROLE_LABELS[role]}s", sum(u["role"] == role for u in users))
    tab_list, tab_new, tab_edit = st.tabs(["Comptes", "Ajouter", "Modifier / supprimer"])

    with tab_list:
        search = st.text_input("Rechercher (nom ou e-mail)").strip().lower()
        wanted = st.selectbox("Rôle", [None, *ROLES], format_func=lambda r: ui.ROLE_LABELS.get(r, "Tous"))
        rows = [{"Nom": u["full_name"] or "", "E-mail": u["email"], "Rôle": ui.ROLE_LABELS[u["role"]],
                 "Module": u["teaching_module"] or "", "Actif": u["is_active"]}
                for u in users
                if (wanted is None or u["role"] == wanted)
                and search in f"{u['full_name'] or ''} {u['email']}".lower()]
        st.dataframe(pd.DataFrame(rows), hide_index=True)

    with tab_new:
        with st.form("new_user", clear_on_submit=False):
            name = st.text_input("Nom complet")
            email = st.text_input("E-mail")
            password = st.text_input("Mot de passe provisoire (8 caractères minimum)", type="password")
            role = st.selectbox("Rôle", ROLES, format_func=ui.ROLE_LABELS.get)
            module = st.text_input("Module enseigné (enseignants uniquement)", max_chars=200)
            if st.form_submit_button("Créer le compte", type="primary"):
                api.post("/admin/users", json={"full_name": name.strip() or None, "email": email.strip(),
                                               "password": password, "role": role,
                                               "teaching_module": module.strip() or None})
                ui.flash(f"Compte {email} créé.")
                st.rerun()

    with tab_edit:
        by_id = {u["id"]: u for u in users}
        uid = st.selectbox("Compte", list(by_id),
                           format_func=lambda i: f"{by_id[i]['full_name'] or '—'} ({by_id[i]['email']})")
        u = by_id[uid]
        is_self = uid == st.session_state["user"]["id"]
        with st.form(f"edit_{uid}"):
            name = st.text_input("Nom complet", value=u["full_name"] or "")
            email = st.text_input("E-mail", value=u["email"])
            role = st.selectbox("Rôle", ROLES, index=ROLES.index(u["role"]),
                                format_func=ui.ROLE_LABELS.get, disabled=is_self)
            module = st.text_input("Module enseigné", value=u["teaching_module"] or "", max_chars=200)
            active = st.checkbox("Compte actif", value=u["is_active"], disabled=is_self)
            password = st.text_input("Nouveau mot de passe (vide = inchangé)", type="password")
            if st.form_submit_button("Enregistrer", type="primary"):
                body = {"full_name": name, "email": email.strip(), "role": role,
                        "teaching_module": module, "is_active": active}
                if password:
                    body["password"] = password
                api.put(f"/admin/users/{uid}", json=body)
                if is_self:
                    st.session_state["user"] = api.get("/users/me")
                ui.flash("Compte mis à jour.")
                st.rerun()

        if not is_self:
            st.warning("La suppression est définitive : progression et résultats de quiz seront effacés.")
            if st.checkbox("Je confirme la suppression", key=f"confirm_{uid}"):
                if st.button("Supprimer le compte", key=f"delete_{uid}"):
                    api.delete(f"/admin/users/{uid}")
                    ui.flash(f"Compte {u['email']} supprimé.")
                    st.rerun()
