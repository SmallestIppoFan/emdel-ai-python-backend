"""Сервис для работы с OpenAI API"""
import logging
from typing import List
from openai import OpenAI

from app.models import ChatMessage
from app.config import OPENAI_API_KEY, OPENAI_MODEL, MAX_HISTORY_MESSAGES, THERAPIST_SYSTEM_PROMPT

logger = logging.getLogger(__name__)

# Инициализация OpenAI клиента
openai_client = OpenAI(api_key=OPENAI_API_KEY)


async def generate_ai_response_with_history(
    user_message: str, 
    history: List[ChatMessage], 
    user_id: str,
    clinics_found: bool = False,
    specialist: str = None
) -> str:
    """
    Генерация ответа AI с учетом истории разговора
    Оптимизировано для экономии токенов
    
    Args:
        user_message: Сообщение пользователя
        history: История сообщений
        user_id: ID пользователя
        clinics_found: Флаг, что клиники найдены и нужно предложить анализы
        specialist: Название специалиста (для контекста при предложении анализов)
    """
    try:
        # Подготавливаем историю для OpenAI API
        # Берем только последние N сообщений для экономии токенов (исключая последнее, которое уже добавлено)
        # История уже содержит текущее сообщение пользователя, поэтому берем все кроме последнего
        history_for_api = history[:-1] if len(history) > 1 else []
        recent_history = history_for_api[-MAX_HISTORY_MESSAGES:] if len(history_for_api) > MAX_HISTORY_MESSAGES else history_for_api
        
        # Конвертируем историю в формат OpenAI
        messages = [{"role": "system", "content": THERAPIST_SYSTEM_PROMPT}]
        
        for msg in recent_history:
            role = "user" if msg.isFromUser else "assistant"
            messages.append({"role": role, "content": msg.text})
        
        # Если клиники найдены, добавляем контекст для предложения анализов
        if clinics_found and specialist:
            user_message_with_context = f"{user_message}\n\n[ВАЖНО: Система уже нашла клиники с {specialist}. Сразу предложи анализы для этого специалиста в том же ответе!]"
        else:
            user_message_with_context = user_message
        
        # Добавляем текущее сообщение пользователя (последнее в history)
        messages.append({"role": "user", "content": user_message_with_context})
        
        # Вызываем OpenAI API
        response = openai_client.chat.completions.create(
            model=OPENAI_MODEL,
            messages=messages,
            temperature=0.7,  # Баланс между креативностью и стабильностью
            max_tokens=300,  # Ограничение длины ответа для экономии токенов
        )
        
        ai_response = response.choices[0].message.content.strip()
        return ai_response
        
    except Exception as e:
        # В случае ошибки возвращаем fallback ответ
        logger.error(f"Ошибка при обращении к OpenAI API: {e}")
        return "Извините, произошла ошибка при обработке вашего сообщения. Пожалуйста, попробуйте еще раз."


