import hmac
import os
import time

import streamlit as st
from dotenv import load_dotenv

load_dotenv()

PASSWORD_VARIABLES = {
    "teacher": "TEACHER_PASSWORD",
    "researcher": "RESEARCHER_PASSWORD",
}


def is_password_correct(role, password):
    correct_password = os.getenv(PASSWORD_VARIABLES[role], "")
    if correct_password == "":
        return False
    return hmac.compare_digest(password.encode("utf-8"), correct_password.encode("utf-8"))


def logout(role):
    st.session_state.pop("logged_in_" + role, None)


def require_password(role, title):
    if st.session_state.get("logged_in_" + role):
        st.sidebar.button("Вийти з кабінету", on_click=logout, args=(role,))
        return True

    with st.container(key="login_card"):
        st.header(title)

        if os.getenv(PASSWORD_VARIABLES[role], "") == "":
            st.error("Пароль не налаштовано. Додайте " + PASSWORD_VARIABLES[role] +
                     " у файл .env і перезапустіть програму.")
            return False

        with st.form("login_" + role, border=False):
            password = st.text_input("Пароль", type="password")
            submitted = st.form_submit_button("Увійти", type="primary", width="stretch")

        if submitted:
            if is_password_correct(role, password):
                st.session_state["logged_in_" + role] = True
                st.rerun()
            time.sleep(1)
            st.error("Неправильний пароль.")

    return False
