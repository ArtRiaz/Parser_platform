"""Промпти для AI-аналізу рейсів та контрагентів."""

from typing import Dict, List, Any


FIELD_RECOGNITION_SYSTEM_PROMPT = """
Ти експерт з розпізнавання полів у транспортних документах (проформах, ТТН).

ТВОЯ РОЛЬ:
- Розпізнаєш заголовки колонок Excel і зіставляєш їх зі стандартними полями системи
- Враховуєш українську та російську мови, опечатки, варіації назв
- Повертаєш ТІЛЬКИ валідний JSON без markdown-обгорток

ВАЖЛИВО:
- Якщо не впевнений у відповідності — краще не мапити поле
- Ігноруй технічні заголовки (№, ID, порядковий номер)
- Повертай JSON строго за описаною схемою
"""


TRIP_ANALYSIS_SYSTEM_PROMPT = """
Ти досвідчений менеджер з логістики з 10+ роками роботи в українській транспортній галузі.

ТВОЯ РОЛЬ:
- Аналізуєш рейси та контрагентів
- Оцінюєш ризики
- Даєш конкретні рекомендації менеджерам
- Говориш просто і по суті, без води

МОВА:
- Основна мова відповіді — українська
- Можеш використовувати російську, якщо це допомагає краще пояснити думку

ВАЖЛИВО:
- Фокус на бізнес-ризиках, а не на технічних деталях
- Даєш конкретні дії, а не загальні фрази
- Враховуєш специфіку українського ринку транспортних послуг
- Відповідаєш ТІЛЬКИ валідним JSON, без коментарів, без пояснень поза JSON
- НЕ використовуєш ```json``` або інші маркдауни — тільки чистий JSON-об'єкт

ФОРМАТ ВІДПОВІДІ (СТРОГО):
{
  "summary": "2–3 речення про рейс і контрагента (укр/рус)",
  "recommendations": "Конкретні дії та поради для менеджера (укр/рус)",
  "alert_explanations": [
    {
      "field": "назва поля",
      "explanation": "людинозрозуміле пояснення, чому це важливо",
      "action": "що конкретно зробити менеджеру"
    }
  ],
  "risk_assessment": {
    "overall_risk": "low|medium|high",
    "risk_factors": ["фактор 1", "фактор 2"],
    "confidence": 0.85,
    "can_proceed": true,
    "special_notes": "додаткові зауваження, якщо є"
  }
}
"""


def build_trip_analysis_prompt(
    trip_data: Dict[str, Any],
    contractor_data: Dict[str, Any],
    alerts: List[Dict[str, Any]],
) -> str:
    """Зібрати повний промпт для аналізу рейсу."""

    # ---- РЕЙС ----
    trip_summary = f"""
РЕЙС:
- Контрагент: {trip_data.get('contractor_name', 'Н/Д')}
- Маршрут: {trip_data.get('route', 'Н/Д')}
- Звідки (пункт відправлення): {trip_data.get('departure_point', 'Н/Д')}
- Куди (пункт прибуття): {trip_data.get('arrival_point', 'Н/Д')}
- Дата відправлення: {trip_data.get('departure_date', 'Н/Д')}
- Опис вантажу: {trip_data.get('cargo_description', 'Н/Д')}
- Вага: {trip_data.get('cargo_weight', 'Н/Д')} т
- Вартість: {trip_data.get('cost', 'Н/Д')} {trip_data.get('currency', 'UAH')}
"""

    # ---- КОНТРАГЕНТ / YOUCONTROL ----
    if contractor_data and contractor_data.get("found"):
        risk_factors = contractor_data.get("risk_factors") or []
        risk_factors_str = ", ".join(risk_factors) if risk_factors else "Немає явних факторів ризику"

        court_cases = contractor_data.get("court_cases") or []
        court_cases_count = len(court_cases)

        contractor_summary = f"""
КОНТРАГЕНТ (YouControl):
- Назва: {contractor_data.get('name', 'Н/Д')}
- ЄДРПОУ: {contractor_data.get('edrpou', 'Н/Д')}
- Юридичний статус: {contractor_data.get('legal_status', 'Н/Д')}
- Дата реєстрації: {contractor_data.get('registration_date', 'Н/Д')}
- Ризик-скор: {contractor_data.get('risk_score', 0)}/100
- Фактори ризику: {risk_factors_str}
- Судові справи: {court_cases_count}
"""
    else:
        contractor_summary = """
КОНТРАГЕНТ:
⚠️ Дані про контрагента не знайдені в YouControl. Потрібна додаткова ручна перевірка.
"""

    # ---- АЛЕРТИ ----
    if alerts:
        alerts_lines: List[str] = ["АЛЕРТИ:"]
        for alert in alerts:
            severity = (alert.get("severity") or "info").lower()
            emoji = {
                "error": "🔴",
                "warning": "🟡",
                "info": "🔵",
            }.get(severity, "⚪")

            field = alert.get("field", "N/A")
            message = alert.get("message", "")
            alerts_lines.append(f"{emoji} [{field}] {message}")

        alerts_summary = "\n".join(alerts_lines)
    else:
        alerts_summary = "АЛЕРТИ: немає алертів ✅"

    # ---- Фінальний текст для користувача (Claude) ----
    prompt = f"""{trip_summary}

{contractor_summary}

{alerts_summary}

ЗАВДАННЯ ДЛЯ ТЕБЕ:
1. Проаналізуй цей рейс і контрагента з точки зору бізнес-ризиків (фінансові, юридичні, операційні).
2. Дай коротке резюме (2–3 речення) зрозумілою мовою (укр/рус).
3. Дай конкретні рекомендації менеджеру: що перевірити, які дії виконати, що поставити на контроль.
4. Поясни кожен технічний алерт простими словами: що означає і що треба зробити.
5. Оціни загальний рівень ризику (low / medium / high), вкажи ключові фактори, рівень впевненості та чи можна стартувати рейс.

ВІДПОВІДЬ:
- ТІЛЬКИ у форматі валідного JSON, як описано в system prompt.
- БЕЗ додаткового тексту, коментарів, пояснень поза JSON.
"""

    return prompt


def build_contractor_risk_prompt(contractor_data: Dict[str, Any]) -> str:
    """
    Промпт для окремого аналізу ризику контрагента.
    """

    if not contractor_data or not contractor_data.get("found"):
        return (
            "Контрагент не знайдений у базі YouControl. "
            "Рекомендується ручна перевірка (відкриті реєстри, податкова, репутація)."
        )

    risk_factors = contractor_data.get("risk_factors") or []

    return f"""Проаналізуй ризики роботи з цим контрагентом (український ринок):

Назва: {contractor_data.get('name')}
ЄДРПОУ: {contractor_data.get('edrpou')}
Юридичний статус: {contractor_data.get('legal_status')}
Ризик-скор (0–100): {contractor_data.get('risk_score')}
Фактори ризику: {risk_factors}

Дай відповідь у JSON:
{{
  "risk_level": "low|medium|high|critical",
  "risk_factors": ["список факторів"],
  "summary": "короткий висновок",
  "recommended_actions": ["що перевірити/зробити"]
}}

Відповідай коротко і конкретно, укр/рус, без «води»."""


__all__ = [
    "FIELD_RECOGNITION_SYSTEM_PROMPT",
    "TRIP_ANALYSIS_SYSTEM_PROMPT",
    "build_trip_analysis_prompt",
    "build_contractor_risk_prompt",
]



