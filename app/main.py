"""Главный файл приложения FastAPI"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from typing import List, Dict, Optional
from datetime import datetime
import uvicorn
import uuid
import logging

from app.models import ChatMessage, ChatMessageRequest
from app.config import TWO_GIS_KEY
from app.services.openai_service import generate_ai_response_with_history
from app.services.twogis_service import search_clinics_with_specialist_in_2gis
from app.utils.extractors import (
    extract_specialist_from_response,
    extract_city_from_response,
    remove_markers_from_response
)

# Настройка логирования
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="AI Therapist Chat Bot API",
    description="API для AI чат-бота терапевта",
    version="1.0.0"
)

# Настройка CORS для работы с мобильным приложением
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # В продакшене указать конкретные домены
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Временное хранилище истории чата по пользователям (в продакшене использовать БД)
# Формат: {user_id: [ChatMessage, ...]}
chat_history_by_user: Dict[str, List[ChatMessage]] = {}

# Хранилище городов пользователей
# Формат: {user_id: "город"}
user_cities: Dict[str, str] = {}


@app.get("/")
async def root():
    """Проверка работы API"""
    return {
        "message": "AI Therapist Chat Bot API работает!",
        "status": "ok",
        "version": "1.0.0"
    }


@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {"status": "healthy", "timestamp": datetime.now().isoformat()}


@app.post("/api/chat", response_model=ChatMessage)
async def chat(message: ChatMessageRequest):
    """
    Отправить сообщение в чат
    Возвращает ответ AI в формате ChatMessage
    """
    # Используем user_id для разделения истории по пользователям
    # Если user_id не указан, используем "default"
    user_id = message.user_id or "default"
    
    current_timestamp = int(datetime.now().timestamp() * 1000)
    
    # Создаем сообщение пользователя
    user_message = ChatMessage(
        id=str(uuid.uuid4()),
        text=message.text,
        isFromUser=True,
        timestamp=current_timestamp
    )
    
    # Получаем историю для этого пользователя
    if user_id not in chat_history_by_user:
        chat_history_by_user[user_id] = []
    
    user_history = chat_history_by_user[user_id]
    
    # Добавляем сообщение пользователя в историю
    user_history.append(user_message)
    
    # Генерируем ответ AI с учетом истории
    ai_response_text = await generate_ai_response_with_history(message.text, user_history, user_id)
    
    # Логируем полный ответ ИИ для отладки
    logger.info(f"Полный ответ ИИ: {ai_response_text}")
    
    # Извлекаем специалиста из ответа ИИ
    specialist = extract_specialist_from_response(ai_response_text)
    
    # Извлекаем город из ответа ИИ (ИИ сам должен определить город из контекста)
    city = extract_city_from_response(ai_response_text)
    if city:
        user_cities[user_id] = city
        logger.info(f"ИИ определил город пользователя {user_id}: {city}")
    else:
        logger.info(f"Город не определен ИИ из ответа для пользователя {user_id}")
    
    # Получаем сохраненный город пользователя
    user_city = user_cities.get(user_id)
    
    # Если специалист найден и город известен, автоматически ищем клиники в 2GIS
    # Также проверяем, не просит ли пользователь список клиник
    clinics_list = []
    user_wants_clinics = any(word in message.text.lower() for word in ["список", "клиник", "показать", "найти", "где", "дай"])
    
    if specialist and user_city and TWO_GIS_KEY:
        # Автоматически ищем клиники, если специалист и город известны
        logger.info(f"Найден специалист: {specialist}, город: {user_city} - запускаю поиск клиник")
        clinics_list = await search_clinics_with_specialist_in_2gis(specialist, user_city)
    elif specialist and not user_city:
        logger.info(f"Найден специалист: {specialist}, но город еще не известен - ждем ответа пользователя")
    elif user_wants_clinics and specialist and user_city and TWO_GIS_KEY:
        # Если пользователь просит список, но клиники еще не найдены (fallback)
        logger.info(f"Пользователь просит список клиник - запускаю поиск")
        clinics_list = await search_clinics_with_specialist_in_2gis(specialist, user_city)
    
    # Создаем ответ AI (убираем маркеры специалиста и города из текста для пользователя)
    ai_response_clean = remove_markers_from_response(ai_response_text)
    ai_timestamp = int(datetime.now().timestamp() * 1000)
    ai_message = ChatMessage(
        id=str(uuid.uuid4()),
        text=ai_response_clean,
        isFromUser=False,
        timestamp=ai_timestamp,
        clinics=clinics_list if clinics_list else None
    )
    
    # Добавляем ответ AI в историю
    user_history.append(ai_message)
    
    # Возвращаем ответ AI
    return ai_message


@app.get("/api/chat/history")
async def get_chat_history(user_id: Optional[str] = None, limit: int = 50):
    """Получить историю чата для конкретного пользователя"""
    user_id = user_id or "default"
    
    if user_id not in chat_history_by_user:
        return {
            "messages": [],
            "total": 0
        }
    
    user_history = chat_history_by_user[user_id]
    history_messages = user_history[-limit:]
    
    return {
        "messages": [msg.dict() for msg in history_messages],
        "total": len(user_history)
    }


if __name__ == "__main__":
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=8000,
        reload=True
    )
