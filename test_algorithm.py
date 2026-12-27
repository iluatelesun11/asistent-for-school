from algorithm import (
    build_criteria_state,
    build_student_state,
    calculate_delta,
    calculate_no_progress_count,
    calculate_priority,
    calculate_progress,
    calculate_repeat_count,
    get_weights,
    is_task_completed,
    normalize_weights,
    select_action,
    select_hint_level,
    select_hint_type,
    select_hint_with_algorithm,
    select_next_form,
    select_priority_criterion,
)
from control_states import CONTROL_STATES, build_control_state
from llm import check_decision, check_evaluation

assert normalize_weights([2, 1, 1]) == [0.5, 0.25, 0.25]
assert normalize_weights([1, 0]) == [0.5, 0.5]
assert normalize_weights([1, float("nan")]) == [0.5, 0.5]
assert get_weights([{"id": "C1"}, {"id": "C2"}]) == [0.5, 0.5]

assert calculate_progress([{"weight": 0.5, "score": 1}, {"weight": 0.3, "score": 0.5}, {"weight": 0.2, "score": 0}]) == 0.65
assert calculate_progress([{"weight": 1 / 3, "score": 1}] * 3) == 1

assert calculate_delta(0.75, 0.5) == 0.25
assert calculate_delta(0.5, 0.75) == -0.25
assert calculate_delta(0.5, None) is None

assert calculate_priority(0.4, 0.5) == 0.2
assert calculate_priority(0.4, 1) == 0

before = {"score": 0.5, "error": "E3", "repeat_count": 1}
assert calculate_repeat_count(0, "E3", None) == 0
assert calculate_repeat_count(0.5, "E3", before) == 2
assert calculate_repeat_count(0, "E3", before) == 2
assert calculate_repeat_count(1, "", before) == 0
assert calculate_repeat_count(0.5, "E6", before) == 0
assert calculate_repeat_count(0.5, "E3", {"score": 0, "error": "E3", "repeat_count": 2}) == 0

assert [select_hint_level(r) for r in range(6)] == [1, 2, 3, 4, 4, 4]

assert select_hint_type("E3") == "methodical"
assert select_hint_type("E8") == "completion"
assert select_hint_type("E9") == "clarification"

TASK_CRITERIA = [{"id": "C1", "weight": 0.2}, {"id": "C2", "weight": 0.8}]


def run_attempts(attempts):
    decisions = []
    criteria = None
    progress = None
    target = ""
    level = 0
    for attempt in attempts:
        evaluated = []
        for number in range(len(attempt)):
            evaluated.append({"id": TASK_CRITERIA[number]["id"],
                              "score": attempt[number][0], "error": attempt[number][1]})
        criteria = build_criteria_state(TASK_CRITERIA, evaluated, criteria)
        new_progress = calculate_progress(criteria)
        decision = select_hint_with_algorithm({
            "progress": new_progress,
            "progress_delta": calculate_delta(new_progress, progress),
            "criteria": criteria,
            "previous_target": target,
            "previous_level": level,
        })
        progress = new_progress
        target = decision["target_criterion"]
        level = decision["hint_level"]
        decisions.append((target, decision["hint_type"], level))
    return decisions


state = build_criteria_state(TASK_CRITERIA, [
    {"id": "C1", "score": 0, "error": "E2"}, {"id": "C2", "score": 0.5, "error": "E6"}], None)
assert select_priority_criterion(state)["id"] == "C2"
assert is_task_completed(state) is False

state = build_criteria_state(TASK_CRITERIA, [
    {"id": "C1", "score": 1, "error": ""}, {"id": "C2", "score": 1, "error": ""}], None)
assert is_task_completed(state) is True

same = [(1, ""), (0, "E3")]
assert run_attempts([same] * 5) == [
    ("C2", "methodical", 1), ("C2", "methodical", 2), ("C2", "methodical", 3),
    ("C2", "methodical", 4), ("C2", "teacher", 0)]

