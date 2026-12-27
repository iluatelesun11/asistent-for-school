import database

DEMO_TASKS = [
    {
        "title": "Швидкість велосипедиста",
        "subject": "Фізика",
        "grade": "8",
        "topic": "Рівномірний рух",
        "difficulty": "легка",
        "question": "Велосипедист проїхав 36 км за 2 години. Яка його середня швидкість у м/с?",
        "reference_answer": "v = s / t = 36 км / 2 год = 18 км/год = 18 * 1000 / 3600 = 5 м/с",
        "teacher_notes": "Важливо, щоб учень переводив одиниці вимірювання.",
        "criteria": [
            {"id": "C1", "description": "Записано формулу швидкості", "expected": "v = s / t", "weight": 0.25},
            {"id": "C2", "description": "Правильно обчислено швидкість у км/год", "expected": "18 км/год", "weight": 0.25},
            {"id": "C3", "description": "Правильно переведено у м/с", "expected": "5 м/с", "weight": 0.5},
        ],
        "typical_errors": [
            {"category": "E1", "description": "Плутає швидкість, шлях і час"},
            {"category": "E5", "description": "Не переводить одиниці вимірювання"},
            {"category": "E6", "description": "Помилка в обчисленнях"},
        ],
        "alternative_answers": ["5 м/с"],
        "hint_guidelines": ["Нагадати формулу швидкості", "Нагадати, скільки метрів у кілометрі та секунд у годині"],
        "answer_restrictions": ["Не називати число 5 м/с"],
        "status": "approved",
    },
    {
        "title": "Рівняння з однією змінною",
        "subject": "Математика",
        "grade": "7",
        "topic": "Лінійні рівняння",
        "difficulty": "легка",
        "question": "Розв'яжіть рівняння: 3x + 7 = 22",
        "reference_answer": "3x = 22 - 7; 3x = 15; x = 5",
        "teacher_notes": "",
        "criteria": [
            {"id": "C1", "description": "Перенесено число в праву частину", "expected": "3x = 15", "weight": 0.4},
            {"id": "C2", "description": "Правильно знайдено x", "expected": "x = 5", "weight": 0.4},
            {"id": "C3", "description": "Показано хід розв'язання", "expected": "Записано проміжні кроки", "weight": 0.2},
        ],
        "typical_errors": [
            {"category": "E5", "description": "Не змінює знак при перенесенні"},
            {"category": "E6", "description": "Помилка в діленні"},
            {"category": "E8", "description": "Записано лише відповідь без розв'язання"},
        ],
        "alternative_answers": [],
        "hint_guidelines": ["Нагадати правило перенесення доданків"],
        "answer_restrictions": ["Не називати значення x"],
        "status": "approved",
    },
    {
        "title": "Хрещення Київської Русі",
        "subject": "Історія України",
        "grade": "8",
        "topic": "Київська держава",
        "difficulty": "середня",
        "question": "У якому році відбулося хрещення Київської Русі, хто був ініціатором і яке значення воно мало?",
        "reference_answer": "У 988 році за князя Володимира Великого. Значення: зміцнення держави, розвиток писемності, культури, зв'язки з Візантією.",
        "teacher_notes": "Достатньо назвати два наслідки.",
        "criteria": [
            {"id": "C1", "description": "Названо правильний рік", "expected": "988", "weight": 0.3},
            {"id": "C2", "description": "Названо князя", "expected": "Володимир Великий", "weight": 0.3},
            {"id": "C3", "description": "Пояснено значення (хоча б два наслідки)", "expected": "Культура, писемність, зміцнення держави", "weight": 0.4},
        ],
        "typical_errors": [
            {"category": "E2", "description": "Неправильна дата або ім'я князя"},
            {"category": "E8", "description": "Не пояснено значення"},
        ],
        "alternative_answers": ["Князь Володимир Святославич"],
        "hint_guidelines": ["Нагадати про період правління князя", "Запитати, що змінилося в культурі"],
        "answer_restrictions": ["Не називати рік 988 і ім'я князя"],
        "status": "approved",
    },
    {
        "title": "Фотосинтез",
        "subject": "Біологія",
        "grade": "7",
        "topic": "Живлення рослин",
        "difficulty": "середня",
        "question": "Що потрібно рослині для фотосинтезу і що утворюється в результаті?",
        "reference_answer": "Потрібні світло, вуглекислий газ і вода (та хлорофіл). Утворюються органічні речовини (глюкоза) і кисень.",
        "teacher_notes": "",
        "criteria": [
            {"id": "C1", "description": "Названо необхідні умови", "expected": "Світло, вуглекислий газ, вода", "weight": 0.4},
            {"id": "C2", "description": "Названо продукти фотосинтезу", "expected": "Глюкоза (органічні речовини) і кисень", "weight": 0.4},
            {"id": "C3", "description": "Згадано роль хлорофілу або хлоропластів", "expected": "Хлорофіл", "weight": 0.2},
        ],
        "typical_errors": [
            {"category": "E1", "description": "Плутає фотосинтез із диханням"},
            {"category": "E2", "description": "Плутає кисень і вуглекислий газ"},
        ],
        "alternative_answers": [],
        "hint_guidelines": ["Запитати, який газ рослина поглинає вдень"],
        "answer_restrictions": ["Не перелічувати всі умови одразу"],
        "status": "approved",
    },
    {
        "title": "Дробово-раціональне рівняння",
        "subject": "Математика",
        "grade": "8",
        "topic": "Раціональні рівняння",
        "difficulty": "складна",
        "question": "Розв'яжіть рівняння: (x² − 5x + 6) / (x − 3) = 0. Поясніть кожен крок.",
        "reference_answer": "Дріб дорівнює нулю, коли чисельник дорівнює нулю, а знаменник не дорівнює нулю. "
                            "x² − 5x + 6 = 0; D = 25 − 24 = 1; x = 2 або x = 3. За умовою x − 3 ≠ 0, тобто x ≠ 3. Відповідь: 2.",
        "teacher_notes": "Важливо, щоб учень пояснив, чому один із коренів не підходить.",
        "criteria": [
            {"id": "C1", "description": "Прирівняно чисельник до нуля",
             "expected": "1 — записано x² − 5x + 6 = 0 або використано корені цього рівняння; "
                         "0.5 — ідею названо, але рівняння записано з помилкою; "
                         "0 — чисельник не прирівняно до нуля", "weight": 0.2},
            {"id": "C2", "description": "Правильно знайдено корені квадратного рівняння",
             "expected": "1 — обидва корені: x = 2 і x = 3; 0.5 — лише один правильний корінь; "
                         "0 — обидва корені неправильні", "weight": 0.4},
            {"id": "C3", "description": "Враховано, що знаменник не дорівнює нулю, і відкинуто сторонній корінь",
             "expected": "1 — пояснено, що x ≠ 3, відповідь: 2; "
                         "0.5 — корені підставлено у знаменник, але висновок неправильний або не пояснений; "
                         "0 — знаменник не перевірено", "weight": 0.4},
        ],
        "typical_errors": [
            {"category": "E1", "description": "Не розуміє, чому знаменник не може дорівнювати нулю"},
            {"category": "E5", "description": "Не перевіряє корені за умовою для знаменника"},
            {"category": "E6", "description": "Помилка у знаках коренів або в обчисленні дискримінанта"},
        ],
        "alternative_answers": ["Розкладання чисельника: (x − 2)(x − 3) = 0"],
        "hint_guidelines": ["Нагадати, коли дріб дорівнює нулю", "Нагадати формулу дискримінанта",
                            "Запропонувати підставити знайдені корені у знаменник"],
        "answer_restrictions": ["Не називати корені 2 і 3", "Не казати прямо, який корінь сторонній"],
        "status": "approved",
    },
]

