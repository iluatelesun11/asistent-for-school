import random
import time

import streamlit as st

import database
from algorithm import (
    ACTION_CHANGE_FORM,
    ACTION_CONTINUE,
    ACTION_HINT,
    ACTION_TEACHER,
    MAX_HINT_LEVEL,
    MODE_VERSIONS,
    build_criteria_state,
    build_student_state,
    calculate_progress,
    is_task_completed,
    select_action,
    select_hint_with_algorithm,
    select_priority_criterion,
)
from llm import evaluate_answer, generate_hint, select_hint_with_llm
from ui import run_script

RANDOM_MODES = {
    "random_ac": ["prompt", "improved"],
    "random": ["prompt", "adaptive"],
}


ANSWER_PLACEHOLDER = (
    "Поясніть свої міркування:\n"
    "1. Що я роблю спочатку і чому?\n"
    "2. Які кроки виконую далі?\n"
    "3. Яка відповідь і як я її перевірив(-ла)?"
)


def generate_participant_code():
    symbols = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    code = "P-"
    for i in range(6):
        code += random.choice(symbols)
    return code


def assign_mode(experiment):
    if experiment["mode"] not in RANDOM_MODES:
        return experiment["mode"]

    pair = RANDOM_MODES[experiment["mode"]]
    modes = database.get_session_modes(experiment["id"])

    if len(modes) % 2 == 0:
        return random.choice(pair)
    if modes[-1] == pair[0]:
        return pair[1]
    return pair[0]


def start_session(code):
    experiment = database.get_experiment_by_code(code)

    if experiment is None:
        return "Тестування з таким кодом не знайдено."
    if experiment["status"] != "active":
        return "Це тестування зараз неактивне."

    tasks = database.get_experiment_tasks(experiment["id"])
    if len(tasks) == 0:
        return "У цьому тестуванні немає завдань."

    participant_code = generate_participant_code()
    mode = assign_mode(experiment)
    session_id = database.add_session(participant_code, experiment["id"], mode, MODE_VERSIONS[mode])

    st.session_state["session_id"] = session_id
    st.session_state["participant_code"] = participant_code
    st.session_state["experiment"] = experiment
    st.session_state["mode"] = mode
    st.session_state["tasks"] = tasks
    for stage in ["pretest", "posttest"]:
        st.session_state[stage + "_tasks"] = database.get_experiment_tasks(experiment["id"], stage)
        st.session_state[stage + "_index"] = 0
        st.session_state[stage + "_started"] = False
    st.session_state["task_index"] = 0
    start_new_task()
    return ""


def start_new_task():
    st.session_state["history"] = []
    st.session_state["teacher_called"] = False
    st.session_state["last_attempt_id"] = None
    st.session_state["task_start_time"] = time.time()
    st.session_state["attempt_start_time"] = time.time()


def finish_current_task(status):
    history = st.session_state["history"]
    task = st.session_state["tasks"][st.session_state["task_index"]]

    total_hints = 0
    for item in history:
        if item["hint_text"] != "":
            total_hints += 1

    final_progress = 0
    if len(history) > 0:
        final_progress = history[-1]["progress"]

    database.add_task_result({
        "session_id": st.session_state["session_id"],
        "task_id": task["id"],
        "status": status,
        "total_attempts": len(history),
        "total_hints": total_hints,
        "final_progress": final_progress,
        "duration_seconds": time.time() - st.session_state["task_start_time"],
    })

    st.session_state["student_message_type"] = "info"
    if status == "solved":
        st.session_state["student_message"] = "Правильно! Завдання виконано."
        st.session_state["student_message_type"] = "success"
    elif status == "max_attempts":
        st.session_state["student_message"] = "Спроби для цього завдання закінчилися. Переходимо далі."
    elif status == "teacher":
        st.session_state["student_message"] = (
            "Із завданням «" + task["title"] + "» краще допоможе вчитель. "
            "Зверніться до нього і назвіть свій ідентифікатор."
        )
        st.session_state["student_message_type"] = "warning"
    else:
        st.session_state["student_message"] = "Завдання пропущено."

    st.session_state["task_index"] += 1
    start_new_task()

    if (st.session_state["task_index"] >= len(st.session_state["tasks"])
            and len(st.session_state["posttest_tasks"]) == 0):
        database.finish_session(st.session_state["session_id"])