assert run_attempts([same, same, [(1, ""), (0.5, "E3")]])[-1] == ("C2", "methodical", 1)

assert run_attempts([same, same, [(1, ""), (0, "E6")]])[-1] == ("C2", "calculation", 1)

both = [(0, "E2"), (0, "E3")]
assert run_attempts([both] * 4 + [[(0, "E2"), (1, "")]])[-1] == ("C1", "factual", 4)

for scenario in CONTROL_STATES:
    state = build_control_state(scenario)
    decision = select_action(state, scenario["teacher_requested"])
    actual = (decision["target_criterion"], decision["action"], decision["hint_level"], decision["hint_form"])
    assert actual == scenario["expected"], scenario["title"] + ": " + str(actual)



def run_improved(errors, scores=None):
    history = []
    decisions = []
    for number in range(len(errors)):
        score = scores[number] if scores else 0
        state = build_student_state("відповідь", [{"id": "C1", "weight": 1}],
                                    [{"id": "C1", "score": score, "error": errors[number]}], history, 10)
        decision = select_action(state)
        assert decision == select_action(state)
        decisions.append((decision["action"], decision["hint_level"], decision["hint_form"]))
        history.append(dict(decision, answer="відповідь", progress=state["progress"],
                            criteria=state["criteria"], hint_text=""))
    return decisions


assert run_improved(["E3"] * 3) == [(1, 1, "rule"), (2, 1, "example"), (3, 1, "example")]

assert run_improved(["E3", "E6", "E3", "E6"]) == [
    (1, 1, "rule"), (1, 1, "rule"), (2, 1, "example"), (3, 1, "example")]

assert run_improved(["E5"] * 4) == [
    (1, 1, "rule"), (1, 2, "rule"), (2, 2, "example"), (3, 2, "example")]

assert run_improved(["E3"] * 5, [0, 0, 0, 0, 0.5])[2:] == [
    (3, 1, "example"), (3, 1, "example"), (0, 1, "example")]

state = build_control_state(CONTROL_STATES[4])
target = select_priority_criterion(state["criteria"])
assert (target["repeat_count"], target["no_progress_count"]) == (0, 1)

before = {"score": 0.5, "error": "E3", "repeat_count": 0, "no_progress_count": 0}
assert calculate_no_progress_count("C1", 0.5, before, {"target_criterion": "C1", "action": 0}) == 0
assert calculate_no_progress_count("C1", 0.5, before, {"target_criterion": "C1", "action": 1}) == 1
assert calculate_no_progress_count("C1", 0.5, before, {"target_criterion": "C2", "action": 1}) == 0
assert calculate_no_progress_count("C1", 1, before, {"target_criterion": "C1", "action": 1}) == 0

assert select_next_form("rule") == "example"
assert select_next_form("questions") == "rule"

fixed = check_decision({"action": 9, "hint_level": "x", "hint_form": "?", "target_criterion": "C9"}, state)
assert (fixed["action"], fixed["hint_level"], fixed["hint_form"], fixed["target_criterion"]) == (3, 2, "rule", "C1")

task_criteria = [{"id": "C1"}, {"id": "C2"}]

try:
    check_evaluation({"criteria": [{"id": "C1", "score": 1}]}, task_criteria)
    raise SystemExit("Мала бути помилка")
except Exception as error:
    assert "C2" in str(error)

try:
    check_evaluation({"criteria": [{"id": "C1", "score": 0.7}, {"id": "C2", "score": 1}]}, task_criteria)
    raise SystemExit("Мала бути помилка")
except Exception as error:
    assert "0.7" in str(error)

result = check_evaluation(
    {"criteria": [{"id": "C1", "score": "0.5", "error": "X1"}, {"id": "C2", "score": 1, "error": "E8"}]},
    task_criteria,
)
assert result["criteria"][0]["score"] == 0.5
assert result["criteria"][0]["error"] == "E9"
assert result["criteria"][1]["error"] == ""
assert result["error_categories"] == ["E9"]

print("Усі перевірки пройдено!")
