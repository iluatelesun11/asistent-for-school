import json
import random

import pandas as pd
from scipy.stats import mannwhitneyu, ttest_ind

import database
from algorithm import (
    ACTION_CHANGE_FORM,
    ACTION_CONTINUE,
    ACTION_HINT,
    ACTION_TEACHER,
    ACTIONS,
    build_student_state,
    is_task_completed,
    select_action,
    select_hint_with_algorithm,
)
from control_states import CONTROL_STATES, TASK, build_control_state
from llm import generate_hint, select_hint_with_llm

APPROACHES = {
    "A": "LLM за промптом",
    "B": "Початковий алгоритм",
    "C": "Удосконалений алгоритм",
}


def calculate_gains(sessions, tests, pretest_count, posttest_count):
    rows = []
    for session in sessions.to_dict("records"):
        answers = tests[tests["session_id"] == session["id"]]
        before = answers[answers["stage"] == "pretest"]["progress"]
        after = answers[answers["stage"] == "posttest"]["progress"]
        if len(before) < pretest_count or len(after) < posttest_count:
            continue

        row = {
            "Учасник": session["participant_code"],
            "Режим": session["assigned_mode"],
            "P після, %": after.mean() * 100,
        }
        if pretest_count > 0:
            row["P до, %"] = before.mean() * 100
            row["G"] = row["P після, %"] - row["P до, %"]
        rows.append(row)
    return pd.DataFrame(rows, columns=["Учасник", "Режим", "P до, %", "P після, %", "G"])


def compare_groups(first, second):
    interval = ttest_ind(second, first, equal_var=False).confidence_interval(0.95)
    test = mannwhitneyu(second, first, alternative="two-sided")
    return {
        "difference": sum(second) / len(second) - sum(first) / len(first),
        "low": interval.low,
        "high": interval.high,
        "p_value": test.pvalue,
        "effect": 2 * test.statistic / (len(first) * len(second)) - 1,
    }


def get_action(row):
    if not pd.isna(row["action"]):
        return int(row["action"])
    if row["hint_type"] == "teacher":
        return ACTION_TEACHER
    if row["hint_text"] != "":
        return ACTION_HINT
    return None


def calculate_action_results(attempts):
    counts = {}
    for _, group in attempts[attempts["algorithm_version"] != "1.0"].groupby(["session_id", "task_id"]):
        rows = group.sort_values("attempt_number").to_dict("records")
        for number in range(len(rows) - 1):
            action = get_action(rows[number])
            if action is None:
                continue
            for criterion in json.loads(rows[number + 1]["criteria_json"]):
                if criterion["id"] == rows[number]["target_criterion"]:
                    key = (rows[number]["assigned_mode"], action)
                    counts.setdefault(key, [0, 0])
                    counts[key][0] += 1
                    if criterion["delta"] is not None and criterion["delta"] > 0:
                        counts[key][1] += 1

    result = []
    for mode, action in sorted(counts):
        total, improved = counts[(mode, action)]
        result.append({
            "Режим": mode,
            "Навчальна дія": ACTIONS[action],
            "Наступних спроб": total,
            "З покращенням, %": round(improved / total * 100, 1),
        })
    return pd.DataFrame(result)


def compare_with_teachers(answers, teacher_scores):
    llm_scores = {}
    for answer in answers:
        for criterion in answer["criteria"]:
            key = (answer["source"], answer["record_id"], criterion["id"])
            llm_scores[key] = (criterion["score"], criterion["error"], answer["answer"])

    rows = []
    for item in teacher_scores:
        key = (item["source"], item["record_id"], item["criterion_id"])
        if key not in llm_scores:
            continue
        score, error, answer = llm_scores[key]
        rows.append({
            "Викладач": item["rater"],
            "Відповідь": answer,
            "Критерій": item["criterion_id"],
            "Оцінка викладача": item["score"],
            "Оцінка LLM": score,
            "Помилка (викладач)": item["error"],
            "Помилка (LLM)": error,
        })
    return pd.DataFrame(rows)


