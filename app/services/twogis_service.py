"""Сервис для работы с 2GIS API"""
import logging
import requests
from typing import List

from app.models import Clinic
from app.config import TWO_GIS_KEY, DEFAULT_CITY

logger = logging.getLogger(__name__)


async def search_clinics_with_specialist_in_2gis(specialist: str, city: str = DEFAULT_CITY) -> List[Clinic]:
    """
    Поиск клиник/медицинских центров в 2GIS API
    Использует естественный поисковый запрос, как в поиске 2GIS
    """
    if not TWO_GIS_KEY:
        logger.warning("2GIS API ключ не настроен. Поиск клиник невозможен.")
        return []
    
    try:
        # Формируем естественный поисковый запрос, как в поиске 2GIS
        # Просто: "специалист город" - например "стоматолог Алматы"
        search_query = f"{specialist} {city}"
        
        # URL для поиска в 2GIS API
        url = "https://catalog.api.2gis.com/3.0/items"
        
        # В 2GIS Catalog API 3.0 параметр page_size может быть только от 1 до 10
        # Поэтому берем максимум 10 результатов за один запрос
        params = {
            "key": TWO_GIS_KEY,
            "q": search_query,
            "type": "branch",
            "fields": "items.point,items.name,items.address_name,items.rubrics,items.rubrics.name,items.id,items.reviews,items.schedule,items.contact_groups",
            "page_size": 10,
        }
        
        logger.info(f"Поиск в 2GIS: '{search_query}'...")
        logger.info(f"URL: {url}")
        logger.info(f"Параметры: {params}")
        
        response = requests.get(url, params=params, timeout=10)
        response.raise_for_status()
        data = response.json()
        
        # Логируем структуру ответа для отладки
        logger.info(f"Структура ответа API: {list(data.keys())}")
        if "result" in data:
            logger.info(f"Структура result: {list(data['result'].keys())}")
            logger.info(f"Всего результатов в ответе: {data['result'].get('total', 'N/A')}")
        
        clinics_found = []
        
        # Проверяем разные возможные структуры ответа
        items = []
        if "result" in data:
            if "items" in data["result"]:
                items = data["result"]["items"]
            elif "data" in data["result"]:
                items = data["result"]["data"]
        
        logger.info(f"Получено {len(items)} элементов от 2GIS API")
        
        if len(items) == 0:
            logger.warning("API вернул 0 результатов. Полный ответ:")
            logger.warning(str(data)[:1000])  # Первые 1000 символов ответа
        
        for idx, item in enumerate(items):
            # Логируем структуру первого элемента для отладки
            if idx == 0:
                logger.info(f"Структура первого элемента: {list(item.keys())}")
                logger.info(f"reviews raw: {item.get('reviews')}")
                logger.info(f"contact_groups raw: {item.get('contact_groups')}")
            
            name = item.get("name", "")
            address = item.get("address_name", "") or item.get("address", "") or (item.get("addresses", [{}])[0].get("name", "") if item.get("addresses") else "")
            point = item.get("point", {})
            rubrics = item.get("rubrics", [])
            reviews = item.get("reviews", {})
            schedule = item.get("schedule", {})
            
            # В 2GIS контакты лежат в contact_groups -> contacts
            contacts_flat: list[dict] = []
            contact_groups = item.get("contact_groups", [])
            
            logger.info(f"Обработка contact_groups для клиники '{name}': type={type(contact_groups)}, is_list={isinstance(contact_groups, list)}")
            
            if isinstance(contact_groups, list):
                logger.info(f"Найдено групп контактов: {len(contact_groups)}")
                for group_idx, group in enumerate(contact_groups):
                    if not isinstance(group, dict):
                        logger.warning(f"Group {group_idx}: не является словарем, пропускаю")
                        continue
                    
                    if "contacts" not in group:
                        logger.debug(f"Group {group_idx}: нет поля 'contacts'")
                        continue
                    
                    inner_contacts = group.get("contacts", [])
                    logger.info(f"Group {group_idx}: contacts type={type(inner_contacts)}, is_list={isinstance(inner_contacts, list)}")
                    
                    if isinstance(inner_contacts, list):
                        logger.info(f"Group {group_idx}: contacts count = {len(inner_contacts)}")
                        for contact_idx, c in enumerate(inner_contacts):
                            if isinstance(c, dict):
                                contacts_flat.append(c)
                                logger.info(f"  Group {group_idx}, Contact {contact_idx}: {c}")
                            else:
                                logger.warning(f"  Group {group_idx}, Contact {contact_idx}: не является словарем: {type(c)}")
                    else:
                        logger.warning(f"Group {group_idx}: contacts не является списком: {type(inner_contacts)}")
            else:
                logger.warning(f"contact_groups не является списком: {type(contact_groups)}")
            
            logger.info(f"Всего извлечено контактов для обработки: {len(contacts_flat)}")
            
            # Если нет названия - пропускаем
            if not name:
                logger.debug(f"Пропущен элемент без названия: {item}")
                continue
            
            # Извлекаем рейтинг из reviews (может быть строкой или числом)
            rating_value = None
            if isinstance(reviews, dict):
                # Пробуем разные поля рейтинга
                rating_str = reviews.get("rating") or reviews.get("general_rating") or reviews.get("org_rating")
                if rating_str:
                    try:
                        rating_value = float(rating_str)
                    except (ValueError, TypeError):
                        pass
            
            # Извлекаем телефон из контактов (берем первый телефон, если есть)
            phone = None
            if contacts_flat:
                logger.info(f"Найдено контактов для обработки: {len(contacts_flat)}")
                for contact_idx, contact in enumerate(contacts_flat):
                    if not isinstance(contact, dict):
                        logger.debug(f"Контакт {contact_idx}: не является словарем, пропускаю")
                        continue
                    
                    # Получаем type и value
                    contact_type_raw = contact.get("type")
                    contact_value_raw = contact.get("value")
                    
                    # Нормализуем type (убираем пробелы, приводим к нижнему регистру)
                    contact_type = str(contact_type_raw).strip().lower() if contact_type_raw else ""
                    contact_value = str(contact_value_raw).strip() if contact_value_raw else ""
                    
                    logger.info(f"Контакт {contact_idx}: type='{contact_type}' (raw: '{contact_type_raw}'), value='{contact_value}' (raw: '{contact_value_raw}')")
                    
                    # СТРОГО ищем телефон - type должен быть точно "phone"
                    if contact_type == "phone":
                        if contact_value:
                            phone = contact_value
                            logger.info(f"✓ НАЙДЕН ТЕЛЕФОН: {phone}")
                            break
                        else:
                            logger.warning(f"Контакт {contact_idx}: type='phone', но value пустое!")
                    else:
                        logger.debug(f"Контакт {contact_idx}: type='{contact_type}' != 'phone', пропускаю")
                
                # Если не нашли по типу "phone", пробуем найти любой контакт, который похож на телефон
                if not phone:
                    logger.warning("Телефон с type='phone' не найден, пробую fallback...")
                    for contact in contacts_flat:
                        if not isinstance(contact, dict):
                            continue
                        contact_value = str(contact.get("value", "")).strip()
                        # Проверяем, похоже ли значение на телефон
                        if contact_value and (contact_value.startswith("+") or 
                            any(char.isdigit() for char in contact_value.replace(" ", "").replace("-", "").replace("(", "").replace(")", ""))):
                            phone = contact_value
                            logger.info(f"Найден телефон (fallback по формату): {phone}")
                            break
            else:
                logger.warning("Список контактов пуст!")
            
            # Извлекаем время работы
            working_hours = None
            if schedule:
                if isinstance(schedule, dict):
                    # Проверяем comment (текстовое описание)
                    if "comment" in schedule:
                        working_hours = schedule.get("comment")
                    # Проверяем description
                    elif "description" in schedule:
                        working_hours = schedule.get("description")
                    # Проверяем is_24x7
                    elif schedule.get("is_24x7"):
                        working_hours = "Круглосуточно"
                    # Пробуем собрать расписание по дням недели
                    else:
                        days = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
                        day_names = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"]
                        schedule_parts = []
                        for day, day_name in zip(days, day_names):
                            day_schedule = schedule.get(day)
                            if isinstance(day_schedule, dict):
                                hours = day_schedule.get("working_hours", [])
                                if hours and isinstance(hours, list) and len(hours) > 0:
                                    first_hour = hours[0]
                                    if isinstance(first_hour, dict):
                                        from_time = first_hour.get("from", "")
                                        to_time = first_hour.get("to", "")
                                        if from_time and to_time:
                                            schedule_parts.append(f"{day_name}: {from_time}-{to_time}")
                        if schedule_parts:
                            working_hours = ", ".join(schedule_parts[:3])  # Берем первые 3 дня
                elif isinstance(schedule, str):
                    working_hours = schedule
            
            # Создаем объект клиники
            clinic = Clinic(
                name=name,
                address=address or "Адрес не указан",
                rating=float(rating_value) if rating_value is not None else None,
                whatsapp=phone,  # Используем телефон как WhatsApp
                working_hours=working_hours
            )
            
            clinics_found.append(clinic)
            logger.info(f"Найдена клиника: {name} | Адрес: {address} | Рейтинг: {rating_value} | Телефон: {phone}")
        
        logger.info(f"Всего найдено клиник: {len(clinics_found)}")
        
        # Выводим в лог всех найденных клиник
        if clinics_found:
            logger.info("=" * 80)
            logger.info(f"КЛИНИКИ С СПЕЦИАЛИСТОМ: {specialist.upper()}")
            logger.info(f"Город: {city}")
            logger.info("=" * 80)
            for idx, clinic in enumerate(clinics_found, 1):
                logger.info(f"{idx}. {clinic.name}")
                logger.info(f"   Адрес: {clinic.address}")
                logger.info(f"   Рейтинг: {clinic.rating} звезд" if clinic.rating else "   Рейтинг: не указан")
                logger.info(f"   Телефон: {clinic.whatsapp}" if clinic.whatsapp else "   Телефон: не указан")
                logger.info(f"   Время работы: {clinic.working_hours}" if clinic.working_hours else "   Время работы: не указано")
                logger.info("-" * 80)
        else:
            logger.warning(f"Клиники с специалистом '{specialist}' не найдены в городе '{city}'")
            logger.info("Проверьте:")
            logger.info("1. Правильность API ключа 2GIS")
            logger.info("2. Доступность API 2GIS")
            logger.info("3. Наличие клиник с таким специалистом в указанном городе")
            if "result" in data:
                logger.info(f"4. Ответ API - всего результатов: {data['result'].get('total', 'N/A')}")
                logger.info(f"5. Полный ответ (первые 500 символов): {str(data)[:500]}")
        
        return clinics_found
        
    except requests.exceptions.RequestException as e:
        logger.error(f"Ошибка при запросе к 2GIS API: {e}")
        if hasattr(e, 'response') and e.response is not None:
            logger.error(f"Ответ сервера: {e.response.text}")
        return []
    except Exception as e:
        logger.error(f"Неожиданная ошибка при поиске в 2GIS: {e}", exc_info=True)
        return []

