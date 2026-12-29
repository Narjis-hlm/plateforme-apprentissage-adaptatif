"""Point d’entrée du frontend Streamlit : connexion, puis navigation selon le rôle."""
import streamlit as st

import api
import ui
from views import admin, common, learner, teacher

st.set_page_config(page_title="Plateforme d’apprentissage adaptatif", page_icon="🎓", layout="wide")


def logout() -> None:
    for key in list(st.session_state.keys()):
        del st.session_state[key]


def do_login(email: str, password: str) -> None:
    try:
        token = api.post("/auth/login", auth=False, json={"email": email.strip(), "password": password})["access_token"]
        st.session_state["token"] = token
        st.session_state["user"] = api.get("/users/me")
    except api.ApiError as exc:
        st.session_state.pop("token", None)
        st.error(exc.message)
        return
    st.rerun()


def login_screen() -> None:
    st.title("🎓 Plateforme d’apprentissage adaptatif")
    st.caption("Révisez vos cours avec des quiz et des fiches générés à partir de vos supports, et suivez votre progression.")
    tab_in, tab_up = st.tabs(["Se connecter", "Créer un compte étudiant"])
    with tab_in:
        with st.form("login_form"):
            email = st.text_input("E-mail", key="login_email")
            password = st.text_input("Mot de passe", type="password", key="login_password")
            submitted = st.form_submit_button("Se connecter", type="primary")
        if submitted:
            do_login(email, password)
    with tab_up:
        with st.form("register_form"):
            full_name = st.text_input("Nom complet", key="register_name")
            email = st.text_input("E-mail", key="register_email")
            password = st.text_input("Mot de passe (8 caractères minimum)", type="password", key="register_password")
            confirm = st.text_input("Confirmer le mot de passe", type="password", key="register_confirm")
            submitted = st.form_submit_button("Créer mon compte", type="primary")
        if submitted:
            if len(password) < 8:
                st.warning("Le mot de passe doit contenir au moins 8 caractères.")
            elif password != confirm:
                st.warning("Les deux mots de passe ne sont pas identiques.")
            else:
                try:
                    api.post("/auth/register", auth=False, json={"email": email.strip(), "password": password,
                                                                 "full_name": full_name.strip() or None})
                except api.ApiError as exc:
                    st.error(exc.message)
                else:
                    do_login(email, password)


if "token" not in st.session_state:
    login_screen()
    st.stop()

user = st.session_state["user"]
if user["role"] == "admin":
    pages = [
        st.Page(admin.utilisateurs, title="Utilisateurs", icon="👥", url_path="utilisateurs", default=True),
        st.Page(common.profil, title="Mon profil", icon="👤", url_path="profil"),
    ]
elif user["role"] == "teacher":
    pages = [
        st.Page(teacher.catalogue, title="Modules et notions", icon="🗂️", url_path="catalogue", default=True),
        st.Page(teacher.documents, title="Documents", icon="📄", url_path="documents"),
        st.Page(common.profil, title="Mon profil", icon="👤", url_path="profil"),
    ]
else:
    learner_pages = {
        "parcours": st.Page(learner.parcours, title="Mon parcours", icon="🧭", url_path="parcours", default=True),
        "quiz": st.Page(learner.quiz, title="Passer un quiz", icon="📝", url_path="quiz"),
        "fiches": st.Page(learner.fiches, title="Fiches de révision", icon="📚", url_path="fiches"),
        "reco": st.Page(learner.recommandations, title="Ressources", icon="🔎", url_path="ressources"),
        "dashboard": st.Page(learner.dashboard, title="Tableau de bord", icon="📊", url_path="tableau-de-bord"),
        "profil": st.Page(common.profil, title="Mon profil", icon="👤", url_path="profil"),
    }
    st.session_state["_pages"] = learner_pages
    pages = list(learner_pages.values())

navigation = st.navigation(pages)
with st.sidebar:
    st.caption(f"{user.get('full_name') or user['email']} · {ui.ROLE_LABELS.get(user['role'], user['role'])}")
    if user.get("teaching_module"):
        st.caption(f"Module : {user['teaching_module']}")
    st.button("Se déconnecter", on_click=logout)

if message := st.session_state.pop("flash", None):
    st.toast(message)

try:
    navigation.run()
except api.ApiError as exc:
    if exc.code == "session_expired":
        logout()
        st.rerun()
    st.error(exc.message)
