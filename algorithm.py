ALGORITHM_VERSION = "4.0"

MODE_VERSIONS = {"prompt": "3.0", "adaptive": "2.0", "improved": "4.0"}

ERROR_CATEGORIES = {
    "E1": "концептуальна помилка",
    "E2": "фактологічна помилка",
    "E3": "методична помилка",
    "E4": "логічна помилка",
    "E5": "процедурна помилка",
    "E6": "обчислювальна помилка",
    "E7": "інтерпретаційна помилка",
    "E8": "неповнота відповіді",
    "E9": "невизначена помилка",
}

HINT_LEVELS = {
    0: "L0 — допомога не потрібна",
    1: "L1 — загальний напрям думки",
    2: "L2 — вказівка на конкретну ідею або місце помилки",
    3: "L3 — послідовність наступних кроків без обчислень і відповіді",
    4: "L4 — демонстрація окремого кроку без розкриття повного розв'язку",
}

MAX_HINT_LEVEL = 4

HINT_TYPES = [
    "conceptual",
    "factual",
    "methodical",
    "logical",
    "procedural",
    "calculation",
    "interpretation",
    "completion",
    "clarification",
]


ACTION_CONTINUE = 0
ACTION_HINT = 1
ACTION_CHANGE_FORM = 2
ACTION_TEACHER = 3
ACTIONS = {
    ACTION_CONTINUE: "самостійне продовження",
    ACTION_HINT: "підказка",
    ACTION_CHANGE_FORM: "зміна способу пояснення",
    ACTION_TEACHER: "пропозиція звернутися до викладача",
}

PEDAGOGICAL_TYPES = {
    "concept": "нагадування поняття або факту",
    "error": "уточнення помилки",
    "method": "рекомендація методу",
    "question": "уточнювальне запитання",
}

HINT_FORMS = {
    "rule": "правило або означення",
    "example": "інший приклад (не з умови завдання)",
    "analogy": "аналогія зі знайомою ситуацією",
    "questions": "навідні запитання",
}

DETAIL_ERRORS = ["E5", "E8"]

NO_PROGRESS_THRESHOLD = 2


def normalize_weights(weights):
    for weight in weights:
        if weight is None or not weight > 0:
            return [1 / len(weights)] * len(weights)

    total = sum(weights)
    return [weight / total for weight in weights]


def get_weights(criteria):
    return normalize_weights([criterion.get("weight") for criterion in criteria])


def calculate_progress(criteria_state):
    total = 0
    for criterion in criteria_state:
        total += criterion["weight"] * criterion["score"]
    return round(total, 6)


def calculate_delta(current, previous):
    if previous is None:
        return None
    return round(current - previous, 6)


def calculate_priority(weight, score):
    return round(weight * (1 - score), 6)


def calculate_repeat_count(score, error, previous):
    if previous is None:
        return 0

    if score == 1:
        return 0

    if score > previous["score"]:
        return 0

    if error != previous["error"]:
        return 0

    return previous["repeat_count"] + 1


def calculate_no_progress_count(criterion_id, score, previous, previous_decision):
    if previous is None or previous_decision is None:
        return 0

    if previous_decision["target_criterion"] != criterion_id:
        return 0

    if score == 1 or score > previous["score"]:
        return 0

    count = previous.get("no_progress_count", 0)
    if previous_decision["action"] in [ACTION_HINT, ACTION_CHANGE_FORM]:
        return count + 1
    return count


def build_criteria_state(task_criteria, evaluated_criteria, previous_state, previous_decision=None):
    weights = get_weights(task_criteria)
    state = []

    for number in range(len(evaluated_criteria)):
        evaluated = evaluated_criteria[number]
        previous = None
        previous_score = None
        if previous_state is not None:
            previous = previous_state[number]
            previous_score = previous["score"]

        state.append({
            "id": evaluated["id"],
            "weight": weights[number],
            "score": evaluated["score"],
            "delta": calculate_delta(evaluated["score"], previous_score),
            "error": evaluated["error"],
            "priority": calculate_priority(weights[number], evaluated["score"]),
            "repeat_count": calculate_repeat_count(evaluated["score"], evaluated["error"], previous),
            "no_progress_count": calculate_no_progress_count(
                evaluated["id"], evaluated["score"], previous, previous_decision),
            "reason": evaluated.get("reason", ""),
        })

    return state


def select_priority_criterion(criteria_state):
    best = criteria_state[0]
    for criterion in criteria_state:
        if criterion["priority"] > best["priority"]:
            best = criterion
    return best


def is_task_completed(criteria_state):
    return select_priority_criterion(criteria_state)["priority"] == 0


def select_hint_level(repeat_count):
    return min(MAX_HINT_LEVEL, 1 + repeat_count)


def is_teacher_needed(target, previous_target, previous_level):
    return (
        target["repeat_count"] > 0
        and previous_target == target["id"]
        and previous_level == MAX_HINT_LEVEL
    )


def select_hint_type(error_category):
    if error_category == "E1":
        return "conceptual"

    elif error_category == "E2":
        return "factual"

    elif error_category == "E3":
        return "methodical"

    elif error_category == "E4":
        return "logical"

    elif error_category == "E5":
        return "procedural"

    elif error_category == "E6":
        return "calculation"

    elif error_category == "E7":
        return "interpretation"

    elif error_category == "E8":
        return "completion"

    else:
        return "clarification"


