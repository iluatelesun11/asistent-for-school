import json
import random

import pandas as pd
import streamlit as st

import database
from algorithm import ACTIONS, ALGORITHM_VERSION, HINT_FORMS, MAX_HINT_LEVEL, MODE_VERSIONS
from analysis import (
    APPROACHES,
    calculate_action_results,
    calculate_gains,
    calculate_validation,
    compare_approaches,
    compare_groups,
    compare_with_teachers,
    get_action,
    get_control_cases,
    get_recorded_cases,
    make_expert_tables,
)
from llm import MODEL_NAME

GRADES = ["5", "6", "7", "8", "9", "10", "11"]

MODE_LABELS = {
    "prompt": "A. LLM за промптом",
    "adaptive": "B. Початковий алгоритм",
    "improved": "C. Удосконалений алгоритм",
    "random_ac": "Випадковий розподіл між A і C (основний експеримент)",
    "random": "Випадковий розподіл між A і B",
}

SESSION_MODES = ["prompt", "adaptive", "improved"]

STATUS_LABELS = {"active": "активне", "closed": "закрите"}


def generate_experiment_code():
    letters = "ABCDEFGHJKLMNPQRSTUVWXYZ"
    symbols = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"

    while True:
        code = ""
        for i in range(3):
            code += random.choice(letters)
        code += "-"
        for i in range(4):
            code += random.choice(symbols)

        if database.get_experiment_by_code(code) is None:
            return code


def average(column):
    if len(column) == 0:
        return 0
    value = column.mean()
    if pd.isna(value):
        return 0
    return round(value, 2)


def apply_filter(table, column, value):
    if value == "Усі" or column not in table.columns:
        return table
    return table[table[column] == value]


def show_new_experiment():
    tasks = database.get_all_tasks()

    approved_tasks = []
    task_names = []
    for task in tasks:
        if task["status"] == "approved":
            approved_tasks.append(task)
            task_names.append(str(task["id"]) + ". " + task["title"] + " (" + task["subject"] + ", " + task["grade"] + " клас)")

    if len(approved_tasks) == 0:
        st.warning("Немає затверджених завдань. Спочатку затвердіть завдання в кабінеті вчителя.")
        return

    with st.form("new_experiment", clear_on_submit=True):
        title = st.text_input("Назва тестування")
        description = st.text_area("Опис")
        subject = st.text_input("Навчальна дисципліна")
        grade = st.selectbox("Клас", GRADES, index=3)
        selected_names = st.multiselect("Завдання (у потрібному порядку)", task_names)
        pretest_names = st.multiselect("Завдання вхідного тесту (необов'язково)", task_names)
        posttest_names = st.multiselect("Завдання підсумкового тесту (необов'язково)", task_names)
        st.caption("Вхідний і підсумковий тести — без підказок, одна відповідь на завдання. Вони потрібні, "
                   "щоб обчислити приріст G. Оберіть різні, але зіставні завдання: ті самі теми й складність.")
        max_attempts = st.number_input("Максимальна кількість спроб на завдання", 1, 10, MAX_HINT_LEVEL + 1)
        mode = st.radio("Експериментальний режим", ["random_ac", "improved", "prompt", "adaptive"],
                        format_func=MODE_LABELS.get)
        st.caption("Для розподілу в межах класу створіть окреме тестування для кожного класу "
                   "з однаковими завданнями. Результати потім можна об'єднати у фільтрі.")
        status = st.selectbox("Статус", ["active", "closed"], format_func=STATUS_LABELS.get)
        submitted = st.form_submit_button("Створити тестування")

    if not submitted:
        return

    if title.strip() == "" or len(selected_names) == 0:
        st.error("Вкажіть назву та оберіть хоча б одне завдання.")
        return

    all_names = pretest_names + selected_names + posttest_names
    for name in all_names:
        if all_names.count(name) > 1:
            st.error("Завдання «" + name + "» обрано двічі. Навчання, вхідний і підсумковий тести "
                     "мають містити різні завдання.")
            return
    if len(pretest_names) > 0 and len(posttest_names) == 0:
        st.error("Додайте підсумковий тест: без нього вхідний тест немає з чим порівняти.")
        return

    def names_to_ids(names):
        return [approved_tasks[task_names.index(name)]["id"] for name in names]

    code = generate_experiment_code()
    database.add_experiment({
        "code": code,
        "title": title.strip(),
        "description": description,
        "subject": subject.strip(),
        "grade": grade,
        "mode": mode,
        "max_attempts": int(max_attempts),
        "status": status,
        "model_name": MODEL_NAME,
        "algorithm_version": MODE_VERSIONS.get(mode, ALGORITHM_VERSION),
    }, names_to_ids(selected_names), names_to_ids(pretest_names), names_to_ids(posttest_names))

    st.success("Тестування створено! Код для учнів: " + code)
    if max_attempts <= MAX_HINT_LEVEL and mode == "adaptive":
        st.warning("Спроб менше ніж " + str(MAX_HINT_LEVEL + 1) +
                   ": початковий алгоритм не дійде до звернення до викладача.")
    if mode == "random_ac" and (len(pretest_names) == 0 or len(posttest_names) == 0):
        st.warning("Без вхідного й підсумкового тестів приріст G обчислити не вдасться.")


