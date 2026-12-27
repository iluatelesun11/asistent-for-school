from algorithm import HINT_LEVELS, build_student_state
from demo_tasks import DEMO_TASKS

TASK = DEMO_TASKS[0]

CORRECT = (1, "")


def attempt(answer, c1, c2, c3, decision=None):
    return {"answer": answer, "marks": [c1, c2, c3], "decision": decision}


WRONG_UNITS = attempt("v = 36 / 2 = 18 м/с", CORRECT, CORRECT, (0, "E3"), ("C3", 1, 1, "rule"))

CONTROL_STATES = [
    {
        "title": "1. Перша спроба з помилкою",
        "attempts": [attempt("v = 36 / 2 = 18 м/с", CORRECT, CORRECT, (0, "E3"))],
        "expected": ("C3", 1, 1, "rule"),
    },
    {
        "title": "2. Є прогрес за цільовим критерієм",
        "attempts": [
            attempt("v = 36 / 2 = 18 м/с", CORRECT, CORRECT, (0, "E3"), ("C3", 1, 3, "rule")),
            attempt("18 км/год, треба помножити на 1000", CORRECT, CORRECT, (0.5, "E5")),
        ],
        "expected": ("C3", 0, 2, "rule"),
    },
    {
        "title": "3. Та сама помилка після підказки",
        "attempts": [WRONG_UNITS, attempt("18 м/с", CORRECT, CORRECT, (0, "E3"))],
        "expected": ("C3", 2, 1, "example"),
    },
    {
        "title": "4. Пропущено крок, бракує конкретики",
        "attempts": [WRONG_UNITS, attempt("18 * 1000 = 18000 м/с", CORRECT, CORRECT, (0, "E5"))],
        "expected": ("C3", 1, 2, "rule"),
    },
    {
        "title": "5. Інша помилка без прогресу",
        "attempts": [WRONG_UNITS, attempt("18 * 1000 / 3600 = 50 м/с", CORRECT, CORRECT, (0, "E6"))],
        "expected": ("C3", 1, 1, "rule"),
    },
    {
        "title": "6. Учень просить детальнішу підказку",
        "attempts": [WRONG_UNITS, attempt("18 * 1000 / 3600 = 50 м/с", CORRECT, CORRECT, (0, "E6"))],
        "detail_requested": True,
        "expected": ("C3", 1, 2, "rule"),
    },
    {
        "title": "7. Немає прогресу після альтернативного пояснення",
        "attempts": [
            WRONG_UNITS,
            attempt("18 м/с", CORRECT, CORRECT, (0, "E3"), ("C3", 2, 1, "example")),
            attempt("Все одно 18 м/с", CORRECT, CORRECT, (0, "E3")),
        ],
        "expected": ("C3", 3, 1, "example"),
    },
    {
        "title": "8. Попередній критерій виконано, залишився інший",
        "attempts": [
            attempt("5", (0, "E8"), (0, "E8"), (0.5, "E8"), ("C1", 1, 3, "example")),
            attempt("v = s / t, 5 м/с", CORRECT, (0, "E8"), CORRECT),
        ],
        "expected": ("C2", 1, 1, "rule"),
    },
    {
        "title": "9. Учень просить допомогу вчителя",
        "attempts": [attempt("Не знаю", (0, "E1"), (0, "E8"), (0, "E8"))],
        "teacher_requested": True,
        "expected": ("C3", 3, 1, "rule"),
    },
    {
        "title": "10. Різні помилки, стійко немає прогресу",
        "attempts": [
            WRONG_UNITS,
            attempt("18 * 1000 / 3600 = 50 м/с", CORRECT, CORRECT, (0, "E6"), ("C3", 1, 1, "rule")),
            attempt("18 м/с", CORRECT, CORRECT, (0, "E3")),
        ],
        "expected": ("C3", 2, 1, "example"),
    },
    {
        "title": "11. Є прогрес, але учень просить підказку",
        "attempts": [
            attempt("v = 36 / 2 = 18 м/с", CORRECT, CORRECT, (0, "E3"), ("C3", 1, 3, "rule")),
            attempt("18 км/год, треба помножити на 1000", CORRECT, CORRECT, (0.5, "E5")),
        ],
        "detail_requested": True,
        "expected": ("C3", 1, 2, "rule"),
    },
    {
        "title": "12. Повторно пропущено крок: спочатку більше деталей",
        "attempts": [
            attempt("18 * 1000 = 18000 м/с", CORRECT, CORRECT, (0, "E5"), ("C3", 1, 1, "rule")),
            attempt("18000 м/с", CORRECT, CORRECT, (0, "E5")),
        ],
        "expected": ("C3", 1, 2, "rule"),
    },
    {
        "title": "13. Бракує конкретики на найвищому рівні",
        "attempts": [
            attempt("18 * 1000 = 18000 м/с", CORRECT, CORRECT, (0, "E5"), ("C3", 1, 4, "rule")),
            attempt("18000 м/с", CORRECT, CORRECT, (0, "E5")),
        ],
        "expected": ("C3", 1, 4, "rule"),
    },
    {
        "title": "14. Рівні пріоритети: перший критерій за порядком викладача",
        "attempts": [attempt("5 м/с", (0, "E8"), (0, "E8"), CORRECT)],
        "expected": ("C1", 1, 1, "rule"),
    },
]
for control_state in CONTROL_STATES:
    control_state.setdefault("detail_requested", False)
    control_state.setdefault("teacher_requested", False)


def build_control_state(control_state):
    history = []
    for item in control_state["attempts"]:
        evaluated = []
        for number in range(len(item["marks"])):
            evaluated.append({"id": TASK["criteria"][number]["id"],
                              "score": item["marks"][number][0], "error": item["marks"][number][1]})

        state = build_student_state(item["answer"], TASK["criteria"], evaluated, history,
                                    5, control_state["detail_requested"])
        if item["decision"] is None:
            return state

        target, action, level, form = item["decision"]
        history.append({
            "answer": item["answer"], "progress": state["progress"], "criteria": state["criteria"],
            "target_criterion": target, "action": action, "hint_type": "method",
            "hint_level": level, "hint_form": form,
            "hint_text": "(контрольна підказка, " + HINT_LEVELS[level] + ")",
        })
