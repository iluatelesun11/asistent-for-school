import streamlit as st

import database
from auth import require_password
from researcher import show_researcher_page
from student import show_student_page
from teacher import show_teacher_page
from ui import load_styles, run_script

st.set_page_config(page_title="Adaptive Learning Assistant", page_icon="🎓")
load_styles()

try:
    database.create_tables()
except Exception as error:
    st.error("Не вдалося підключитися до бази даних: " + str(error))
    st.stop()

st.title("Adaptive Learning Assistant")

page = st.sidebar.radio("Режим роботи", ["Кабінет учня", "Кабінет учителя", "Кабінет дослідника"])

if page == "Кабінет учня":
    with st.container(key="student_page"):
        show_student_page()
elif page == "Кабінет учителя":
    if require_password("teacher", "Вхід для вчителя"):
        with st.container(key="teacher_page"):
            show_teacher_page()
    run_script("teacher")
else:
    if require_password("researcher", "Вхід для дослідника"):
        with st.container(key="researcher_page"):
            show_researcher_page()
    run_script("researcher")