def check_answer(task, answer, detail_requested):
    experiment = st.session_state["experiment"]
    mode = st.session_state["mode"]
    history = st.session_state["history"]
    attempt_number = len(history) + 1
    response_time = time.time() - st.session_state["attempt_start_time"]
    llm_start = time.time()

    try:
        evaluation = evaluate_answer(task, answer)
        error_categories = evaluation["error_categories"]

        student_state = build_student_state(
            answer, task["criteria"], evaluation["criteria"], history,
            experiment["max_attempts"], detail_requested,
        )
        criteria = student_state["criteria"]
        progress = student_state["progress"]
        completed = is_task_completed(criteria)

        is_last_attempt = attempt_number >= experiment["max_attempts"]
        decision = {"action": None, "hint_type": "none", "hint_level": 0, "hint_form": "",
                    "target_criterion": "", "reason": "Відповідь правильна"}

        if not completed:
            decision["reason"] = "Спроби вичерпано"
            if mode == "adaptive":
                initial_decision = select_hint_with_algorithm(student_state)
                if not is_last_attempt or initial_decision["action"] == ACTION_TEACHER:
                    decision = initial_decision
            elif not is_last_attempt:
                if mode == "improved":
                    decision = select_action(student_state)
                else:
                    decision = select_hint_with_llm(student_state)

        hint_text = ""
        if decision["action"] in [ACTION_HINT, ACTION_CHANGE_FORM]:
            hint_text = generate_hint(task, student_state, decision)

        llm_time = time.time() - llm_start

        is_correct = int(completed)
        repeated_error = int(select_priority_criterion(criteria)["repeat_count"] > 0)

        attempt_id = database.add_attempt({
            "session_id": st.session_state["session_id"],
            "task_id": task["id"],
            "attempt_number": attempt_number,
            "answer": answer,
            "criteria": criteria,
            "error_categories": error_categories,
            "progress": progress,
            "progress_delta": student_state["progress_delta"],
            "repeated_error": repeated_error,
            "target_criterion": decision["target_criterion"],
            "action": decision["action"],
            "hint_form": decision["hint_form"],
            "detail_requested": detail_requested,
            "hint_type": decision["hint_type"],
            "hint_level": decision["hint_level"],
            "hint_text": hint_text,
            "decision_reason": decision["reason"],
            "is_correct": is_correct,
            "response_time_seconds": response_time,
            "llm_time_seconds": llm_time,
        })
    except Exception as error:
        st.error("Не вдалося перевірити відповідь через технічну помилку. Спробуйте ще раз.")
        st.caption(str(error))
        return False

    history.append({
        "answer": answer,
        "progress": progress,
        "criteria": criteria,
        "error_categories": error_categories,
        "target_criterion": decision["target_criterion"],
        "action": decision["action"],
        "hint_form": decision["hint_form"],
        "hint_type": decision["hint_type"],
        "hint_level": decision["hint_level"],
        "hint_text": hint_text,
    })
    st.session_state["last_attempt_id"] = attempt_id
    st.session_state["attempt_start_time"] = time.time()

    if is_correct == 1:
        finish_current_task("solved")
    elif decision["hint_type"] == "teacher":
        finish_current_task("teacher")
    elif is_last_attempt:
        finish_current_task("max_attempts")

    return True


TEST_TITLES = {"pretest": "Вхідний тест", "posttest": "Підсумковий тест"}


