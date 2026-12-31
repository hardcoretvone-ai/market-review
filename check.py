"""Проверяет review.json: формат, свежесть и длину."""
import json
import re
import sys
from datetime import date, datetime, timedelta, timezone

BANNED = ("kommersant.ru", "lenta.ru", "rbc.ru", "tass.ru", "ria.ru", "rt.com", "iz.ru", "rg.ru", "vesti.ru",
          "gazeta.ru", "aif.ru", "kp.ru", "sputnik")


def problems(review: dict) -> list[str]:
    found = []
    if set(review) != {"date", "title", "sections", "sources"}:
        return ["нужны ровно поля date, title, sections, sources"]
    today = datetime.now(timezone(timedelta(hours=3))).date()
    if date.fromisoformat(review["date"]) != today:
        found.append(f"date должна быть {today}")
    if not 0 < len(review["title"]) <= 150:
        found.append("title: от 1 до 150 знаков")
    if not 3 <= len(review["sections"]) <= 8:
        found.append("sections: от 3 до 8 разделов")
    if not any(s.get("heading") == "🪙 Крипта за день" for s in review["sections"]):
        found.append("нет раздела «🪙 Крипта за день»")
    for s in review["sections"]:
        if set(s) != {"heading", "text"} or not s["text"].strip() or not 0 < len(s["heading"]) <= 100:
            found.append(f"раздел оформлен неверно: {s}")
        elif re.search(r"\*\*|</?\w+>|\]\(", s["text"]):
            found.append(f"уберите разметку в разделе «{s['heading']}»")
    if sum(len(s.get("text", "")) for s in review["sections"]) > 2800:
        found.append("текст слишком длинный, нужно до 2500 знаков")
    if not 3 <= len(review["sources"]) <= 8:
        found.append("sources: от 3 до 8 ссылок")
    for s in review["sources"]:
        if set(s) != {"name", "url"} or not s["url"].startswith("https://") or len(s["name"]) > 60:
            found.append(f"источник оформлен неверно: {s}")
        elif any(re.search(rf"(^|[/.]){re.escape(b)}", s["url"].lower()) for b in BANNED):
            found.append(f"этот источник использовать нельзя: {s['url']}")
    return found


if __name__ == "__main__":
    with open("review.json", encoding="utf-8") as f:
        errors = problems(json.load(f))
    print("\n".join(errors) or "Всё в порядке")
    sys.exit(bool(errors))
