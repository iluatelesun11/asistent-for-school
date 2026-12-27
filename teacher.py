import json
import random

import pandas as pd
import streamlit as st

import database
from algorithm import ERROR_CATEGORIES, get_weights, normalize_weights
from demo_tasks import add_demo_tasks
from llm import analyze_task

GRADES = ["5", "6", "7", "8", "9", "10", "11"]
DIFFICULTIES = ["легка", "середня", "складна"]
STATUS_LABELS = {"draft": "чернетка", "approved": "затверджено"}


def empty_draft():
    return {
        "criteria": [{"id": "C1", "description": "", "expected": "", "weight": 1.0}],
        "typical_errors": [],
        "alternative_answers": [],
        "hint_guidelines": [],
        "answer_restrictions": [],
    }


def clean_text(value):
    if value is None or pd.isna(value):
        return ""
    return str(value).strip()


def table_to_list(table, first_column):
    result = []
    for row in table.to_dict("records"):
        if clean_text(row[first_column]) == "":
            continue
        clean_row = {}
        for column in row:
            clean_row[column] = clean_text(row[column])
        result.append(clean_row)
    return result


def text_to_list(text):
    result = []
    for line in text.split("\n"):
        if line.strip() != "":
            result.append(line.strip())
    return result


CRITERIA_COLUMNS = {
    "id": st.column_config.TextColumn("№", width=50),
    "description": st.column_config.TextColumn("Критерій", width=300),
    "expected": st.column_config.TextColumn("Очікуваний результат", width=230),
    "weight": st.column_config.NumberColumn("Вага w", min_value=0.0, format="%.2f", width=60),
}
ERROR_COLUMNS = {
    "category": st.column_config.TextColumn("Категорія", width=90),
    "description": st.column_config.TextColumn("Опис помилки", width=550),
}


def criteria_table_rows(criteria):
    weights = get_weights(criteria)
    rows = []
    for number in range(len(criteria)):
        row = dict(criteria[number])
        row["weight"] = weights[number]
        rows.append(row)
    return rows


def prepare_criteria(rows):
    if len(rows) == 0:
        return rows, "Додайте хоча б один критерій."

    ids = []
    weights = []
    for row in rows:
        if row["id"] in ids:
            return rows, "Критерій " + row["id"] + " записано двічі. Позначення мають бути різними."
        ids.append(row["id"])

        if row["weight"] == "" or not float(row["weight"]) > 0:
            return rows, "Вкажіть вагу критерію " + row["id"] + " (число, більше за 0)."
        weights.append(float(row["weight"]))

    weights = normalize_weights(weights)
    for number in range(len(rows)):
        rows[number]["weight"] = weights[number]
    return rows, ""