def save_test_answer(stage, task, answer):
    response_time = time.time() - st.session_state["attempt_start_time"]
    is_last = st.session_state[stage + "_index"] + 1 >= len(st.session_state[stage + "_tasks"])

    try:
        if answer == "":
            status = "skipped"
            criteria = []
            progress = 0
        else:
            status = "answered"
            evaluation = evaluate_answer(task, answer)
            criteria = build_criteria_state(task["criteria"], evaluation["criteria"], None)
            progress = calculate_progress(criteria)

        database.add_test_result({
            "session_id": st.session_state["session_id"],
            "task_id": task["id"],
            "stage": stage,
            "status": status,
            "answer": answer,
            "criteria": criteria,
            "progress": progress,
            "response_time_seconds": response_time,
        })
        if stage == "posttest" and is_last:
            database.finish_session(st.session_state["session_id"])
    except Exception as error:
        st.error("Не вдалося зберегти відповідь через технічну помилку. Спробуйте ще раз.")
        st.caption(str(error))
        return False

    st.session_state[stage + "_index"] += 1
    if stage == "pretest" and is_last:
        start_new_task()
    st.session_state["attempt_start_time"] = time.time()
    return True


def show_test_screen(stage):
    tasks = st.session_state[stage + "_tasks"]
    index = st.session_state[stage + "_index"]
    title = TEST_TITLES[stage]

    if not st.session_state[stage + "_started"]:
        with st.container(key="task_card"):
            st.subheader(title)
            st.write("Завдань: " + str(len(tasks)) + ". Працюйте самостійно: підказок не буде, "
                     "а на кожне завдання можна дати лише одну відповідь. Результат не впливає на оцінки.")
        if st.button("Почати тест", key=stage + "_start", type="primary", width="stretch"):
            st.session_state[stage + "_started"] = True
            st.session_state["attempt_start_time"] = time.time()
            st.rerun()
        return

    task = tasks[index]
    st.progress(index / len(tasks), text=title + ": завдання " + str(index + 1) + " з " + str(len(tasks)))
    with st.container(key="task_card"):
        st.caption("Предмет: " + task["subject"])
        st.subheader(task["title"])
        st.write(task["question"])

    answer = st.text_area("Ваше розв'язання", placeholder=ANSWER_PLACEHOLDER, height=150, key=stage + "_answer_" + str(index))
    column1, column2 = st.columns(2)
    saved = False

    if column1.button("Надіслати відповідь", key=stage + "_send", type="primary", width="stretch"):
        if answer.strip() == "":
            st.warning("Відповідь порожня. Напишіть свою відповідь.")
        else:
            with st.spinner("Зберігаємо відповідь..."):
                saved = save_test_answer(stage, task, answer.strip())

    if column2.button("Пропустити завдання", key=stage + "_skip", width="stretch"):
        saved = save_test_answer(stage, task, "")

    if saved:
        st.rerun()


def show_start_screen():
    with st.container(key="start_card"):
        with st.form("start_form", border=False):
            code = st.text_input("Код тестування", placeholder="ABC-8K42", key="start_code")
            submitted = st.form_submit_button("Розпочати тестування", type="primary", width="stretch")
        st.caption("Код дає вчитель. Не вводьте своє ім'я чи інші особисті дані.")

        if not submitted:
            return

        code = code.strip().upper()
        if code == "":
            st.warning("Введіть код тестування.")
            return

        try:
            error_text = start_session(code)
        except Exception as error:
            st.error("Помилка бази даних: " + str(error))
            return

        if error_text != "":
            st.error(error_text)
        else:
            st.rerun()


FORM_LABELS = {
    "rule": "Правило",
    "example": "Приклад",
    "analogy": "Аналогія",
    "questions": "Навідні запитання",
}


def show_attempt(number, item):
    with st.container(key="attempt_" + str(number)):
        with st.container(key="bubble_" + str(number)):
            st.caption("Ваша відповідь · спроба " + str(number))
            st.write(item["answer"].replace("*", "\\*").replace("\n", "  \n"))

        if item["hint_text"] != "":
            with st.container(key="hint_" + str(number)):
                title = "Підказка"
                if item["action"] == ACTION_CHANGE_FORM:
                    title = "Пояснення в іншій формі"
                labels = ":green-badge[Рівень " + str(item["hint_level"]) + " із " + str(MAX_HINT_LEVEL) + "]"
                if item["hint_form"] in FORM_LABELS:
                    labels += " :gray-badge[" + FORM_LABELS[item["hint_form"]] + "]"
                st.markdown(":material/lightbulb: **" + title + "** " + labels)
                st.write(item["hint_text"])
        elif item["action"] == ACTION_CONTINUE:
            st.success("Є прогрес! Спробуйте продовжити самостійно.")
        elif item["action"] == ACTION_TEACHER:
            st.warning("Радимо звернутися до вчителя: натисніть «Покликати вчителя». "
                       "Якщо хочете, можете спробувати ще раз самостійно.")