def build_student_state(answer, task_criteria, evaluated_criteria, history, max_attempts, detail_requested=False):
    previous = None
    if len(history) > 0:
        previous = history[-1]

    if previous is None:
        criteria = build_criteria_state(task_criteria, evaluated_criteria, None)
        progress = calculate_progress(criteria)
        progress_delta = None
    else:
        criteria = build_criteria_state(task_criteria, evaluated_criteria, previous["criteria"], previous)
        progress = calculate_progress(criteria)
        progress_delta = calculate_delta(progress, previous["progress"])

    short_history = []
    for item in history:
        short_history.append({
            "answer": item["answer"],
            "progress": item["progress"],
            "target_criterion": item["target_criterion"],
            "action": item["action"],
            "hint_type": item["hint_type"],
            "hint_level": item["hint_level"],
            "hint_form": item["hint_form"],
            "hint_text": item["hint_text"],
        })

    return {
        "answer": answer,
        "attempts": len(history) + 1,
        "max_attempts": max_attempts,
        "progress": progress,
        "progress_delta": progress_delta,
        "criteria": criteria,
        "previous_target": previous["target_criterion"] if previous else "",
        "previous_level": previous["hint_level"] if previous else 0,
        "previous_action": previous["action"] if previous else None,
        "previous_form": previous["hint_form"] if previous else "",
        "detail_requested": detail_requested,
        "history": short_history,
    }


def select_hint_with_algorithm(student_state):
    target = select_priority_criterion(student_state["criteria"])

    if is_teacher_needed(target, student_state["previous_target"], student_state["previous_level"]):
        hint_type = "teacher"
        hint_level = 0
        action = ACTION_TEACHER
    else:
        hint_type = select_hint_type(target["error"])
        hint_level = select_hint_level(target["repeat_count"])
        action = ACTION_HINT

    reason = (
        "P=" + str(round(student_state["progress"], 2)) +
        ", dP=" + str(student_state["progress_delta"]) +
        ", i*=" + target["id"] +
        ", Dmax=" + str(round(target["priority"], 2)) +
        ", error=" + target["error"] +
        ", r=" + str(target["repeat_count"]) +
        ", l=" + str(hint_level)
    )

    return {
        "action": action,
        "hint_form": "",
        "hint_type": hint_type,
        "hint_level": hint_level,
        "target_criterion": target["id"],
        "reason": reason,
    }


def select_pedagogical_type(error_category):
    if error_category in ["E1", "E2"]:
        return "concept"
    if error_category in ["E3", "E5", "E8"]:
        return "method"
    if error_category in ["E4", "E6", "E7"]:
        return "error"
    return "question"


def select_next_form(form):
    forms = list(HINT_FORMS)
    if form not in forms:
        return forms[0]
    return forms[(forms.index(form) + 1) % len(forms)]


def was_form_changed(student_state, target):
    count = target["no_progress_count"]
    for item in reversed(student_state["history"]):
        if count == 0 or item["target_criterion"] != target["id"]:
            break
        if item["action"] == ACTION_CHANGE_FORM:
            return True
        if item["action"] == ACTION_HINT:
            count -= 1
    return False


def select_action(student_state, teacher_requested=False):
    target = select_priority_criterion(student_state["criteria"])
    is_new_target = student_state["previous_target"] != target["id"]
    level = max(1, student_state["previous_level"])
    form = student_state["previous_form"] or "rule"
    if is_new_target:
        level = 1
        form = "rule"

    no_progress = target["no_progress_count"] >= NO_PROGRESS_THRESHOLD

    if teacher_requested:
        rule = "Учень попросив допомогу вчителя"
        action = ACTION_TEACHER

    elif is_new_target:
        rule = "Новий цільовий критерій: початкова підказка"
        action = ACTION_HINT

    elif target["delta"] > 0:
        level = max(1, level - 1)
        if student_state["detail_requested"]:
            rule = "Є прогрес, учень просить підказку: рівень на 1 менший"
            action = ACTION_HINT
        else:
            rule = "Є прогрес: рівень на 1 менший, самостійне продовження"
            action = ACTION_CONTINUE

    elif no_progress and was_form_changed(student_state, target):
        rule = "Немає прогресу навіть після альтернативного пояснення"
        action = ACTION_TEACHER

    elif no_progress:
        rule = "Стійко немає прогресу: змінюємо спосіб пояснення"
        action = ACTION_CHANGE_FORM
        form = select_next_form(form)

    elif student_state["detail_requested"] or target["error"] in DETAIL_ERRORS:
        rule = "Бракує конкретики: рівень на 1 більший"
        action = ACTION_HINT
        level = min(MAX_HINT_LEVEL, level + 1)

    elif target["repeat_count"] > 0 and target["no_progress_count"] > 0:
        rule = "Помилка повторилася після підказки: змінюємо спосіб пояснення"
        action = ACTION_CHANGE_FORM
        form = select_next_form(form)

    else:
        rule = "Інший випадок: рівень без змін"
        action = ACTION_HINT

    return {
        "action": action,
        "target_criterion": target["id"],
        "hint_type": select_pedagogical_type(target["error"]),
        "hint_level": level,
        "hint_form": form,
        "reason": (
            rule + " [i*=" + target["id"] + ", D=" + str(round(target["priority"], 2)) +
            ", dx=" + str(target["delta"]) + ", error=" + target["error"] +
            ", r=" + str(target["repeat_count"]) + ", s=" + str(target["no_progress_count"]) + "]"
        ),
    }