def show_task_editor(task, prefix):
    if task is None:
        task = {}

    draft_key = prefix + "_draft"
    version_key = prefix + "_version"
    if draft_key not in st.session_state:
        if "criteria" in task:
            st.session_state[draft_key] = {
                "criteria": task["criteria"],
                "typical_errors": task["typical_errors"],
                "alternative_answers": task["alternative_answers"],
                "hint_guidelines": task["hint_guidelines"],
                "answer_restrictions": task["answer_restrictions"],
            }
        else:
            st.session_state[draft_key] = empty_draft()
        st.session_state[version_key] = 0

    draft = st.session_state[draft_key]
    version = str(st.session_state[version_key])

    grade = task.get("grade", "8")
    difficulty = task.get("difficulty", "середня")

    form_data = {
        "title": st.text_input("Назва завдання", task.get("title", ""), key=prefix + "_title"),
        "subject": st.text_input("Навчальна дисципліна", task.get("subject", ""), key=prefix + "_subject"),
        "grade": st.selectbox("Клас", GRADES, GRADES.index(grade), key=prefix + "_grade"),
        "topic": st.text_input("Навчальна тема", task.get("topic", ""), key=prefix + "_topic"),
        "difficulty": st.selectbox("Рівень складності", DIFFICULTIES, DIFFICULTIES.index(difficulty), key=prefix + "_difficulty"),
        "question": st.text_area("Умова завдання", task.get("question", ""), key=prefix + "_question"),
        "reference_answer": st.text_area("Еталонна відповідь", task.get("reference_answer", ""), key=prefix + "_reference"),
        "teacher_notes": st.text_area("Додаткові пояснення (необов'язково)", task.get("teacher_notes", ""), key=prefix + "_notes"),
    }

    analysis_done = False
    if st.button("Проаналізувати завдання за допомогою AI", key=prefix + "_ai"):
        if form_data["question"] == "" or form_data["reference_answer"] == "":
            st.warning("Спочатку заповніть умову та еталонну відповідь.")
        else:
            with st.spinner("Мовна модель аналізує завдання..."):
                try:
                    st.session_state[draft_key] = analyze_task(form_data)
                    st.session_state[version_key] += 1
                    analysis_done = True
                except Exception as error:
                    st.error("Не вдалося проаналізувати завдання. Створіть критерії вручну нижче.")
                    st.caption(str(error))
    if analysis_done:
        st.rerun()

    st.markdown("**Критерії правильності** (можна редагувати, додавати й видаляти рядки)")
    st.caption("Вага w — відносна важливість критерію, більша за 0. "
               "Сума ваг має дорівнювати 1; якщо ні, програма пропорційно перерахує їх під час збереження.")
    criteria_table = st.data_editor(
        pd.DataFrame(criteria_table_rows(draft["criteria"]), columns=["id", "description", "expected", "weight"]),
        num_rows="dynamic",
        column_config=CRITERIA_COLUMNS,
        key=prefix + "_criteria_" + version,
    )

    st.markdown("**Типові помилки** (категорії E1–E9)")
    errors_table = st.data_editor(
        pd.DataFrame(draft["typical_errors"], columns=["category", "description"]),
        num_rows="dynamic",
        column_config=ERROR_COLUMNS,
        key=prefix + "_errors_" + version,
    )

    alternative_text = st.text_area(
        "Альтернативні правильні відповіді (кожна з нового рядка)",
        "\n".join(draft["alternative_answers"]), key=prefix + "_alt_" + version,
    )
    guidelines_text = st.text_area(
        "Напрями підказок (кожен з нового рядка)",
        "\n".join(draft["hint_guidelines"]), key=prefix + "_guide_" + version,
    )
    restrictions_text = st.text_area(
        "Що не можна розкривати учневі (кожне з нового рядка)",
        "\n".join(draft["answer_restrictions"]), key=prefix + "_restr_" + version,
    )

    column1, column2 = st.columns(2)
    save_draft = column1.button("Зберегти чернетку", key=prefix + "_save")
    approve = column2.button("Затвердити завдання", key=prefix + "_approve")

    if save_draft or approve:
        new_task = form_data.copy()
        new_task["criteria"] = table_to_list(criteria_table, "id")
        new_task["typical_errors"] = table_to_list(errors_table, "category")
        new_task["alternative_answers"] = text_to_list(alternative_text)
        new_task["hint_guidelines"] = text_to_list(guidelines_text)
        new_task["answer_restrictions"] = text_to_list(restrictions_text)

        if approve:
            new_task["status"] = "approved"
        else:
            new_task["status"] = "draft"

        if new_task["title"] == "" or new_task["question"] == "" or new_task["reference_answer"] == "":
            st.error("Заповніть назву, умову та еталонну відповідь.")
            return
        new_task["criteria"], criteria_error = prepare_criteria(new_task["criteria"])
        if criteria_error != "":
            st.error(criteria_error)
            return

        if "id" in task:
            database.update_task(task["id"], new_task)
        else:
            database.add_task(new_task)
            st.session_state["new_task_counter"] += 1

        del st.session_state[draft_key]
        st.session_state["teacher_message"] = "Завдання збережено (" + STATUS_LABELS[new_task["status"]] + ")."
        st.rerun()


def show_task_details(task):
    st.write("**Предмет:**", task["subject"], " | **Клас:**", task["grade"],
             " | **Тема:**", task["topic"], " | **Складність:**", task["difficulty"])
    st.write("**Умова:**", task["question"])
    st.write("**Еталонна відповідь:**", task["reference_answer"])
    st.write("**Критерії:**")
    st.dataframe(
        pd.DataFrame(criteria_table_rows(task["criteria"])), hide_index=True,
        column_config=CRITERIA_COLUMNS,
    )
    st.write("**Типові помилки:**")
    st.dataframe(pd.DataFrame(task["typical_errors"]), hide_index=True, column_config=ERROR_COLUMNS)


def show_task_bank():
    tasks = database.get_all_tasks()

    if st.button("Додати демонстраційні завдання"):
        add_demo_tasks()
        st.rerun()

    if len(tasks) == 0:
        st.info("Завдань ще немає.")
        return

    subjects = []
    grades = []
    for task in tasks:
        if task["subject"] not in subjects:
            subjects.append(task["subject"])
        if task["grade"] not in grades:
            grades.append(task["grade"])

    column1, column2 = st.columns(2)
    subject_filter = column1.selectbox("Предмет", ["Усі"] + subjects)
    grade_filter = column2.selectbox("Клас", ["Усі"] + grades)

    filtered_tasks = []
    for task in tasks:
        if subject_filter != "Усі" and task["subject"] != subject_filter:
            continue
        if grade_filter != "Усі" and task["grade"] != grade_filter:
            continue
        filtered_tasks.append(task)

    rows = []
    for task in filtered_tasks:
        rows.append({
            "id": task["id"],
            "Назва": task["title"],
            "Предмет": task["subject"],
            "Клас": task["grade"],
            "Тема": task["topic"],
            "Статус": STATUS_LABELS[task["status"]],
        })
    st.dataframe(pd.DataFrame(rows), hide_index=True)

    if len(filtered_tasks) == 0:
        return

    task_names = []
    for task in filtered_tasks:
        task_names.append(str(task["id"]) + ". " + task["title"])

    selected_name = st.selectbox("Оберіть завдання", task_names)
    task = filtered_tasks[task_names.index(selected_name)]

    st.subheader(task["title"])
    show_task_details(task)

    if st.button("Створити копію завдання"):
        database.copy_task(task["id"])
        st.session_state["teacher_message"] = "Копію створено як чернетку."
        st.rerun()

    if database.is_task_used(task["id"]):
        st.info("Це завдання вже використовується в тестуванні. Щоб змінити його, створіть копію.")
    else:
        with st.expander("Редагувати завдання"):
            show_task_editor(task, "edit" + str(task["id"]))