def show_experiments_list():
    experiments = database.get_all_experiments()
    if len(experiments) == 0:
        st.info("Тестувань ще немає.")
        return

    rows = []
    names = []
    for experiment in experiments:
        rows.append({
            "Код": experiment["code"],
            "Назва": experiment["title"],
            "Предмет": experiment["subject"],
            "Клас": experiment["grade"],
            "Режим": MODE_LABELS[experiment["mode"]],
            "Спроб": experiment["max_attempts"],
            "Вхідний тест": len(database.get_experiment_tasks(experiment["id"], "pretest")),
            "Підсумковий тест": len(database.get_experiment_tasks(experiment["id"], "posttest")),
            "Статус": STATUS_LABELS[experiment["status"]],
            "Модель": experiment["model_name"],
            "Версія алгоритму": experiment["algorithm_version"],
        })
        names.append(experiment["code"] + " — " + experiment["title"])
    st.dataframe(pd.DataFrame(rows), hide_index=True)

    selected_name = st.selectbox("Змінити статус тестування", names)
    experiment = experiments[names.index(selected_name)]

    column1, column2 = st.columns(2)
    if column1.button("Зробити активним"):
        database.update_experiment_status(experiment["id"], "active")
        st.rerun()
    if column2.button("Закрити"):
        database.update_experiment_status(experiment["id"], "closed")
        st.rerun()