DEMO_PRETEST_TASKS = [
    {
        "title": "Швидкість автомобіля",
        "subject": "Фізика",
        "grade": "8",
        "topic": "Рівномірний рух",
        "difficulty": "легка",
        "question": "Автомобіль проїхав 108 км за 2 години. Яка його середня швидкість у м/с?",
        "reference_answer": "v = s / t = 108 км / 2 год = 54 км/год = 54 * 1000 / 3600 = 15 м/с",
        "teacher_notes": "",
        "criteria": [
            {"id": "C1", "description": "Записано формулу швидкості", "expected": "v = s / t", "weight": 0.25},
            {"id": "C2", "description": "Правильно обчислено швидкість у км/год", "expected": "54 км/год", "weight": 0.25},
            {"id": "C3", "description": "Правильно переведено у м/с", "expected": "15 м/с", "weight": 0.5},
        ],
        "typical_errors": [
            {"category": "E5", "description": "Не переводить одиниці вимірювання"},
            {"category": "E6", "description": "Помилка в обчисленнях"},
        ],
        "alternative_answers": ["15 м/с"],
        "hint_guidelines": [],
        "answer_restrictions": [],
        "status": "approved",
    },
    {
        "title": "Рівняння для вхідного тесту",
        "subject": "Математика",
        "grade": "7",
        "topic": "Лінійні рівняння",
        "difficulty": "легка",
        "question": "Розв'яжіть рівняння: 5x + 8 = 43",
        "reference_answer": "5x = 43 - 8; 5x = 35; x = 7",
        "teacher_notes": "",
        "criteria": [
            {"id": "C1", "description": "Перенесено число в праву частину", "expected": "5x = 35", "weight": 0.4},
            {"id": "C2", "description": "Правильно знайдено x", "expected": "x = 7", "weight": 0.4},
            {"id": "C3", "description": "Показано хід розв'язання", "expected": "Записано проміжні кроки", "weight": 0.2},
        ],
        "typical_errors": [
            {"category": "E5", "description": "Не змінює знак при перенесенні"},
            {"category": "E6", "description": "Помилка в діленні"},
        ],
        "alternative_answers": [],
        "hint_guidelines": [],
        "answer_restrictions": [],
        "status": "approved",
    },
]