def show_teacher_requests():
    st.caption("Тут з'являються учні, які натиснули «Покликати вчителя», а також завдання, "
               "у яких початковий алгоритм вичерпав підказки. Найновіші — зверху.")
    requests = database.get_teacher_requests()
    if len(requests) == 0:
        st.info("Звернень немає.")
        return

    for request in requests:
        with st.container(border=True):
            st.write("**" + request["participant_code"] + "** — " + request["task_title"])
            st.caption(request["experiment_title"] + ", " + request["created_at"])
            st.write("**Умова:**", request["question"])

            if request["answer"] is None:
                st.write("Спроб ще не було.")
                continue

            descriptions = {}
            for criterion in json.loads(request["task_criteria_json"]):
                descriptions[criterion["id"]] = criterion["description"]
            for criterion in json.loads(request["criteria_json"]):
                if criterion["score"] < 1:
                    st.write("**Не виконано:** " + descriptions[criterion["id"]] +
                             " (" + ERROR_CATEGORIES[criterion["error"]] + ")")

            st.write("**Остання відповідь учня:**")
            st.text(request["answer"])


def show_rating():
    st.caption("Оцініть відповіді за тією самою рубрикою, що й мовна модель. Її оцінок тут не видно, "
               "щоб ваша оцінка була незалежною. Дослідник побачить розбіжності.")
    rater = st.text_input("Ваш код викладача", placeholder="Наприклад: T1").strip().upper()
    if rater == "":
        st.info("Введіть код. Різні викладачі мають використовувати різні коди.")
        return

    rated = set()
    for item in database.get_teacher_scores():
        if item["rater"] == rater:
            rated.add((item["source"], item["record_id"]))

    waiting = []
    for item in database.get_answers_for_rating():
        if (item["source"], item["record_id"]) not in rated:
            waiting.append(item)

    st.write("Оцінено: " + str(len(rated)) + ", залишилося: " + str(len(waiting)))
    if len(waiting) == 0:
        st.info("Немає відповідей для оцінювання.")
        return

    waiting.sort(key=lambda item: random.Random(rater + item["source"] + str(item["record_id"])).random())
    record = waiting[0]
    task = database.get_task(record["task_id"])
    key = "rate_" + rater + "_" + record["source"] + "_" + str(record["record_id"])

    with st.form(key):
        st.write("**Умова:**", task["question"])
        st.write("**Еталон:**", task["reference_answer"])
        st.write("**Відповідь учня:**")
        st.text(record["answer"])

        scores = []
        for criterion in task["criteria"]:
            st.write("**" + criterion["id"] + ".** " + criterion["description"] +
                     " (очікується: " + criterion["expected"] + ")")
            column1, column2 = st.columns(2)
            score = column1.radio("Оцінка", [0, 0.5, 1], index=None, horizontal=True,
                                  key=key + criterion["id"] + "_score")
            error = column2.selectbox("Категорія помилки (якщо оцінка менша за 1)", list(ERROR_CATEGORIES),
                                      index=None, format_func=lambda code: code + " — " + ERROR_CATEGORIES[code],
                                      key=key + criterion["id"] + "_error")
            scores.append({"id": criterion["id"], "score": score, "error": error})
        submitted = st.form_submit_button("Зберегти оцінки", type="primary")

    if submitted:
        for item in scores:
            if item["score"] is None or (item["score"] < 1 and item["error"] is None):
                st.error("Критерій " + item["id"] + ": вкажіть оцінку, а якщо вона менша за 1 — ще й помилку.")
                return
            if item["score"] == 1:
                item["error"] = ""
        database.add_teacher_scores(rater, record["source"], record["record_id"], scores)
        st.rerun()


def show_teacher_page():
    st.header("Кабінет учителя")

    if "new_task_counter" not in st.session_state:
        st.session_state["new_task_counter"] = 0

    if "teacher_message" in st.session_state:
        st.success(st.session_state.pop("teacher_message"))

    tab_new, tab_bank, tab_requests, tab_rating = st.tabs(
        ["Нове завдання", "Банк завдань", "Звернення учнів", "Перевірка оцінювання"])

    with tab_new:
        st.caption("Заповніть завдання, потім створіть критерії за допомогою AI або вручну.")
        show_task_editor(None, "new" + str(st.session_state["new_task_counter"]))

    with tab_bank:
        show_task_bank()

    with tab_requests:
        show_teacher_requests()

    with tab_rating:
        show_rating()
