#!/usr/bin/env python3
"""
Скрипт для отладки API ответов Rieltor.ua
Помогает понять структуру данных и найти правильные поля для конкурентов
"""
import json
import sys
from database import Database
from auth import RieltorAuth
from models import User

def analyze_api_response():
    """Анализируем полную структуру API ответов"""
    
    print("🔍 === ОТЛАДКА API RIELTOR.UA ===\n")
    
    # Получаем данные пользователя из БД
    db = Database()
    users = db.get_all_users()
    
    if not users:
        print("❌ Нет пользователей в базе данных")
        return
    
    user = users[0]
    print(f"👤 Пользователь: {user.phone} (ID: {user.id})")
    
    # Аутентификация
    auth = RieltorAuth(db)
    print("\n🔐 Выполняем аутентификацию...")
    
    if not auth.login(user):
        print("❌ Ошибка аутентификации")
        return
    
    print("✅ Аутентификация успешна")
    
    session = auth.get_user_session(user.id)
    
    # Получаем список объявлений пользователя
    print("\n📋 Получаем список объявлений пользователя...")
    
    ads_url = "https://rieltor.ua/api/offers/list/"
    ads_params = {'page': 1, 'limit': 50, 'status': 10}
    
    ads_response = session.get(ads_url, params=ads_params, timeout=30)
    print(f"Статус ответа списка объявлений: {ads_response.status_code}")
    
    if ads_response.status_code == 200:
        ads_data = ads_response.json()
        print("📊 Структура ответа списка объявлений:")
        print(json.dumps(ads_data, indent=2, ensure_ascii=False))
        print()
        
        # Получаем первое объявление для детального анализа
        if ads_data.get('data') and ads_data['data'].get('items') and len(ads_data['data']['items']) > 0:
            first_ad = ads_data['data']['items'][0]
            ad_id = first_ad.get('id')
            print(f"🏠 Анализируем объявление ID: {ad_id}")
        else:
            # Используем тестовое объявление
            ad_id = 12092638
            print(f"🏠 Используем тестовое объявление ID: {ad_id}")
    else:
        ad_id = 12092638
        print(f"⚠️ Ошибка получения списка, используем тестовое объявление ID: {ad_id}")
    
    # Детальный анализ объявления
    print(f"\n🔬 === ДЕТАЛЬНЫЙ АНАЛИЗ ОБЪЯВЛЕНИЯ {ad_id} ===")
    
    detail_url = f"https://rieltor.ua/api/offers/pickup-item/{ad_id}/"
    print(f"🌐 URL запроса: {detail_url}")
    
    detail_response = session.get(detail_url, timeout=30)
    print(f"📡 HTTP статус: {detail_response.status_code}")
    
    if detail_response.status_code == 200:
        try:
            detail_data = detail_response.json()
            
            print("\n📋 === ПОЛНАЯ СТРУКТУРА ОТВЕТА ===")
            print(json.dumps(detail_data, indent=2, ensure_ascii=False))
            
            if 'data' in detail_data:
                ad_data = detail_data['data']
                
                print(f"\n🎯 === АНАЛИЗ КЛЮЧЕВЫХ ПОЛЕЙ ===")
                print(f"representabilityRate: {ad_data.get('representabilityRate')} (ставка представителя)")
                
                if 'form' in ad_data:
                    form = ad_data['form']
                    print(f"form.rate: {form.get('rate')} (наша текущая ставка)")
                    print(f"form.quickly: {form.get('quickly')} (быстрое размещение)")
                
                print(f"isBirdPublicationEnabled: {ad_data.get('isBirdPublicationEnabled')} (Bird Premium)")
                
                # Ищем альтернативные поля для конкуренции
                print(f"\n🔍 === ПОИСК ПОЛЕЙ КОНКУРЕНЦИИ ===")
                
                potential_fields = [
                    'highestBid', 'topRate', 'maxRate', 'competitorRate',
                    'nextBidRequired', 'minBidRequired', 'marketRate',
                    'leadingRate', 'competitors', 'bids', 'rates'
                ]
                
                found_fields = []
                for field in potential_fields:
                    if field in ad_data:
                        found_fields.append(field)
                        print(f"✅ {field}: {ad_data[field]}")
                
                if not found_fields:
                    print("❌ Специальные поля конкуренции не найдены")
                
                # Выводим все числовые поля (могут быть ставками)
                print(f"\n💰 === ВСЕ ЧИСЛОВЫЕ ПОЛЯ ===")
                for key, value in ad_data.items():
                    if isinstance(value, (int, float)) and value > 0:
                        print(f"{key}: {value}")
                
                # Анализируем вложенные объекты
                print(f"\n📦 === ВЛОЖЕННЫЕ ОБЪЕКТЫ ===")
                for key, value in ad_data.items():
                    if isinstance(value, dict):
                        print(f"{key}: {json.dumps(value, ensure_ascii=False)}")
                        
                        # Ищем числовые поля во вложенных объектах
                        for sub_key, sub_value in value.items():
                            if isinstance(sub_value, (int, float)) and sub_value > 0:
                                print(f"  └── {key}.{sub_key}: {sub_value}")
                
            else:
                print("❌ Нет поля 'data' в ответе")
                
        except json.JSONDecodeError:
            print("❌ Ответ не является валидным JSON")
            print("Содержимое ответа:")
            print(detail_response.text)
    else:
        print(f"❌ Ошибка HTTP: {detail_response.status_code}")
        print("Ответ:")
        print(detail_response.text)
    
    print(f"\n🏁 === ЗАКЛЮЧЕНИЕ ===")
    print("Проверьте найденные поля выше.")
    print("Обратите внимание на поля с числовыми значениями - они могут содержать информацию о ставках конкурентов.")

if __name__ == "__main__":
    try:
        analyze_api_response()
    except KeyboardInterrupt:
        print("\n\n⏹️ Прервано пользователем")
        sys.exit(0)
    except Exception as e:
        print(f"\n❌ Ошибка: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)