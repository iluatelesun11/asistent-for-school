import random

import database
from algorithm import (
    ACTION_CHANGE_FORM,
    ACTION_HINT,
    ALGORITHM_VERSION,
    HINT_FORMS,
    MODE_VERSIONS,
    build_criteria_state,
    build_student_state,
    calculate_progress,
    is_task_completed,
    select_action,
    select_priority_criterion,
)
from demo_tasks import DEMO_POSTTEST_TASKS, DEMO_PRETEST_TASKS, DEMO_TASKS

DEMO_MARK = "[ДЕМО]"
NUMBER_OF_STUDENTS = 20
MAX_ATTEMPTS = 5


def add_demo_experiment(code, title, mode, status, task_ids, pretest_task_ids, posttest_task_ids):
    return database.add_experiment({
        "code": code,
        "title": title,
        "description": DEMO_MARK + " Створено скриптом seed_demo.py",
        "subject": "Різні предмети",
        "grade": "8",
        "mode": mode,
        "max_attempts": MAX_ATTEMPTS,
        "status": status,
        "model_name": "demo",
        "algorithm_version": ALGORITHM_VERSION,
    }, task_ids, pretest_task_ids, posttest_task_ids)


def random_error(task):
    return random.choice(task["typical_errors"])["category"]


def make_evaluation(scores, errors, task):
    evaluation = []
    for number in range(len(scores)):
        error = ""
        if scores[number] < 1:
            error = errors[number]
        evaluation.append({"id": task["criteria"][number]["id"], "score": scores[number],
                           "error": error, "reason": DEMO_MARK})
    return evaluation


def simulate_task(session_id, task, mode):
    scores = []
    errors = []
    for criterion in task["criteria"]:
        scores.append(random.choice([0, 0.5, 0.5, 1]))
        errors.append(random_error(task))

    history = []
    status = "max_attempts"
    total_hints = 0
    total_time = 0

    for attempt_number in range(1, MAX_ATTEMPTS + 1):
        answer = DEMO_MARK + " відповідь учня, спроба " + str(attempt_number)
        student_state = build_student_state(answer, task["criteria"], make_evaluation(scores, errors, task),
                                            history, MAX_ATTEMPTS)
        criteria = student_state["criteria"]
        progress = student_state["progress"]
        completed = is_task_completed(criteria)
        target = select_priority_criterion(criteria)

        decision = {"action": None, "hint_type": "none", "hint_level": 0, "hint_form": "",
                    "target_criterion": "", "reason": DEMO_MARK}
        if not completed and attempt_number < MAX_ATTEMPTS:
            if mode == "improved":
                decision = select_action(student_state)
            else:
                decision = {"action": random.choice([0, 1, 1, 1, 2, 3]), "hint_type": "method",
                            "hint_level": random.randint(1, 4), "hint_form": random.choice(list(HINT_FORMS)),
                            "target_criterion": target["id"], "reason": DEMO_MARK + " імітація LLM"}

        hint_text = ""
        if decision["action"] in [ACTION_HINT, ACTION_CHANGE_FORM]:
            total_hints += 1
            hint_text = DEMO_MARK + " Підказка типу " + decision["hint_type"] + ", рівень L" + str(decision["hint_level"])

        response_time = random.randint(20, 120)
        total_time += response_time

        error_categories = []
        for criterion in criteria:
            if criterion["error"] != "" and criterion["error"] not in error_categories:
                error_categories.append(criterion["error"])

        database.add_attempt({
            "session_id": session_id,
            "task_id": task["id"],
            "attempt_number": attempt_number,
            "answer": answer,
            "criteria": criteria,
            "error_categories": error_categories,
            "progress": progress,
            "progress_delta": student_state["progress_delta"],
            "repeated_error": int(target["repeat_count"] > 0),
            "target_criterion": decision["target_criterion"],
            "action": decision["action"],
            "hint_form": decision["hint_form"],
            "detail_requested": False,
            "hint_type": decision["hint_type"],
            "hint_level": decision["hint_level"],
            "hint_text": hint_text,
            "decision_reason": decision["reason"],
            "is_correct": int(completed),
            "response_time_seconds": response_time,
            "llm_time_seconds": round(random.uniform(1, 4), 2),
        })
        history.append({
            "answer": answer, "progress": progress, "criteria": criteria,
            "target_criterion": decision["target_criterion"], "action": decision["action"],
            "hint_type": decision["hint_type"], "hint_level": decision["hint_level"],
            "hint_form": decision["hint_form"], "hint_text": hint_text,
        })

        if completed:
            status = "solved"
            break

        chance = 0.4
        for number in range(len(scores)):
            if scores[number] < 1 and random.random() < chance:
                scores[number] += 0.5
            elif random.random() < 0.2:
                errors[number] = random_error(task)

    database.add_task_result({
        "session_id": session_id,
        "task_id": task["id"],
        "status": status,
        "total_attempts": len(history),
        "total_hints": total_hints,
        "final_progress": history[-1]["progress"],
        "duration_seconds": total_time,
    })