def show_gains(sessions, tests):
    test_sets = []
    for experiment_id in sessions["experiment_id"].unique():
        test_set = []
        for stage in ["pretest", "posttest"]:
            test_set.append(sorted(task["id"] for task in database.get_experiment_tasks(int(experiment_id), stage)))
        if test_set not in test_sets:
            test_sets.append(test_set)

    if len(test_sets) != 1:
        st.info("Оберіть у фільтрі одне тестування або кілька з однаковими вхідним і підсумковим тестами.")
        return
    pretest_count = len(test_sets[0][0])
    posttest_count = len(test_sets[0][1])
    if posttest_count == 0:
        st.info("У цьому тестуванні немає підсумкового тесту.")
        return

    gains = calculate_gains(sessions, tests, pretest_count, posttest_count)
    measure = "G"
    if pretest_count == 0:
        measure = "P після, %"
        st.info("Вхідного тесту немає, тому порівнюємо лише підсумковий результат, а не приріст.")

    rows = []
    groups = {}
    for mode in SESSION_MODES:
        started = len(sessions[sessions["assigned_mode"] == mode])
        if started == 0:
            continue
        group = gains[gains["Режим"] == mode]
        groups[mode] = list(group[measure])
        rows.append({
            "Режим": MODE_LABELS[mode],
            "Почали": started,
            "Завершили тести": len(group),
            "P до, %": round(group["P до, %"].astype(float).mean(), 1),
            "P після, %": round(group["P після, %"].mean(), 1),
            "G, в. п.": round(group["G"].astype(float).mean(), 1),
            "Стандартне відхилення " + measure: round(group[measure].astype(float).std(), 1),
        })
    st.dataframe(pd.DataFrame(rows), hide_index=True)
    st.caption("G = P після − P до, у відсоткових пунктах. Враховано лише учнів, які завершили всі тести. "
               "Якщо з однієї групи вибуло помітно більше учнів, порівняння може бути зміщеним.")
    st.download_button("Прирости учнів (CSV)", gains.to_csv(index=False).encode("utf-8-sig"), "gains.csv", "text/csv")

    for mode in ["improved", "adaptive"]:
        if mode not in groups or "prompt" not in groups:
            continue
        if len(groups[mode]) < 2 or len(groups["prompt"]) < 2:
            st.info("Для порівняння потрібно щонайменше по 2 учні в кожній групі, які завершили тести.")
            continue

        result = compare_groups(groups["prompt"], groups[mode])
        st.write("**" + MODE_LABELS[mode] + "** порівняно з **" + MODE_LABELS["prompt"] + "**: різниця середніх " +
                 str(round(result["difference"], 1)) + " в. п.")
        if pd.isna(result["low"]):
            st.write("Довірчий інтервал обчислити неможливо: результати учнів у групах однакові.")
            continue
        st.write("95% довірчий інтервал: від " + str(round(result["low"], 1)) + " до " +
                 str(round(result["high"], 1)) + " в. п. Додатково, критерій Манна–Вітні: p = " +
                 str(round(result["p_value"], 3)) + ", розмір ефекту " + str(round(result["effect"], 2)))
        if result["low"] > 0 or result["high"] < 0:
            st.write("Інтервал не містить 0: різниця між групами статистично значуща.")
        else:
            st.write("Інтервал містить 0: відмінність не визначена. Перевагу жодного підходу не доведено.")


def show_calculation(attempts):
    new_attempts = attempts[attempts["algorithm_version"] != "1.0"]
    if len(new_attempts) == 0:
        st.info("Немає спроб, розрахованих за новою моделлю.")
        return

    groups = {}
    for (session_id, task_id), group in new_attempts.groupby(["session_id", "task_id"]):
        first = group.iloc[0]
        name = (first["participant_code"] + " — " + first["task_title"] + " (" +
                MODE_LABELS[first["assigned_mode"]] + ")")
        groups[(session_id, task_id)] = (name, group.sort_values("attempt_number").to_dict("records"))
    selected = st.selectbox("Учасник і завдання", list(groups), format_func=lambda key: groups[key][0])
    history = groups[selected][1]

    rows = []
    for attempt in history:
        action = get_action(attempt)
        rows.append({
            "Спроба": attempt["attempt_number"],
            "Відповідь": attempt["answer"],
            "P": attempt["progress"],
            "ΔP": attempt["progress_delta"],
            "i*": attempt["target_criterion"],
            "Дія a": "" if action is None else str(action) + " — " + ACTIONS[action],
            "Рівень l": attempt["hint_level"],
            "Форма": HINT_FORMS.get(attempt["hint_form"], ""),
            "Причина вибору": attempt["decision_reason"],
            "Підказка": attempt["hint_text"],
        })
    number_format = st.column_config.NumberColumn(format="%.2f")
    st.dataframe(pd.DataFrame(rows), hide_index=True, column_config={"P": number_format, "ΔP": number_format})

    number = st.radio("Показники критеріїв для спроби", range(len(history)), horizontal=True,
                      format_func=lambda index: str(history[index]["attempt_number"]))
    rows = []
    for criterion in json.loads(history[number]["criteria_json"]):
        rows.append({
            "Критерій": criterion["id"],
            "w": criterion["weight"],
            "x": criterion["score"],
            "Δx": criterion["delta"],
            "D = w(1 − x)": criterion["priority"],
            "Помилка": criterion["error"],
            "r": criterion["repeat_count"],
            "s": criterion.get("no_progress_count"),
        })
    st.dataframe(pd.DataFrame(rows), hide_index=True,
                 column_config={"w": number_format, "D = w(1 − x)": number_format})


