import json
import os
import sqlite3
from datetime import datetime

import pandas as pd

DATABASE_FILE = os.path.join(os.path.dirname(__file__), "adaptive_learning.db")


def get_connection():
    connection = sqlite3.connect(DATABASE_FILE)
    connection.row_factory = sqlite3.Row
    return connection


def now_text():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def run_query(sql, params=()):
    connection = get_connection()
    cursor = connection.execute(sql, params)
    connection.commit()
    new_id = cursor.lastrowid
    connection.close()
    return new_id


def fetch_all(sql, params=()):
    connection = get_connection()
    rows = connection.execute(sql, params).fetchall()
    connection.close()

    result = []
    for row in rows:
        result.append(dict(row))
    return result


def fetch_dataframe(sql):
    connection = get_connection()
    table = pd.read_sql_query(sql, connection)
    connection.close()
    return table


def create_tables():
    connection = get_connection()
    connection.executescript("""
        CREATE TABLE IF NOT EXISTS tasks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT,
            subject TEXT,
            grade TEXT,
            topic TEXT,
            difficulty TEXT,
            question TEXT,
            reference_answer TEXT,
            teacher_notes TEXT,
            criteria_json TEXT,
            typical_errors_json TEXT,
            alternative_answers_json TEXT,
            hint_guidelines_json TEXT,
            answer_restrictions_json TEXT,
            status TEXT,
            created_at TEXT
        );

        CREATE TABLE IF NOT EXISTS experiments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            code TEXT UNIQUE,
            title TEXT,
            description TEXT,
            subject TEXT,
            grade TEXT,
            mode TEXT,
            max_attempts INTEGER,
            status TEXT,
            model_name TEXT,
            algorithm_version TEXT,
            created_at TEXT
        );

        CREATE TABLE IF NOT EXISTS experiment_tasks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            experiment_id INTEGER,
            task_id INTEGER,
            task_order INTEGER
        );

        CREATE TABLE IF NOT EXISTS sessions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            participant_code TEXT,
            experiment_id INTEGER,
            assigned_mode TEXT,
            started_at TEXT,
            finished_at TEXT,
            status TEXT
        );

        CREATE TABLE IF NOT EXISTS attempts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id INTEGER,
            task_id INTEGER,
            attempt_number INTEGER,
            answer TEXT,
            criteria_json TEXT,
            error_categories_json TEXT,
            progress REAL,
            progress_delta REAL,
            repeated_error INTEGER,
            hint_type TEXT,
            hint_level INTEGER,
            hint_text TEXT,
            decision_reason TEXT,
            is_correct INTEGER,
            response_time_seconds REAL,
            llm_time_seconds REAL,
            created_at TEXT
        );

        CREATE TABLE IF NOT EXISTS task_results (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id INTEGER,
            task_id INTEGER,
            status TEXT,
            total_attempts INTEGER,
            total_hints INTEGER,
            final_progress REAL,
            duration_seconds REAL
        );

        CREATE TABLE IF NOT EXISTS test_results (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id INTEGER,
            task_id INTEGER,
            stage TEXT,
            status TEXT,
            answer TEXT,
            criteria_json TEXT,
            progress REAL,
            response_time_seconds REAL,
            created_at TEXT,
            UNIQUE (session_id, task_id)
        );

        CREATE TABLE IF NOT EXISTS teacher_requests (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id INTEGER,
            task_id INTEGER,
            attempt_id INTEGER,
            created_at TEXT
        );

        CREATE TABLE IF NOT EXISTS teacher_scores (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            rater TEXT,
            source TEXT,
            record_id INTEGER,
            criterion_id TEXT,
            score REAL,
            error TEXT,
            created_at TEXT,
            UNIQUE (rater, source, record_id, criterion_id)
        );
    """)
    add_column_if_missing(connection, "sessions", "algorithm_version", "TEXT")
    add_column_if_missing(connection, "attempts", "target_criterion", "TEXT")
    add_column_if_missing(connection, "attempts", "action", "INTEGER")
    add_column_if_missing(connection, "attempts", "hint_form", "TEXT")
    add_column_if_missing(connection, "attempts", "detail_requested", "INTEGER")
    add_column_if_missing(connection, "experiment_tasks", "stage", "TEXT DEFAULT 'training'")
    connection.commit()
    connection.close()


