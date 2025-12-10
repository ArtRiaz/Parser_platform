# app/core/ai/field_recognition.py
"""
AI-powered field recognition for Excel proformas.
Гибридный подход:
- Fuzzy matching по заранее заданным синонимам
- AI (LLM) для сложных / новых форматов
"""

import json
from typing import Dict, List, Tuple, Optional, Any

from rapidfuzz import fuzz, process

from app.core.ai.client import get_anthropic_client
from app.core.ai.prompts import FIELD_RECOGNITION_SYSTEM_PROMPT
from app.core.config import get_settings
from app.utils.logger import get_logger
from app.utils.exceptions import AIProcessingException

settings = get_settings()
logger = get_logger(__name__)


# ==================== AI Field Recognizer ====================

class AIFieldRecognizer:
    """
    AI-распознавание полей в проформе с помощью LLM (через AnthropicClient).

    Умеет:
    - распознавать поля на украинском и русском,
    - учитывать опечатки и вариации названий,
    - возвращать mapping target_field -> excel_header + confidence_score.
    """

    def __init__(self):
        self.client = get_anthropic_client()

    def recognize_fields(
        self,
        excel_data: Dict[str, Any],
        known_mappings: Optional[Dict[str, List[str]]] = None
    ) -> Tuple[Dict[str, str], float]:
        """
        Распознает поля проформы с помощью LLM.

        Args:
            excel_data: Данные из Excel, формат:
                - {"format": "table", "headers": [...], "rows": [...]} или
                - {"format": "form", "data": {...}} или
                - произвольный dict с заголовками.
            known_mappings: Известные маппинги из БД {field: [synonyms]}.

        Returns:
            (field_mapping, confidence_score)
            где field_mapping = {target_field: excel_header}
        """
        prompt = self._build_recognition_prompt(excel_data, known_mappings or {})

        try:
            logger.info("Starting AI field recognition")

            # ВАЖНО: используем system prompt + детерминированное поведение
            response_text = self.client.create_message_simple(
                prompt=prompt,
                system=FIELD_RECOGNITION_SYSTEM_PROMPT,
                temperature=0  # максимальная предсказуемость
            )

            result = self._parse_response(response_text)

            field_mapping = result.get("field_mapping", {}) or {}
            confidence_score = float(result.get("confidence_score", 0.0) or 0.0)

            logger.info(
                "AI field recognition completed",
                extra={
                    "fields_recognized": len(field_mapping),
                    "confidence": confidence_score
                }
            )

            return field_mapping, confidence_score

        except AIProcessingException:
            # Уже залогировано внутри клиента
            return {}, 0.0
        except Exception as e:
            logger.error("AI field recognition failed", exc_info=True, extra={"error": str(e)})
            return {}, 0.0

    def _build_recognition_prompt(
        self,
        excel_data: Dict[str, Any],
        known_mappings: Dict[str, List[str]]
    ) -> str:
        """
        Построить user-prompt для распознавания полей.

        System prompt (роль, принципы, формат) задаётся через FIELD_RECOGNITION_SYSTEM_PROMPT.
        Здесь только конкретные данные: заголовки, синонимы, пример данных и JSON-схема.
        """

        # Извлечь заголовки и превью данных
        if excel_data.get("format") == "table":
            headers = excel_data.get("headers", []) or []
            data_preview = (excel_data.get("rows") or [])[:3]
        elif excel_data.get("format") == "form":
            headers = list((excel_data.get("data") or {}).keys())
            data_preview = excel_data.get("data") or {}
        else:
            # fallback: пытаемся взять ключи верхнего уровня
            if isinstance(excel_data, dict):
                headers = list(excel_data.keys())
            else:
                headers = []
            data_preview = excel_data

        headers_str = "\n".join(f"- {h}" for h in headers) if headers else "Заголовки не найдены"

        # Известные синонимы
        synonyms_str = ""
        if known_mappings:
            synonyms_str = "НАЛАШТОВАНІ СИНОНІМИ ПОЛІВ (для довідки):\n"
            for field, synonyms in known_mappings.items():
                if not synonyms:
                    continue
                synonyms_str += f"- {field}: {', '.join(synonyms[:5])}\n"

        # Превью данных для контекста
        data_preview_str = ""
        if data_preview:
            try:
                data_preview_str = json.dumps(data_preview, ensure_ascii=False, indent=2)
            except TypeError:
                data_preview_str = str(data_preview)

        prompt = f"""
У тебе є Excel-проформа з такими заголовками колонок:

{headers_str}

{synonyms_str}

Невеликий приклад даних (для контексту, якщо доступний):
{data_preview_str}

ТВОЄ ЗАВДАННЯ:
- Сопоставити заголовки з Excel з цільовими полями системи.

ЦІЛЬОВІ ПОЛЯ СИСТЕМИ:
1. contractor_name      — назва контрагента/перевізника
2. contractor_inn       — ІПН або ЄДРПОУ
3. route                — маршрут перевезення (короткий опис)
4. departure_point      — пункт відправлення/навантаження
5. arrival_point        — пункт прибуття/розвантаження
6. departure_date       — дата відправлення
7. arrival_date         — дата прибуття (опціонально)
8. cargo_description    — опис вантажу/товару
9. cargo_weight         — вага вантажу (тонни)
10. cargo_volume        — об'єм вантажу (м³, опціонально)
11. cost                — вартість/ціна перевезення
12. currency            — валюта (UAH, USD, EUR, PLN тощо)
13. vehicle_type        — тип транспорту (опціонально)
14. vehicle_number      — номер транспортного засобу/авто
15. driver_name         — ПІБ водія
16. driver_phone        — телефон водія
17. notes               — додаткові примітки (опціонально)

ВАЖЛИВО:
- Якщо ти не впевнений, краще не мапити поле (не включай його у field_mapping).
- Ігноруй чисто технічні заголовки типу "№", "ID", "Порядковий номер".

ФОРМАТ ВІДПОВІДІ (СТРОГО JSON, БЕЗ markdown):

{{
  "field_mapping": {{
    "contractor_name": "знайдений_заголовок_із_excel_або_null",
    "departure_point": "інший_заголовок_або_null",
    "cargo_weight": "ще_заголовок_або_null"
  }},
  "confidence_score": 85.5,
  "ambiguous_fields": ["поле1", "поле2"],
  "explanation": "коротке пояснення (один абзац)"
}}
"""
        return prompt

    def _parse_response(self, response_text: str) -> Dict[str, Any]:
        """
        Парсинг JSON-ответа AI.
        Убираем возможные ```json / ``` обёртки и пробуем разобрать.
        """

        text = (response_text or "").strip()

        # Удаляем возможное markdown-оформление
        if text.startswith("```"):
            lines = text.splitlines()
            if len(lines) > 2:
                text = "\n".join(lines[1:-1])
            text = text.replace("```json", "").replace("```", "").strip()

        try:
            return json.loads(text)
        except json.JSONDecodeError as e:
            logger.warning("Failed to parse AI field recognition response as JSON", exc_info=True, extra={
                "error": str(e),
                "raw_response": text[:1000],
            })
            # Возвращаем минимально валидную структуру, чтобы не падать выше
            return {
                "field_mapping": {},
                "confidence_score": 0.0,
                "ambiguous_fields": [],
                "explanation": "Failed to parse AI response as JSON"
            }