def show_mode_comparison(results, attempts, sessions):
    requests = database.get_teacher_requests()
    rows = []
    for mode in SESSION_MODES:
        session_ids = set(sessions[sessions["assigned_mode"] == mode]["id"])
        if len(sessions[sessions["assigned_mode"] == mode]) == 0:
            continue
        mode_results = results[results["assigned_mode"] == mode]
        mode_attempts = attempts[attempts["assigned_mode"] == mode]
        mode_hints = mode_attempts[mode_attempts["hint_text"] != ""]
        mode_sessions = sessions[sessions["assigned_mode"] == mode]

        success = 0
        if len(mode_results) > 0:
            success = len(mode_results[mode_results["status"] == "solved"]) / len(mode_results) * 100

        rows.append({
            "Режим": MODE_LABELS[mode],
            "Учасників": len(mode_sessions),
            "Успішність, %": round(success, 1),
            "Середня кількість спроб": average(mode_results["total_attempts"]),
            "Середня кількість підказок": average(mode_results["total_hints"]),
            "Середній рівень підказки": average(mode_hints["hint_level"]),
            "Звернень до викладача": len([item for item in requests if item["session_id"] in session_ids]),
            "Середній час, с": average(mode_results["duration_seconds"]),
        })

    comparison = pd.DataFrame(rows)
    st.dataframe(comparison, hide_index=True)

    column1, column2 = st.columns(2)
    with column1:
        st.write("Успішність за режимами, %")
        st.bar_chart(comparison, x="Режим", y="Успішність, %")
    with column2:
        st.write("Середня кількість підказок")
        st.bar_chart(comparison, x="Режим", y="Середня кількість підказок")