def add_column_if_missing(connection, table, column, column_type):
    columns = [row["name"] for row in connection.execute("PRAGMA table_info(" + table + ")")]
    if column not in columns:
        connection.execute("ALTER TABLE " + table + " ADD COLUMN " + column + " " + column_type)


def task_from_row(row):
    task = dict(row)
    task["criteria"] = json.loads(row["criteria_json"])
    task["typical_errors"] = json.loads(row["typical_errors_json"])
    task["alternative_answers"] = json.loads(row["alternative_answers_json"])
    task["hint_guidelines"] = json.loads(row["hint_guidelines_json"])
    task["answer_restrictions"] = json.loads(row["answer_restrictions_json"])
    return task


def add_task(task):
    return run_query(
        """INSERT INTO tasks (title, subject, grade, topic, difficulty, question,
           reference_answer, teacher_notes, criteria_json, typical_errors_json,
           alternative_answers_json, hint_guidelines_json, answer_restrictions_json,
           status, created_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            task["title"], task["subject"], task["grade"], task["topic"],
            task["difficulty"], task["question"], task["reference_answer"],
            task["teacher_notes"],
            json.dumps(task["criteria"], ensure_ascii=False),
            json.dumps(task["typical_errors"], ensure_ascii=False),
            json.dumps(task["alternative_answers"], ensure_ascii=False),
            json.dumps(task["hint_guidelines"], ensure_ascii=False),
            json.dumps(task["answer_restrictions"], ensure_ascii=False),
            task["status"], now_text(),
        ),
    )


def update_task(task_id, task):
    run_query(
        """UPDATE tasks SET title = ?, subject = ?, grade = ?, topic = ?, difficulty = ?,
           question = ?, reference_answer = ?, teacher_notes = ?, criteria_json = ?,
           typical_errors_json = ?, alternative_answers_json = ?, hint_guidelines_json = ?,
           answer_restrictions_json = ?, status = ?
           WHERE id = ?""",
        (
            task["title"], task["subject"], task["grade"], task["topic"],
            task["difficulty"], task["question"], task["reference_answer"],
            task["teacher_notes"],
            json.dumps(task["criteria"], ensure_ascii=False),
            json.dumps(task["typical_errors"], ensure_ascii=False),
            json.dumps(task["alternative_answers"], ensure_ascii=False),
            json.dumps(task["hint_guidelines"], ensure_ascii=False),
            json.dumps(task["answer_restrictions"], ensure_ascii=False),
            task["status"], task_id,
        ),
    )


def get_all_tasks():
    rows = fetch_all("SELECT * FROM tasks ORDER BY id")
    tasks = []
    for row in rows:
        tasks.append(task_from_row(row))
    return tasks


def get_task(task_id):
    rows = fetch_all("SELECT * FROM tasks WHERE id = ?", (task_id,))
    if len(rows) == 0:
        return None
    return task_from_row(rows[0])


def copy_task(task_id):
    task = get_task(task_id)
    task["title"] = task["title"] + " (копія)"
    task["status"] = "draft"
    return add_task(task)


def is_task_used(task_id):
    rows = fetch_all("SELECT id FROM experiment_tasks WHERE task_id = ?", (task_id,))
    return len(rows) > 0


def add_experiment(experiment, task_ids, pretest_task_ids=(), posttest_task_ids=()):
    experiment_id = run_query(
        """INSERT INTO experiments (code, title, description, subject, grade, mode,
           max_attempts, status, model_name, algorithm_version, created_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            experiment["code"], experiment["title"], experiment["description"],
            experiment["subject"], experiment["grade"], experiment["mode"],
            experiment["max_attempts"], experiment["status"],
            experiment["model_name"], experiment["algorithm_version"], now_text(),
        ),
    )

    stages = [("pretest", pretest_task_ids), ("training", task_ids), ("posttest", posttest_task_ids)]
    for stage, stage_task_ids in stages:
        order = 1
        for task_id in stage_task_ids:
            run_query(
                "INSERT INTO experiment_tasks (experiment_id, task_id, task_order, stage) VALUES (?, ?, ?, ?)",
                (experiment_id, task_id, order, stage),
            )
            order += 1

    return experiment_id