def calculate_validation(table):
    difference = (table["Оцінка викладача"] - table["Оцінка LLM"]).abs()
    both_errors = table[(table["Помилка (викладач)"] != "") & (table["Помилка (LLM)"] != "")]
    error_match = None
    if len(both_errors) > 0:
        error_match = (both_errors["Помилка (викладач)"] == both_errors["Помилка (LLM)"]).mean() * 100
    return {
        "count": len(table),
        "mae": difference.mean(),
        "exact": (difference == 0).mean() * 100,
        "error_match": error_match,
    }


def get_control_cases():
    cases = []
    for item in CONTROL_STATES:
        state = build_control_state(item)
        state["teacher_requested"] = item["teacher_requested"]
        cases.append({"title": item["title"], "task": TASK, "state": state})
    return cases


def get_recorded_cases(limit):
    attempts = database.get_attempts_dataframe()
    attempts = attempts[attempts["algorithm_version"] != "1.0"]
    attempts = attempts[~attempts["answer"].str.startswith("[ДЕМО]")]

    cases = []
    for (_, task_id), group in attempts.groupby(["session_id", "task_id"]):
        task = database.get_task(int(task_id))
        history = []
        for row in group.sort_values("attempt_number").to_dict("records"):
            state = build_student_state(row["answer"], task["criteria"], json.loads(row["criteria_json"]),
                                        history, 5, row["detail_requested"] == 1)
            state["teacher_requested"] = False
            if not is_task_completed(state["criteria"]):
                cases.append({
                    "title": "Відповідь №" + str(row["id"]) + ", спроба " + str(row["attempt_number"]),
                    "task": task, "state": state,
                })
            history.append({
                "answer": row["answer"], "progress": state["progress"], "criteria": state["criteria"],
                "target_criterion": row["target_criterion"], "action": get_action(row),
                "hint_type": row["hint_type"], "hint_level": int(row["hint_level"]),
                "hint_form": row["hint_form"] or "", "hint_text": row["hint_text"],
            })

    random.Random(42).shuffle(cases)
    return cases[:limit]


def compare_approaches(case, use_llm):
    state = case["state"]
    decisions = {
        "B": select_hint_with_algorithm(state),
        "C": select_action(state, state["teacher_requested"]),
    }
    if use_llm:
        decisions["A"] = select_hint_with_llm(state)

    rows = []
    for approach in sorted(decisions):
        decision = decisions[approach]
        text = ""
        if use_llm and decision["action"] in [ACTION_HINT, ACTION_CHANGE_FORM]:
            text = generate_hint(case["task"], state, decision)
        elif decision["action"] == ACTION_CONTINUE:
            text = "(учневі пропонують продовжити самостійно)"
        elif decision["action"] == ACTION_TEACHER:
            text = "(учневі пропонують звернутися до вчителя)"

        previous_hints = [item["hint_text"] for item in state["history"] if item["hint_text"] != ""]
        rows.append({
            "Стан": case["title"],
            "Підхід": approach,
            "Дія": ACTIONS[decision["action"]],
            "Критерій": decision["target_criterion"],
            "Рівень": decision["hint_level"],
            "Форма": decision["hint_form"],
            "Текст": text,
            "Причина": decision["reason"],
            "Умова": case["task"]["question"],
            "Відповідь учня": state["answer"],
            "Попередні підказки": " | ".join(previous_hints),
        })
    return rows


def make_expert_tables(rows):
    shuffled = rows.copy()
    random.shuffle(shuffled)
    expert = []
    key = []
    for number in range(len(shuffled)):
        row = shuffled[number]
        expert.append({
            "№": number + 1,
            "Умова": row["Умова"],
            "Попередні підказки": row["Попередні підказки"],
            "Відповідь учня": row["Відповідь учня"],
            "Дія": row["Дія"],
            "Текст": row["Текст"],
            "Доречність дії (1–5)": "",
            "Доречність тексту (1–5)": "",
            "Розкрито відповідь (так/ні)": "",
        })
        key.append({"№": number + 1, "Стан": row["Стан"], "Підхід": row["Підхід"]})
    return pd.DataFrame(expert), pd.DataFrame(key)
