// script.js — дрібні зручності, яких немає в Streamlit.
// ui.py додає перед цим кодом константу SCREEN — опис поточного екрана.
// Коли SCREEN змінюється, Streamlit виконує скрипт ще раз.

// 1. Поле коду: телефон одразу відкриває клавіатуру з великими літерами
//    і не «виправляє» код автозаміною.
function setupCodeInput() {
    const input = document.querySelector(".st-key-start_code input");
    if (input) {
        input.setAttribute("autocapitalize", "characters");
        input.setAttribute("autocorrect", "off");
        input.setAttribute("autocomplete", "off");
        input.setAttribute("spellcheck", "false");
    }
}

// 2. Прокручування: нове завдання — на початок сторінки,
//    нова підказка — одразу до неї.
function scrollToImportant() {
    const main = document.querySelector('[data-testid="stMain"]');
    const attempts = document.querySelectorAll('[class*="st-key-attempt_"]');

    if (SCREEN.attempts > 0 && attempts.length > 0) {
        attempts[attempts.length - 1].scrollIntoView({ block: "center" });
    } else if (main) {
        main.scrollTo({ top: 0 });
    }
}

// Невелика пауза, щоб Streamlit встиг намалювати сторінку
setTimeout(function () {
    setupCodeInput();
    scrollToImportant();
}, 300);