# ==================== Fuzzy Field Matcher ====================

class FuzzyFieldMatcher:
    """
    Нечёткое сопоставление полей с использованием rapidfuzz.

    Используется как:
    - быстрый маппинг по известным синонимам,
    - fallback, если AI не сработал / отключен.
    """

    def __init__(self, threshold: Optional[int] = None):
        """
        Args:
            threshold: Минимальный порог схожести (0-100).
        """
        self.threshold = threshold or settings.FUZZY_MATCH_THRESHOLD

    def find_best_match(
        self,
        query: str,
        choices: List[str]
    ) -> Tuple[Optional[str], float]:
        """
        Найти лучшее совпадение для query среди choices.

        Returns:
            (best_match, score) или (None, 0.0)
        """
        if not query or not choices:
            return None, 0.0

        # Нормализация
        query_norm = self._normalize(query)
        choices_norm = [self._normalize(c) for c in choices]

        result = process.extractOne(
            query_norm,
            choices_norm,
            scorer=fuzz.ratio
        )

        if result and result[1] >= self.threshold:
            best_match_norm, score = result
            # Возвращаем оригинальный вариант из choices, а не нормализованный
            original_index = choices_norm.index(best_match_norm)
            best_match_original = choices[original_index]

            logger.debug(
                "Fuzzy match",
                extra={"query": query, "match": best_match_original, "score": score}
            )
            return best_match_original, score

        return None, 0.0

    def match_with_synonyms(
        self,
        excel_headers: List[str],
        target_fields: Dict[str, List[str]]
    ) -> Dict[str, str]:
        """
        Сопоставить заголовки Excel с целевыми полями по синонимам.

        Args:
            excel_headers: Заголовки из Excel.
            target_fields: {target_field: [synonyms]}.

        Returns:
            {target_field: matched_excel_header}
        """
        mapping: Dict[str, str] = {}
        used_headers = set()

        for target_field, synonyms in target_fields.items():
            best_match = None
            best_score = 0.0
            best_header = None

            for header in excel_headers:
                if header in used_headers:
                    continue

                match, score = self.find_best_match(header, synonyms)

                if match and score > best_score:
                    best_match = match
                    best_score = score
                    best_header = header

            if best_header and best_score >= self.threshold:
                mapping[target_field] = best_header
                used_headers.add(best_header)

                logger.debug(
                    "Mapped field",
                    extra={
                        "target_field": target_field,
                        "header": best_header,
                        "score": best_score
                    }
                )

        match_rate = (len(mapping) / len(excel_headers) * 100) if excel_headers else 0

        logger.info(
            "Fuzzy matching completed",
            extra={
                "matched_fields": len(mapping),
                "total_headers": len(excel_headers),
                "match_rate": match_rate
            }
        )

        return mapping

    def _normalize(self, text: str) -> str:
        """Нормализация текста для сравнения."""

        if not text:
            return ""

        text = text.lower().strip()

        import re
        text = re.sub(r"\s+", " ", text)
        # Убираем спецсимволы, оставляем буквы/цифры/пробел/дефис/подчёркивание
        text = re.sub(r"[^\w\s\-]", "", text, flags=re.UNICODE)

        return text


