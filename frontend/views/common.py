"""Pages communes aux trois rôles."""
import streamlit as st

import api
import ui


def profil():
    user = api.get("/users/me")
    is_teacher = user["role"] == "teacher"
    st.title("Mon profil")
    st.write(f"**E-mail :** {user['email']}")
    st.write(f"**Rôle :** {ui.ROLE_LABELS.get(user['role'], user['role'])}")

    # Formulaire sans champ « mot de passe » : sinon le navigateur le prend pour un formulaire de connexion
    # et propose « Gérer les mots de passe » sous les champs de texte.
    with st.form("profil_form"):
        name = st.text_input("Nom complet", value=user.get("full_name") or "", autocomplete="off")
        module = ""
        if is_teacher:
            module = st.text_input("Module ou matière enseigné(e)", value=user.get("teaching_module") or "",
                                   max_chars=200, placeholder="Réseaux, Bases de données…", autocomplete="off")
        saved = st.form_submit_button("Enregistrer", type="primary")
    if saved:
        body = {"full_name": name}
        if is_teacher:
            body["teaching_module"] = module.strip()
        st.session_state["user"] = api.put("/users/me", json=body)
        ui.flash("Profil mis à jour.")
        st.rerun()

    st.subheader("Changer mon mot de passe")
    with st.form("password_form", clear_on_submit=True):
        password = st.text_input("Nouveau mot de passe (8 caractères minimum)", type="password")
        confirm = st.text_input("Confirmer le nouveau mot de passe", type="password")
        changed = st.form_submit_button("Changer le mot de passe")
    if changed:
        if len(password) < 8:
            st.warning("Le mot de passe doit contenir au moins 8 caractères.")
        elif password != confirm:
            st.warning("Les deux mots de passe ne sont pas identiques.")
        else:
            api.put("/users/me", json={"password": password})
            st.success("Mot de passe modifié.")
