"""Утилиты для извлечения данных из ответов ИИ"""
import re
import logging
from typing import Optional

logger = logging.getLogger(__name__)


def extract_specialist_from_response(response_text: str) -> Optional[str]:
    """
    Извлекает название специалиста из ответа ИИ
    Ищет паттерн [СПЕЦИАЛИСТ: название]
    """
    pattern = r'\[СПЕЦИАЛИСТ:\s*([^\]]+)\]'
    match = re.search(pattern, response_text, re.IGNORECASE)
    
    if match:
        specialist = match.group(1).strip()
        logger.info(f"Извлечен специалист из ответа ИИ: {specialist}")
        return specialist
    
    return None


def extract_city_from_response(response_text: str) -> Optional[str]:
    """
    Извлекает название города из ответа ИИ
    Ищет паттерн [ГОРОД: название]
    ИИ сам должен определять город из контекста и указывать его в этом формате
    """
    pattern = r'\[ГОРОД:\s*([^\]]+)\]'
    match = re.search(pattern, response_text, re.IGNORECASE)
    
    if match:
        city = match.group(1).strip()
        logger.info(f"Извлечен город из ответа ИИ: {city}")
        return city
    
    return None


def remove_markers_from_response(response_text: str) -> str:
    """
    Удаляет маркеры специалиста и города из текста ответа для пользователя
    """
    # Удаляем маркер специалиста
    pattern_specialist = r'\[СПЕЦИАЛИСТ:[^\]]+\]'
    cleaned_text = re.sub(pattern_specialist, '', response_text, flags=re.IGNORECASE)
    
    # Удаляем маркер города
    pattern_city = r'\[ГОРОД:[^\]]+\]'
    cleaned_text = re.sub(pattern_city, '', cleaned_text, flags=re.IGNORECASE)
    
    return cleaned_text.strip()