# ==================== Hybrid Recognizer ====================

class HybridFieldRecognizer:
    """
    Гибридный распознаватель:
    1. Пытается сопоставить поля через fuzzy matching по известным синонимам.
    2. Если уверенность ниже порога — подключает AI для улучшения результата.
    """

    def __init__(self):
        self.ai_recognizer = AIFieldRecognizer()
        self.fuzzy_matcher = FuzzyFieldMatcher()

    def recognize_fields(
        self,
        excel_data: Dict[str, Any],
        known_mappings: Dict[str, List[str]],
        use_ai_threshold: float = 70.0
    ) -> Tuple[Dict[str, str], float]:
        """
        Распознать поля используя гибридный подход.

        Args:
            excel_data: Данные из Excel.
            known_mappings: Известные маппинги {field: [synonyms]}.
            use_ai_threshold: Если уверенность fuzzy < threshold, подключаем AI.

        Returns:
            (field_mapping, confidence_score)
        """

        logger.info("Hybrid field recognition: Step 1 (fuzzy matching)")

        headers = self._extract_headers(excel_data)
        fuzzy_mapping = self.fuzzy_matcher.match_with_synonyms(
            headers,
            known_mappings
        )

        # Оценка качества fuzzy matching по ключевым полям
        required_fields = ["contractor_name", "route", "departure_point", "cargo_description"]
        matched_required = sum(1 for f in required_fields if f in fuzzy_mapping)
        fuzzy_confidence = (matched_required / len(required_fields) * 100) if required_fields else 0.0

        logger.info(
            "Fuzzy matching summary",
            extra={
                "fuzzy_confidence": fuzzy_confidence,
                "matched_required_fields": matched_required,
                "total_required_fields": len(required_fields),
            }
        )

        # Если fuzzy даёт хорошую уверенность — используем его
        if fuzzy_confidence >= use_ai_threshold:
            logger.info("Fuzzy matching is sufficient, AI is not used")
            return fuzzy_mapping, fuzzy_confidence

        # Иначе — подключаем AI
        logger.info("Hybrid field recognition: Step 2 (AI refinement)")

        ai_mapping, ai_confidence = self.ai_recognizer.recognize_fields(
            excel_data=excel_data,
            known_mappings=known_mappings
        )

        # AI имеет приоритет, но не выкидываем хорошие fuzzy-мэппинги
        final_mapping: Dict[str, str] = {**fuzzy_mapping, **ai_mapping}
        final_confidence = max(fuzzy_confidence, ai_confidence)

        logger.info(
            "Hybrid field recognition completed",
            extra={
                "final_fields": len(final_mapping),
                "final_confidence": final_confidence
            }
        )

        return final_mapping, final_confidence

    def _extract_headers(self, excel_data: Dict[str, Any]) -> List[str]:
        """Вытащить заголовки из excel_data."""
        if excel_data.get("format") == "table":
            return excel_data.get("headers", []) or []
        if excel_data.get("format") == "form":
            return list((excel_data.get("data") or {}).keys())
        if isinstance(excel_data, dict):
            return list(excel_data.keys())
        return []


# ==================== Export ====================

__all__ = [
    "AIFieldRecognizer",
    "FuzzyFieldMatcher",
    "HybridFieldRecognizer",
]
