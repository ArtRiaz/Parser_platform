# app/core/parsers/excel_parser.py
"""
Excel parser with automatic structure detection
"""

import openpyxl
import pandas as pd
from typing import Dict, Any, List, Optional
from pathlib import Path
import re

from app.core.parsers.base import BaseParser
from app.core.parsers.structure_analyzer import StructureAnalyzer
from app.utils.logger import get_logger
from app.utils.exceptions import ParsingException

logger = get_logger(__name__)


class ExcelParser(BaseParser):
    """
    Парсер Excel файлов с автоматическим определением структуры

    Поддерживает:
    - .xlsx (openpyxl)
    - .xls (xlrd через pandas)
    - Автоматическое определение структуры (таблица/форма)
    - Множественные листы

    На выходе даёт структуру, совместимую с AI field recognition:

    Для таблицы:
    {
        "format": "table",
        "headers": [...],              # ОРИГИНАЛЬНЫЕ заголовки из Excel
        "normalized_headers": [...],   # Нормализованные заголовки
        "rows": [...],                 # Список dict с ключами по ОРИГИНАЛЬНЫМ заголовкам
        "row_count": int,
        "metadata": {...}
    }

    Для формы:
    {
        "format": "form",
        "data": {...},                 # ключи нормализованы
        "field_count": int,
        "metadata": {...}
    }
    """

    def __init__(self, file_path: str):
        super().__init__(file_path)
        self.workbook = None
        self.analyzer = StructureAnalyzer()

    def supported_formats(self) -> list:
        """Поддерживаемые форматы"""
        return ['.xlsx', '.xls']

    def parse(self, sheet_name: Optional[str] = None) -> Dict[str, Any]:
        """
        Основной метод парсинга

        Args:
            sheet_name: Имя листа (если None - первый лист)

        Returns:
            dict с полями:
            - format: 'table' | 'form' | 'mixed'
            - headers / rows (для таблицы)
            - data (для формы)
            - metadata
        """

        logger.info(f"Parsing Excel file: {self.file_path}")

        try:
            # Загрузить сырые данные (список кортежей)
            raw_data = self._load_raw_data(sheet_name)

            if not raw_data:
                raise ParsingException("No data found in Excel file")

            # Определить структуру
            structure = self.analyzer.analyze(raw_data)

            logger.info(
                "Detected structure: %s (confidence: %.2f)",
                structure['type'],
                structure['confidence']
            )

            # Парсить в зависимости от структуры
            if structure['type'] == 'table':
                result = self._parse_table_format(raw_data, structure)
            elif structure['type'] == 'form':
                result = self._parse_form_format(raw_data, structure)
            else:
                result = self._parse_mixed_format(raw_data, structure)

            # Добавить метаданные
            result['metadata'] = {
                **self.extract_metadata(),
                'structure': structure,
                'sheet_name': sheet_name or 'default'
            }

            logger.info("Parsing completed: %s format", result['format'])

            return result

        except Exception as e:
            logger.error("Parsing failed: %s", e, exc_info=True)
            raise ParsingException(f"Failed to parse Excel: {str(e)}")

        finally:
            self._cleanup()

    # ==================== Loading ====================

    def _load_raw_data(self, sheet_name: Optional[str] = None) -> List[tuple]:
        """Загрузить сырые данные из Excel"""

        if self.file_path.suffix == '.xlsx':
            return self._load_xlsx(sheet_name)
        elif self.file_path.suffix == '.xls':
            return self._load_xls(sheet_name)
        else:
            raise ParsingException(f"Unsupported format: {self.file_path.suffix}")

    def _load_xlsx(self, sheet_name: Optional[str] = None) -> List[tuple]:
        """Загрузить .xlsx с помощью openpyxl"""

        self.workbook = openpyxl.load_workbook(
            self.file_path,
            data_only=True  # Получить значения, а не формулы
        )

        # Выбрать лист
        if sheet_name:
            if sheet_name not in self.workbook.sheetnames:
                raise ParsingException(f"Sheet '{sheet_name}' not found")
            sheet = self.workbook[sheet_name]
        else:
            sheet = self.workbook.active

        # Извлечь данные
        raw_data: List[tuple] = []
        for row in sheet.iter_rows(values_only=True):
            raw_data.append(row)

        return raw_data

    def _load_xls(self, sheet_name: Optional[str] = None) -> List[tuple]:
        """Загрузить .xls с помощью pandas"""

        try:
            df = pd.read_excel(
                self.file_path,
                sheet_name=sheet_name or 0,
                header=None
            )

            # Конвертировать в список кортежей
            raw_data: List[tuple] = [tuple(row) for row in df.values]

            return raw_data

        except Exception as e:
            raise ParsingException(f"Failed to load .xls file: {str(e)}")

    # ==================== Parsing Different Formats ====================

    def _parse_table_format(
        self,
        raw_data: List[tuple],
        structure: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Парсить табличный формат"""

        header_row_index: int = structure['header_row']
        data_start: int = structure['data_start_row']

        # ОРИГИНАЛЬНЫЕ заголовки (как в файле)
        original_headers: List[str] = [
            str(h).strip()
            for h in raw_data[header_row_index]
            if h is not None
        ]

        # Нормализованные заголовки (для внутренних нужд / БД)
        normalized_headers: List[str] = [
            self._normalize_header(h)
            for h in original_headers
        ]

        # Данные
        data_rows: List[Dict[str, Any]] = []
        for row in raw_data[data_start:]:
            # Пропустить полностью пустые строки
            if not any(cell for cell in row):
                continue

            row_dict: Dict[str, Any] = {}

            # КЛЮЧЕВОЕ РЕШЕНИЕ:
            # Для AI field recognition удобнее работать с ОРИГИНАЛЬНЫМИ заголовками,
            # поэтому здесь используем original_headers как ключи.
            for idx, header in enumerate(original_headers):
                if idx < len(row):
                    value = row[idx]
                    if value is not None:
                        row_dict[header] = value

            if row_dict:
                data_rows.append(row_dict)

        return {
            'format': 'table',
            'headers': original_headers,          # для AI / field recognition
            'normalized_headers': normalized_headers,  # для внутренней логики/маппинга
            'rows': data_rows,
            'row_count': len(data_rows),
        }

    def _parse_form_format(
        self,
        raw_data: List[tuple],
        structure: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Парсить формат ключ-значение (форма)"""

        key_col: int = structure['key_column']
        val_col: int = structure['value_column']

        data: Dict[str, Any] = {}

        for row in raw_data:
            if not row or len(row) <= val_col:
                continue

            key = row[key_col]
            value = row[val_col]

            if key and value:
                normalized_key = self._normalize_header(str(key))
                data[normalized_key] = value

        return {
            'format': 'form',
            'data': data,
            'field_count': len(data),
        }

    def _parse_mixed_format(
        self,
        raw_data: List[tuple],
        structure: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Парсить смешанный формат"""

        logger.warning("Mixed format detected, using fallback parsing")

        # Попробовать как форму
        if 'form_result' in structure and structure['form_result'].get('confidence', 0) > 0:
            return self._parse_form_format(raw_data, structure['form_result'])

        # Попробовать как таблицу
        if 'table_result' in structure and structure['table_result'].get('confidence', 0) > 0:
            return self._parse_table_format(raw_data, structure['table_result'])

        # Последний вариант - вернуть сырые данные
        return {
            'format': 'mixed',
            'raw_data': raw_data,
            'warning': 'Could not determine structure, returning raw data'
        }

    # ==================== Utils ====================

    def _normalize_header(self, header: str) -> str:
        """Нормализация заголовка (для внутренних ключей)"""

        if not header or not isinstance(header, str):
            return ""

        # Убрать пробелы по краям
        header = header.strip()

        # Убрать множественные пробелы
        header = re.sub(r'\s+', ' ', header)

        # Убрать специальные символы (кроме букв, цифр, пробелов, дефисов, слешей)
        header = re.sub(r'[^\w\s\-\/]', '', header, flags=re.UNICODE)

        # Привести к нижнему регистру
        header = header.lower()

        return header

    def _cleanup(self):
        """Очистка ресурсов"""
        if self.workbook:
            self.workbook.close()
            self.workbook = None

    def get_sheet_names(self) -> List[str]:
        """Получить список листов"""

        if self.file_path.suffix == '.xlsx':
            wb = openpyxl.load_workbook(self.file_path, read_only=True)
            names = wb.sheetnames
            wb.close()
            return names

        elif self.file_path.suffix == '.xls':
            xl = pd.ExcelFile(self.file_path)
            return xl.sheet_names

        return []