def get_all_experiments():
    return fetch_all("SELECT * FROM experiments ORDER BY id")


def get_experiment_by_code(code):
    rows = fetch_all("SELECT * FROM experiments WHERE code = ?", (code,))
    if len(rows) == 0:
        return None
    return rows[0]


def update_experiment_status(experiment_id, status):
    run_query("UPDATE experiments SET status = ? WHERE id = ?", (status, experiment_id))


def get_experiment_tasks(experiment_id, stage="training"):
    rows = fetch_all(
        """SELECT tasks.* FROM tasks
           JOIN experiment_tasks ON experiment_tasks.task_id = tasks.id
           WHERE experiment_tasks.experiment_id = ? AND experiment_tasks.stage = ?
           ORDER BY experiment_tasks.task_order""",
        (experiment_id, stage),
    )
    tasks = []
    for row in rows:
        tasks.append(task_from_row(row))
    return tasks


def add_session(participant_code, experiment_id, assigned_mode, algorithm_version):
    return run_query(
        """INSERT INTO sessions (participant_code, experiment_id, assigned_mode, started_at, status,
           algorithm_version)
           VALUES (?, ?, ?, ?, ?, ?)""",
        (participant_code, experiment_id, assigned_mode, now_text(), "started", algorithm_version),
    )


def get_session_modes(experiment_id):
    rows = fetch_all(
        "SELECT assigned_mode FROM sessions WHERE experiment_id = ? ORDER BY id",
        (experiment_id,),
    )
    modes = []
    for row in rows:
        modes.append(row["assigned_mode"])
    return modes


def finish_session(session_id):
    run_query(
        "UPDATE sessions SET status = ?, finished_at = ? WHERE id = ?",
        ("finished", now_text(), session_id),
    )


def add_attempt(attempt):
    return run_query(
        """INSERT INTO attempts (session_id, task_id, attempt_number, answer, criteria_json,
           error_categories_json, progress, progress_delta, repeated_error, hint_type,
           hint_level, hint_text, decision_reason, is_correct, response_time_seconds,
           llm_time_seconds, created_at, target_criterion, action, hint_form,
           detail_requested)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            attempt["session_id"], attempt["task_id"], attempt["attempt_number"],
            attempt["answer"],
            json.dumps(attempt["criteria"], ensure_ascii=False),
            json.dumps(attempt["error_categories"], ensure_ascii=False),
            attempt["progress"], attempt["progress_delta"], attempt["repeated_error"],
            attempt["hint_type"], attempt["hint_level"], attempt["hint_text"],
            attempt["decision_reason"], attempt["is_correct"],
            attempt["response_time_seconds"], attempt["llm_time_seconds"], now_text(),
            attempt["target_criterion"], attempt["action"], attempt["hint_form"],
            int(attempt["detail_requested"]),
        ),
    )


def add_task_result(result):
    return run_query(
        """INSERT INTO task_results (session_id, task_id, status, total_attempts,
           total_hints, final_progress, duration_seconds)
           VALUES (?, ?, ?, ?, ?, ?, ?)""",
        (
            result["session_id"], result["task_id"], result["status"],
            result["total_attempts"], result["total_hints"],
            result["final_progress"], result["duration_seconds"],
        ),
    )


def add_test_result(result):
    return run_query(
        """INSERT INTO test_results (session_id, task_id, stage, status, answer, criteria_json,
           progress, response_time_seconds, created_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            result["session_id"], result["task_id"], result["stage"], result["status"], result["answer"],
            json.dumps(result["criteria"], ensure_ascii=False),
            result["progress"], result["response_time_seconds"], now_text(),
        ),
    )


def add_teacher_request(session_id, task_id, attempt_id):
    return run_query(
        "INSERT INTO teacher_requests (session_id, task_id, attempt_id, created_at) VALUES (?, ?, ?, ?)",
        (session_id, task_id, attempt_id, now_text()),
    )