def show_task_screen():
    tasks = st.session_state["tasks"]
    index = st.session_state["task_index"]
    task = tasks[index]
    history = st.session_state["history"]
    max_attempts = st.session_state["experiment"]["max_attempts"]

    st.progress(index / len(tasks), text="Завдання " + str(index + 1) + " з " + str(len(tasks)))
    with st.container(key="task_card"):
        st.caption("Предмет: " + task["subject"])
        st.subheader(task["title"])
        st.write(task["question"])

    if len(history) > 0:
        with st.container(key="attempts"):
            for index_in_history in range(len(history)):
                show_attempt(index_in_history + 1, history[index_in_history])

    st.caption("Залишилось спроб: " + str(max_attempts - len(history)))

    answer = st.text_area("Ваше розв'язання", placeholder=ANSWER_PLACEHOLDER, height=150, key="answer_" + str(index) + "_" + str(len(history)))

    detail_requested = False
    if len(history) > 0 and history[-1]["hint_text"] != "":
        detail_requested = st.checkbox("Підказка була надто загальною, потрібно конкретніше",
                                       key="detail_" + str(index) + "_" + str(len(history)))

    column1, column2 = st.columns(2)
    saved = False

    if column1.button("Перевірити відповідь", type="primary", width="stretch"):
        if answer.strip() == "":
            st.warning("Відповідь порожня. Напишіть свою відповідь.")
        else:
            with st.spinner("Перевіряємо відповідь..."):
                saved = check_answer(task, answer.strip(), detail_requested)

    if column2.button("Пропустити завдання", width="stretch"):
        finish_current_task("skipped")
        saved = True

    if st.session_state["teacher_called"]:
        st.info("Вчителя повідомлено. Назвіть йому свій ідентифікатор. "
                "Поки чекаєте, можна спробувати ще раз або пропустити завдання.")
    elif st.button("Покликати вчителя", width="stretch"):
        database.add_teacher_request(st.session_state["session_id"], task["id"],
                                     st.session_state["last_attempt_id"])
        st.session_state["teacher_called"] = True
        st.rerun()

    if saved:
        st.rerun()


def show_student_page():
    st.header("Кабінет учня")

    if "session_id" not in st.session_state:
        show_start_screen()
        run_script("start")
        return

    st.info("Ваш ідентифікатор учасника: **" + st.session_state["participant_code"] + "** — збережіть його для анкет.")

    if "student_message" in st.session_state:
        message = st.session_state.pop("student_message")
        message_type = st.session_state.pop("student_message_type")
        if message_type == "success":
            st.success(message)
        elif message_type == "warning":
            st.warning(message)
        else:
            st.info(message)

    if st.session_state["pretest_index"] < len(st.session_state["pretest_tasks"]):
        show_test_screen("pretest")
        run_script("pretest", st.session_state["pretest_index"] + int(st.session_state["pretest_started"]))
        return

    training_finished = st.session_state["task_index"] >= len(st.session_state["tasks"])
    if training_finished and st.session_state["posttest_index"] < len(st.session_state["posttest_tasks"]):
        show_test_screen("posttest")
        run_script("posttest", st.session_state["posttest_index"] + int(st.session_state["posttest_started"]))
        return

    if training_finished:
        run_script("finished")
        st.success("Тестування завершено. Дякуємо за участь!")
        if st.button("Почати нове тестування", width="stretch"):
            for key in ["session_id", "participant_code", "experiment", "mode", "tasks",
                        "pretest_tasks", "pretest_index", "pretest_started",
                        "posttest_tasks", "posttest_index", "posttest_started",
                        "teacher_called", "last_attempt_id", "task_index", "history", "task_start_time", "attempt_start_time"]:
                del st.session_state[key]
            st.rerun()
        return

    show_task_screen()
    run_script("task", st.session_state["task_index"], len(st.session_state["history"]))