DEMO_POSTTEST_TASKS = [
    {
        "title": "Швидкість поїзда",
        "subject": "Фізика",
        "grade": "8",
        "topic": "Рівномірний рух",
        "difficulty": "легка",
        "question": "Поїзд проїхав 216 км за 3 години. Яка його середня швидкість у м/с?",
        "reference_answer": "v = s / t = 216 км / 3 год = 72 км/год = 72 * 1000 / 3600 = 20 м/с",
        "teacher_notes": "",
        "criteria": [
            {"id": "C1", "description": "Записано формулу швидкості", "expected": "v = s / t", "weight": 0.25},
            {"id": "C2", "description": "Правильно обчислено швидкість у км/год", "expected": "72 км/год", "weight": 0.25},
            {"id": "C3", "description": "Правильно переведено у м/с", "expected": "20 м/с", "weight": 0.5},
        ],
        "typical_errors": [
            {"category": "E5", "description": "Не переводить одиниці вимірювання"},
            {"category": "E6", "description": "Помилка в обчисленнях"},
        ],
        "alternative_answers": ["20 м/с"],
        "hint_guidelines": [],
        "answer_restrictions": [],
        "status": "approved",
    },
    {
        "title": "Ще одне рівняння",
        "subject": "Математика",
        "grade": "7",
        "topic": "Лінійні рівняння",
        "difficulty": "легка",
        "question": "Розв'яжіть рівняння: 4x + 9 = 33",
        "reference_answer": "4x = 33 - 9; 4x = 24; x = 6",
        "teacher_notes": "",
        "criteria": [
            {"id": "C1", "description": "Перенесено число в праву частину", "expected": "4x = 24", "weight": 0.4},
            {"id": "C2", "description": "Правильно знайдено x", "expected": "x = 6", "weight": 0.4},
            {"id": "C3", "description": "Показано хід розв'язання", "expected": "Записано проміжні кроки", "weight": 0.2},
        ],
        "typical_errors": [
            {"category": "E5", "description": "Не змінює знак при перенесенні"},
            {"category": "E6", "description": "Помилка в діленні"},
        ],
        "alternative_answers": [],
        "hint_guidelines": [],
        "answer_restrictions": [],
        "status": "approved",
    },
]


def add_demo_tasks():
    for task in DEMO_TASKS + DEMO_PRETEST_TASKS + DEMO_POSTTEST_TASKS:
        database.add_task(task)