def simulate_test(session_id, task, stage, choices):
    scores = []
    errors = []
    for criterion in task["criteria"]:
        scores.append(random.choice(choices))
        errors.append(random_error(task))
    criteria = build_criteria_state(task["criteria"], make_evaluation(scores, errors, task), None)

    database.add_test_result({
        "session_id": session_id,
        "task_id": task["id"],
        "stage": stage,
        "status": "answered",
        "answer": DEMO_MARK + " відповідь учня",
        "criteria": criteria,
        "progress": calculate_progress(criteria),
        "response_time_seconds": random.randint(20, 120),
    })


def main():
    database.create_tables()

    if database.get_experiment_by_code("DEMO-PLAY") is not None:
        print("Тестові дані вже є в базі. Щоб створити їх заново, видаліть файл adaptive_learning.db")
        return

    random.seed(42)

    task_ids = []
    for task in DEMO_TASKS:
        task_ids.append(database.add_task(task))
    pretest_task_ids = []
    for task in DEMO_PRETEST_TASKS:
        pretest_task_ids.append(database.add_task(task))
    posttest_task_ids = []
    for task in DEMO_POSTTEST_TASKS:
        posttest_task_ids.append(database.add_task(task))

    add_demo_experiment("DEMO-PLAY", DEMO_MARK + " Спробуйте самі", "random_ac", "active",
                        task_ids, pretest_task_ids, posttest_task_ids)

    experiment_id = add_demo_experiment("DEMO-DATA", DEMO_MARK + " Згенеровані результати", "random_ac", "closed",
                                        task_ids, pretest_task_ids, posttest_task_ids)
    tasks = database.get_experiment_tasks(experiment_id)
    pretest_tasks = database.get_experiment_tasks(experiment_id, "pretest")
    posttest_tasks = database.get_experiment_tasks(experiment_id, "posttest")

    for number in range(1, NUMBER_OF_STUDENTS + 1):
        if number % 2 == 0:
            mode = "prompt"
        else:
            mode = "improved"

        participant_code = "DEMO-P" + str(number).zfill(2)
        session_id = database.add_session(participant_code, experiment_id, mode, MODE_VERSIONS[mode])

        for task in pretest_tasks:
            simulate_test(session_id, task, "pretest", [0, 0, 0.5, 1])
        for task in tasks:
            simulate_task(session_id, task, mode)
        for task in posttest_tasks:
            simulate_test(session_id, task, "posttest", [0, 0.5, 1, 1])

        database.finish_session(session_id)

    print("Готово! Створено:")
    print("  - завдань:", len(task_ids) + len(pretest_task_ids) + len(posttest_task_ids))
    print("  - тестування DEMO-PLAY (введіть цей код у кабінеті учня)")
    print("  - тестування DEMO-DATA з результатами", NUMBER_OF_STUDENTS, "демо-учнів (кабінет дослідника)")


main()