def show_results():
    sessions = database.get_sessions_dataframe()
    attempts = database.get_attempts_dataframe()
    results = database.get_task_results_dataframe()
    tests = database.get_tests_dataframe()

    if len(sessions) == 0:
        st.info("Результатів ще немає.")
        return

    column1, column2, column3, column4, column5 = st.columns(5)
    experiment_filter = column1.multiselect("Тестування", list(sessions["experiment_title"].unique()),
                                            placeholder="Усі")
    subject_filter = column2.selectbox("Предмет", ["Усі"] + list(sessions["subject"].unique()))
    mode_filter = column3.selectbox("Режим", ["Усі"] + SESSION_MODES)
    task_filter = column4.selectbox("Завдання", ["Усі"] + list(results["task_title"].unique()))

    version_filter = column5.selectbox("Версія алгоритму", ["Усі"] + sorted(sessions["algorithm_version"].unique()))

    tables = []
    for table in [sessions, attempts, results]:
        if len(experiment_filter) > 0:
            table = table[table["experiment_title"].isin(experiment_filter)]
        table = apply_filter(table, "subject", subject_filter)
        table = apply_filter(table, "assigned_mode", mode_filter)
        table = apply_filter(table, "task_title", task_filter)
        table = apply_filter(table, "algorithm_version", version_filter)
        tables.append(table)
    sessions = tables[0]
    attempts = tables[1]
    results = tables[2]

    if len(sessions) == 0:
        st.info("За цими фільтрами результатів немає.")
        return
    if sessions.groupby("assigned_mode")["algorithm_version"].nunique().max() > 1:
        st.warning("В одному режимі змішано різні версії правил. Для порівняння оберіть одне тестування або версію.")

    solved = results[results["status"] == "solved"]
    hints = attempts[attempts["hint_text"] != ""]
    later_attempts = attempts[attempts["attempt_number"] > 1]

    success_rate = 0
    if len(results) > 0:
        success_rate = len(solved) / len(results) * 100

    column1, column2, column3, column4 = st.columns(4)
    column1.metric("Учасників", len(sessions))
    column2.metric("Завершених сесій", len(sessions[sessions["status"] == "finished"]))
    column3.metric("Виконаних завдань", len(solved))
    column4.metric("Навчальних спроб", len(attempts))

    column1, column2, column3, column4 = st.columns(4)
    column1.metric("Успішність, %", round(success_rate, 1))
    column2.metric("Середня к-сть підказок", average(results["total_hints"]))
    column3.metric("Середній рівень підказки", average(hints["hint_level"]))
    column4.metric("Середній час завдання, с", average(results["duration_seconds"]))

    column1, column2, column3, column4 = st.columns(4)
    column1.metric("Середня к-сть спроб", average(results["total_attempts"]))
    column2.metric("Повтор помилок, %", round(average(later_attempts["repeated_error"]) * 100, 1))
    column3.metric("Середній час LLM, с", average(attempts["llm_time_seconds"]))
    column4.metric("Середня динаміка ΔP", average(attempts["progress_delta"]))

    st.write("Завершення завдань: виконано — " + str(len(solved)) +
             ", вичерпано спроби — " + str(len(results[results["status"] == "max_attempts"])) +
             ", завершено зверненням до викладача (B) — " + str(len(results[results["status"] == "teacher"])) +
             ", пропущено — " + str(len(results[results["status"] == "skipped"])))

    st.subheader("Порівняння експериментальних режимів")
    show_mode_comparison(results, attempts, sessions)

    st.subheader("Приріст результату самостійної роботи G")
    show_gains(sessions, tests)

    st.subheader("Результативність навчальних дій")
    action_results = calculate_action_results(attempts)
    if len(action_results) == 0:
        st.info("Ще немає спроб після навчальних дій.")
    else:
        action_results["Режим"] = action_results["Режим"].map(MODE_LABELS)
        st.dataframe(action_results, hide_index=True)
        st.caption("Частка наступних спроб, у яких покращився цільовий критерій. Це описові дані: "
                   "різні дії обираються в різних ситуаціях, тому їх не можна прямо порівнювати.")

    st.subheader("Середній показник P за номером спроби")
    if len(attempts) > 0:
        progress_table = attempts.groupby(["attempt_number", "assigned_mode"])["progress"].mean().reset_index()
        st.line_chart(progress_table, x="attempt_number", y="progress", color="assigned_mode")

    st.subheader("Історія спроб і причини вибору дій")
    show_calculation(attempts)

    st.subheader("Розподіл категорій помилок")
    error_counts = {}
    for text in attempts["error_categories_json"]:
        for category in json.loads(text):
            if category not in error_counts:
                error_counts[category] = 0
            error_counts[category] += 1
    if len(error_counts) > 0:
        error_table = pd.DataFrame({"Категорія": list(error_counts.keys()), "Кількість": list(error_counts.values())})
        st.bar_chart(error_table, x="Категорія", y="Кількість")

    st.subheader("Успішність за предметами, %")
    subject_rows = []
    for subject in results["subject"].unique():
        subject_results = results[results["subject"] == subject]
        subject_solved = subject_results[subject_results["status"] == "solved"]
        subject_rows.append({"Предмет": subject, "Успішність, %": len(subject_solved) / len(subject_results) * 100})
    if len(subject_rows) > 0:
        st.bar_chart(pd.DataFrame(subject_rows), x="Предмет", y="Успішність, %")

    st.subheader("Первинні результати")
    st.dataframe(attempts)

    column1, column2, column3, column4 = st.columns(4)
    column1.download_button("Спроби (CSV)", attempts.to_csv(index=False).encode("utf-8-sig"),
                            "attempts.csv", "text/csv")
    column2.download_button("Результати завдань (CSV)", results.to_csv(index=False).encode("utf-8-sig"),
                            "task_results.csv", "text/csv")

    tests = tests[tests["session_id"].isin(sessions["id"])]
    column4.download_button("Вхідний і підсумковий тести (CSV)", tests.to_csv(index=False).encode("utf-8-sig"),
                            "tests.csv", "text/csv")

    expert_table = attempts[attempts["hint_text"] != ""]
    expert_table = expert_table[["task_title", "question", "answer", "hint_text"]]
    expert_table = expert_table.sample(frac=1)
    column3.download_button("Для експертів (CSV)", expert_table.to_csv(index=False).encode("utf-8-sig"),
                            "expert_review.csv", "text/csv")


