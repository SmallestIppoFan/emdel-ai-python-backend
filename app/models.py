from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime
import uuid


class Clinic(BaseModel):
    """Модель клиники"""
    name: str = Field(..., description="Название клиники")
    address: str = Field(..., description="Адрес клиники")
    rating: Optional[float] = Field(None, description="Рейтинг (количество звезд)")
    whatsapp: Optional[str] = Field(None, description="Номер WhatsApp")
    working_hours: Optional[str] = Field(None, description="Время работы")


class Analysis(BaseModel):
    """Модель анализа"""
    name: str = Field(..., description="Название анализа")
    description: Optional[str] = Field(None, description="Описание анализа или зачем он нужен")


class ChatMessage(BaseModel):
    """Модель сообщения в чате (соответствует структуре мобильного приложения)"""
    id: str = Field(default_factory=lambda: str(uuid.uuid4()), description="UUID сообщения")
    text: str = Field(..., description="Текст сообщения")
    isFromUser: bool = Field(..., description="От пользователя ли сообщение")
    timestamp: int = Field(default_factory=lambda: int(datetime.now().timestamp() * 1000), description="Время в миллисекундах")
    clinics: Optional[List[Clinic]] = Field(None, description="Список найденных клиник (если есть)")
    analyses: Optional[List[Analysis]] = Field(None, description="Список рекомендуемых анализов (если есть)")

    class Config:
        json_schema_extra = {
            "example": {
                "id": "550e8400-e29b-41d4-a716-446655440000",
                "text": "Привет, мне нужна помощь",
                "isFromUser": True,
                "timestamp": 1704067200000,
                "clinics": None
            }
        }


class ChatMessageRequest(BaseModel):
    """Модель запроса на отправку сообщения"""
    text: str = Field(..., description="Текст сообщения от пользователя")
    user_id: Optional[str] = Field(None, description="ID пользователя (опционально)")

