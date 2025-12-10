"""
Document structure analyzer
"""

from typing import Dict, Any, List, Optional, Tuple
import re

from app.utils.logger import get_logger

logger = get_logger(__name__)

class StructureAnalyzer:
    """
    Анализатор структуры документа
    
    Определяет:
    - Табличная структура или форма (ключ-значение)
    - Расположение заголовков
    - Количество строк данных
    """
    
    def __init__(self, min_confidence: float = 0.6):
        self.min_confidence = min_confidence
    
    def analyze(self, raw_data: List[tuple]) -> Dict[str, Any]:
        """
        Анализировать структуру данных
        
        Args:
            raw_data: Сырые данные из Excel (список кортежей)
            
        Returns:
            {
                'type': 'table' | 'form' | 'mixed',
                'confidence': float,
                'header_row': int,
                'data_start_row': int,
                'column_count': int,
                'row_count': int,
                'details': {...}
            }
        """
        
        if not raw_data:
            return self._empty_structure()
        
        # Проверить табличную структуру
        table_result = self._detect_table_structure(raw_data)
        
        # Проверить структуру формы
        form_result = self._detect_form_structure(raw_data)
        
        # Выбрать лучший результат
        if table_result['confidence'] > form_result['confidence']:
            if table_result['confidence'] >= self.min_confidence:
                return table_result
        else:
            if form_result['confidence'] >= self.min_confidence:
                return form_result
        
        # Если ни один не уверен - mixed
        return {
            'type': 'mixed',
            'confidence': max(table_result['confidence'], form_result['confidence']),
            'table_result': table_result,
            'form_result': form_result
        }
    
    def _detect_table_structure(self, data: List[tuple]) -> Dict[str, Any]:
        """
        Определить табличную структуру
        
        Признаки таблицы:
        - Первая строка - заголовки (текст)
        - Следующие строки - данные
        - Примерно одинаковое количество заполненных ячеек в строках
        """
        
        if len(data) < 2:
            return {'type': 'table', 'confidence': 0.0}
        
        # Найти строку с заголовками
        header_row_idx = self._find_header_row(data)
        
        if header_row_idx is None:
            return {'type': 'table', 'confidence': 0.0}
        
        header_row = data[header_row_idx]
        data_rows = data[header_row_idx + 1:]
        
        # Посчитать заполненные ячейки в заголовке
        headers = [h for h in header_row if h is not None and str(h).strip()]
        
        if len(headers) < 2:
            return {'type': 'table', 'confidence': 0.0}
        
        # Проверить строки данных
        if not data_rows:
            return {'type': 'table', 'confidence': 0.3}
        
        # Посчитать среднее количество заполненных ячеек
        filled_counts = []
        for row in data_rows[:10]:  # Проверить первые 10 строк
            filled = sum(1 for cell in row if cell is not None and str(cell).strip())
            filled_counts.append(filled)
        
        if not filled_counts:
            return {'type': 'table', 'confidence': 0.3}
        
        avg_filled = sum(filled_counts) / len(filled_counts)
        consistency = avg_filled / len(headers) if headers else 0
        
        # Вычислить уверенность
        confidence = min(consistency, 1.0)
        
        # Бонус если есть типичные заголовки
        typical_headers = [
            'контрагент', 'маршрут', 'дата', 'груз', 'вес', 'стоимость',
            'перевізник', 'вантаж', 'ціна', 'дата відправлення'
        ]
        
        header_texts = [str(h).lower() for h in headers]
        matches = sum(
            1 for typical in typical_headers
            if any(typical in h for h in header_texts)
        )
        
        if matches > 0:
            confidence = min(confidence + (matches * 0.1), 1.0)
        
        return {
            'type': 'table',
            'confidence': confidence,
            'header_row': header_row_idx,
            'data_start_row': header_row_idx + 1,
            'column_count': len(headers),
            'row_count': len(data_rows),
            'headers': headers,
            'details': {
                'avg_filled_cells': avg_filled,
                'consistency': consistency,
                'typical_header_matches': matches
            }
        }
    
    def _detect_form_structure(self, data: List[tuple]) -> Dict[str, Any]:
        """
        Определить структуру формы (ключ-значение)
        
        Признаки формы:
        - Первая колонка - метки/ключи (текст)
        - Вторая колонка - значения
        - Может быть разреженная структура
        """
        
        if len(data) < 3:
            return {'type': 'form', 'confidence': 0.0}
        
        # Паттерны для ключевых полей
        key_patterns = [
            r'контрагент',
            r'перевізник',
            r'маршрут',
            r'дата',
            r'груз',
            r'вантаж',
            r'вес',
            r'вага',
            r'стоимость',
            r'ціна',
            r'транспорт',
            r'водій',
            r'водитель'
        ]
        
        key_col_idx = 0
        value_col_idx = 1
        
        # Подсчитать совпадения ключевых паттернов
        matches = 0
        key_value_pairs = []
        
        for row in data[:30]:  # Проверить первые 30 строк
            if not row or len(row) < 2:
                continue
            
            key = row[key_col_idx]
            value = row[value_col_idx]
            
            if key and value:
                key_str = str(key).lower().strip()
                
                # Проверить паттерны
                for pattern in key_patterns:
                    if re.search(pattern, key_str, re.IGNORECASE):
                        matches += 1
                        key_value_pairs.append((key, value))
                        break
        
        if matches < 2:
            return {'type': 'form', 'confidence': 0.0}
        
        # Вычислить уверенность
        confidence = min(matches / len(key_patterns), 1.0)
        
        # Бонус если много пар найдено
        if matches >= 5:
            confidence = min(confidence + 0.2, 1.0)
        
        return {
            'type': 'form',
            'confidence': confidence,
            'key_column': key_col_idx,
            'value_column': value_col_idx,
            'pairs_found': matches,
            'key_value_pairs': key_value_pairs[:10],  # Первые 10 пар
            'details': {
                'total_rows_checked': min(30, len(data)),
                'pattern_matches': matches
            }
        }
    
    def _find_header_row(self, data: List[tuple]) -> Optional[int]:
        """
        Найти строку с заголовками
        
        Заголовки обычно:
        - В первых 5 строках
        - Содержат текст
        - Больше заполненных ячеек чем в других строках
        """
        
        max_filled = 0
        header_row_idx = None
        
        for idx, row in enumerate(data[:5]):
            if not row:
                continue
            
            # Подсчитать заполненные текстовые ячейки
            filled = sum(
                1 for cell in row
                if cell is not None and isinstance(cell, str) and cell.strip()
            )
            
            if filled > max_filled:
                max_filled = filled
                header_row_idx = idx
        
        return header_row_idx if max_filled >= 2 else None
    
    def _empty_structure(self) -> Dict[str, Any]:
        """Пустая структура"""
        return {
            'type': 'unknown',
            'confidence': 0.0,
            'error': 'No data provided'
        }