def show_validation():
    st.caption("Викладачі незалежно оцінюють ті самі відповіді у своєму кабінеті, вкладка «Перевірка оцінювання».")
    table = compare_with_teachers(database.get_answers_for_rating(), database.get_teacher_scores())
    if len(table) == 0:
        st.info("Викладачі ще не оцінили жодної відповіді.")
        return

    rows = []
    groups = [("Усі", table)] + list(table.groupby("Викладач"))
    for name, group in groups:
        result = calculate_validation(group)
        rows.append({
            "Викладач": name,
            "Порівняно оцінок": result["count"],
            "Середня абсолютна похибка": round(result["mae"], 3),
            "Точних збігів оцінок, %": round(result["exact"], 1),
            "Збігів категорій помилок, %": None if result["error_match"] is None else round(result["error_match"], 1),
        })
    st.dataframe(pd.DataFrame(rows), hide_index=True)
    st.caption("Категорії помилок порівнюються лише там, де і викладач, і LLM вважають критерій невиконаним.")

    st.subheader("Розбіжності")
    different = table[(table["Оцінка викладача"] != table["Оцінка LLM"]) |
                      (table["Помилка (викладач)"] != table["Помилка (LLM)"])]
    st.dataframe(different, hide_index=True)
    st.download_button("Усі пари оцінок (CSV)", table.to_csv(index=False).encode("utf-8-sig"),
                       "validation.csv", "text/csv")


def show_technical_comparison():
    st.write("Три механізми отримують **однаковий стан** учня, після чого порівнюються обрані дії. "
             "Це технічна перевірка, вона не показує навчального ефекту.")
    source = st.radio("Стани", ["Контрольні", "Реальні відповіді учнів"], horizontal=True)
    limit = 20
    if source != "Контрольні":
        limit = st.number_input("Скільки відповідей узяти", 1, 100, 20)
    use_llm = st.checkbox("Додати підхід A і тексти підказок (потрібен API-ключ, до 4 запитів на кожен стан)")

    if st.button("Порівняти", type="primary"):
        cases = get_control_cases() if source == "Контрольні" else get_recorded_cases(int(limit))
        if len(cases) == 0:
            st.info("Ще немає відповідей учнів для порівняння.")
            return
        rows = []
        bar = st.progress(0.0)
        try:
            for number in range(len(cases)):
                rows += compare_approaches(cases[number], use_llm)
                bar.progress((number + 1) / len(cases))
        except Exception as error:
            st.error("Порівняння перервано через технічну помилку.")
            st.caption(str(error))
            return
        st.session_state["abc_result"] = (rows, make_expert_tables(rows), use_llm)

    if "abc_result" not in st.session_state:
        return
    rows, (expert, key), with_texts = st.session_state["abc_result"]
    st.caption("; ".join(name + " — " + APPROACHES[name] for name in APPROACHES))
    st.dataframe(pd.DataFrame(rows), hide_index=True)

    if with_texts:
        st.write("Викладачам передайте лише таблицю для оцінювання. Ключ, де вказано підхід, залиште собі.")
        column1, column2 = st.columns(2)
        column1.download_button("Для викладачів (CSV)", expert.to_csv(index=False).encode("utf-8-sig"),
                                "abc_experts.csv", "text/csv")
        column2.download_button("Ключ (CSV)", key.to_csv(index=False).encode("utf-8-sig"), "abc_key.csv", "text/csv")


def show_researcher_page():
    st.header("Кабінет дослідника")

    tab_new, tab_list, tab_results, tab_abc, tab_validation = st.tabs(
        ["Нове тестування", "Тестування", "Результати", "Порівняння A/B/C", "Валідація LLM"])

    with tab_new:
        show_new_experiment()
    with tab_list:
        show_experiments_list()
    with tab_results:
        show_results()
    with tab_abc:
        show_technical_comparison()
    with tab_validation:
        show_validation()