def get_teacher_requests():
    return fetch_all("""
        SELECT requests.created_at, sessions.id AS session_id, sessions.assigned_mode,
               attempts.answer, attempts.criteria_json, attempts.target_criterion,
               sessions.participant_code, experiments.title AS experiment_title,
               tasks.title AS task_title, tasks.question, tasks.criteria_json AS task_criteria_json
        FROM (
            SELECT session_id, task_id, attempt_id, created_at FROM teacher_requests
            UNION ALL
            SELECT session_id, task_id, id, created_at FROM attempts WHERE hint_type = 'teacher'
        ) AS requests
        LEFT JOIN attempts ON requests.attempt_id = attempts.id
        JOIN sessions ON requests.session_id = sessions.id
        JOIN experiments ON sessions.experiment_id = experiments.id
        JOIN tasks ON requests.task_id = tasks.id
        ORDER BY requests.created_at DESC
    """)


def get_answers_for_rating():
    rows = fetch_all("""
        SELECT 'attempt' AS source, attempts.id AS record_id, attempts.task_id, attempts.answer,
               attempts.criteria_json FROM attempts
        UNION ALL
        SELECT 'test', test_results.id, test_results.task_id, test_results.answer,
               test_results.criteria_json FROM test_results WHERE status = 'answered'
    """)
    result = []
    for row in rows:
        criteria = json.loads(row["criteria_json"])
        if row["answer"].startswith("[ДЕМО]") or len(criteria) == 0 or "error" not in criteria[0]:
            continue
        row["criteria"] = criteria
        result.append(row)
    return result


def add_teacher_scores(rater, source, record_id, scores):
    connection = get_connection()
    for item in scores:
        connection.execute(
            """INSERT INTO teacher_scores (rater, source, record_id, criterion_id, score, error, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (rater, source, record_id, item["id"], item["score"], item["error"], now_text()),
        )
    connection.commit()
    connection.close()


def get_teacher_scores():
    return fetch_all("SELECT * FROM teacher_scores")


def convert_old_progress(table, columns):
    old_rows = table["algorithm_version"] == "1.0"
    for column in columns:
        table[column] = pd.to_numeric(table[column])
        table.loc[old_rows, column] = table.loc[old_rows, column] / 100
    return table


def get_sessions_dataframe():
    return fetch_dataframe("""
        SELECT sessions.id, sessions.participant_code, sessions.experiment_id, sessions.assigned_mode,
               sessions.started_at, sessions.finished_at, sessions.status,
               COALESCE(sessions.algorithm_version, experiments.algorithm_version) AS algorithm_version,
               experiments.title AS experiment_title, experiments.subject
        FROM sessions
        JOIN experiments ON sessions.experiment_id = experiments.id
    """)


def get_attempts_dataframe():
    table = fetch_dataframe("""
        SELECT attempts.*, sessions.participant_code, sessions.assigned_mode,
               COALESCE(sessions.algorithm_version, experiments.algorithm_version) AS algorithm_version,
               experiments.title AS experiment_title,
               tasks.title AS task_title, tasks.subject, tasks.question
        FROM attempts
        JOIN sessions ON attempts.session_id = sessions.id
        JOIN experiments ON sessions.experiment_id = experiments.id
        JOIN tasks ON attempts.task_id = tasks.id
    """)
    for column in ["target_criterion", "hint_form"]:
        table[column] = table[column].fillna("").astype(str)
    return convert_old_progress(table, ["progress", "progress_delta"])


def get_task_results_dataframe():
    table = fetch_dataframe("""
        SELECT task_results.*, sessions.participant_code, sessions.assigned_mode,
               COALESCE(sessions.algorithm_version, experiments.algorithm_version) AS algorithm_version,
               experiments.title AS experiment_title,
               tasks.title AS task_title, tasks.subject
        FROM task_results
        JOIN sessions ON task_results.session_id = sessions.id
        JOIN experiments ON sessions.experiment_id = experiments.id
        JOIN tasks ON task_results.task_id = tasks.id
    """)
    return convert_old_progress(table, ["final_progress"])


def get_tests_dataframe():
    return fetch_dataframe("""
        SELECT test_results.*, sessions.participant_code, sessions.assigned_mode,
               sessions.experiment_id, experiments.title AS experiment_title, tasks.title AS task_title
        FROM test_results
        JOIN sessions ON test_results.session_id = sessions.id
        JOIN experiments ON sessions.experiment_id = experiments.id
        JOIN tasks ON test_results.task_id = tasks.id
    """)
