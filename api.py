import logging
from typing import List, Optional, Dict, Any
import requests

from config import config
from models import User, AdListItem, BidResponse
from auth import RieltorAuth

logger = logging.getLogger(__name__)


class RieltorAPI:
    """Класс для работы с API Rieltor.ua"""
    
    def __init__(self, auth: RieltorAuth):
        self.auth = auth
    
    def get_ads_list(self, user: User, page: int = 1, limit: int = 50, status: int = 10) -> Optional[List[AdListItem]]:
        """
        Получение списка объявлений пользователя
        
        Args:
            user: Пользователь
            page: Номер страницы
            limit: Количество объявлений на странице
            status: Статус объявлений (10 = активные)
            
        Returns:
            Список объявлений или None при ошибке
        """
        if not self.auth.is_authenticated(user.id):
            if not self.auth.login(user):
                logger.error(f"Failed to authenticate user {user.id} for ads list")
                return None
        
        session = self.auth.get_user_session(user.id)
        
        try:
            url = f"{config.rieltor_base_url}/api/offers/list/"
            params = {
                'page': page,
                'limit': limit,
                'status': status
            }
            
            logger.info(f"Fetching ads list for user {user.id}")
            
            response = session.get(
                url,
                params=params,
                timeout=config.api_timeout
            )
            
            if response.status_code == 200:
                data = response.json()
                ads = []
                
                # Парсим ответ API
                if 'data' in data and 'items' in data['data']:
                    for item in data['data']['items']:
                        ads.append(AdListItem(
                            id=item.get('id'),
                            title=item.get('title', ''),
                            status=item.get('status', 0),
                            price=item.get('price', 0),
                            created_at=item.get('createdAt', '')
                        ))
                
                logger.info(f"Retrieved {len(ads)} ads for user {user.id}")
                return ads
            else:
                logger.error(f"Failed to get ads list for user {user.id}. Status: {response.status_code}")
                return None
                
        except requests.exceptions.RequestException as e:
            logger.error(f"Network error getting ads list for user {user.id}: {e}")
            return None
        except Exception as e:
            logger.error(f"Unexpected error getting ads list for user {user.id}: {e}")
            return None
    
    def get_ad_details(self, user: User, ad_id: int) -> Optional[BidResponse]:
        """
        Получение детальной информации об объявлении
        
        Args:
            user: Пользователь
            ad_id: ID объявления
            
        Returns:
            Информация об объявлении или None при ошибке
        """
        if not self.auth.is_authenticated(user.id):
            if not self.auth.login(user):
                logger.error(f"Failed to authenticate user {user.id} for ad details")
                return None
        
        session = self.auth.get_user_session(user.id)
        
        try:
            # Сначала получаем список объявлений для статуса представителя
            user_ads = self.get_user_ads(user)
            ad_info = user_ads.get(ad_id, {})
            representability = ad_info.get('representability', 0)
            
            url = f"{config.rieltor_base_url}/api/offers/pickup-item/{ad_id}/"
            
            logger.info(f"Fetching ad details for ad {ad_id}, user {user.id}")
            
            response = session.get(url, timeout=config.api_timeout)
            
            if response.status_code == 200:
                data = response.json()
                
                if 'data' in data:
                    ad_data = data['data']
                    form_data = ad_data.get('form', {})
                    params_data = ad_data.get('params', {})
                    
                    # Конвертируем placeScale из строк в числа
                    place_scale = {}
                    if 'placeScale' in form_data:
                        for pos_str, rate in form_data['placeScale'].items():
                            place_scale[int(pos_str)] = int(rate)
                    
                    # Получаем данные опций
                    base_rate = form_data.get('rate', 0)
                    bird_premium = bool(form_data.get('birdPremium', False))
                    lun_top = bool(form_data.get('lunTop', False))
                    quickly = bool(form_data.get('quickly', False))
                    
                    cost_bird_premium = params_data.get('costBirdPremium', 0)
                    cost_lun_top = params_data.get('costLunTop', 0)
                    cost_quickly = params_data.get('costQuickly', 0)
                    
                    # Рассчитываем общую стоимость
                    total_cost = base_rate
                    if bird_premium:
                        total_cost += cost_bird_premium
                    if lun_top:
                        total_cost += cost_lun_top
                    if quickly:
                        total_cost += cost_quickly
                    
                    return BidResponse(
                        representability_rate=ad_data.get('representabilityRate', 0),
                        current_rate=base_rate,
                        is_bird_publication_enabled=ad_data.get('isBirdPublicationEnabled', False),
                        form_quickly=quickly,
                        current_place=form_data.get('realCityPlace', 0),
                        place_scale=place_scale,
                        min_rate=params_data.get('minRentaRate', 0),
                        representability=representability,
                        bird_premium=bird_premium,
                        lun_top=lun_top,
                        quickly=quickly,
                        cost_bird_premium=cost_bird_premium,
                        cost_lun_top=cost_lun_top,
                        cost_quickly=cost_quickly,
                        total_cost=total_cost
                    )
                else:
                    logger.error(f"No data in response for ad {ad_id}")
                    return None
            else:
                logger.error(f"Failed to get ad details for ad {ad_id}. Status: {response.status_code}")
                return None
                
        except requests.exceptions.RequestException as e:
            logger.error(f"Network error getting ad details for ad {ad_id}: {e}")
            return None
        except Exception as e:
            logger.error(f"Unexpected error getting ad details for ad {ad_id}: {e}")
            return None
    
    def place_bid(self, user: User, ad_id: int, bid_data: Dict[str, Any]) -> bool:
        """
        Размещение ставки на объявление
        
        Args:
            user: Пользователь
            ad_id: ID объявления
            bid_data: Данные ставки (rate, autoupdate, quickly, birdPremium, etc.)
            
        Returns:
            True если ставка успешно размещена
        """
        if not self.auth.is_authenticated(user.id):
            if not self.auth.login(user):
                logger.error(f"Failed to authenticate user {user.id} for bidding")
                return False
        
        session = self.auth.get_user_session(user.id)
        
        try:
            url = f"{config.rieltor_base_url}/api/offers/pickup-item/{ad_id}/"
            
            logger.info(f"Placing bid for ad {ad_id}, user {user.id}: {bid_data}")
            
            response = session.put(
                url,
                json=bid_data,
                timeout=config.api_timeout
            )
            
            if response.status_code == 200:
                logger.info(f"Successfully placed bid for ad {ad_id}")
                return True
            else:
                logger.error(f"Failed to place bid for ad {ad_id}. Status: {response.status_code}")
                logger.error(f"Response: {response.text}")
                return False
                
        except requests.exceptions.RequestException as e:
            logger.error(f"Network error placing bid for ad {ad_id}: {e}")
            return False
        except Exception as e:
            logger.error(f"Unexpected error placing bid for ad {ad_id}: {e}")
            return False
    
    def place_smart_bid(self, user: User, ad_id: int, strategy: 'BidStrategy') -> bool:
        """
        Размещение умной ставки с оптимальными опциями
        
        Args:
            user: Пользователь
            ad_id: ID объявления
            strategy: Стратегия ставки с опциями (BidStrategy)
            
        Returns:
            True если ставка успешна
        """
        from models import BidStrategy  # Импорт здесь чтобы избежать циклических импортов
        
        if not self.auth.is_authenticated(user.id):
            if not self.auth.login(user):
                logger.error(f"Failed to authenticate user {user.id} for smart bid")
                return False
        
        session = self.auth.get_user_session(user.id)
        
        try:
            url = f"{config.rieltor_base_url}/api/offers/pickup-item/{ad_id}/"
            
            # Формируем данные ставки на основе стратегии
            bid_data = {
                "rate": strategy.base_rate,
                "autoupdate": 1 if strategy.autoupdate else 0,
                "birdPremium": 1 if strategy.big_photo else 0,  # Большое фото = birdPremium
                "lunTop": 1 if strategy.lun_bird_top else 0,
                "quickly": 0  # Пока не используем quickly
            }
            
            logger.info(f"Placing smart bid for ad {ad_id}: base_rate={strategy.base_rate}, "
                       f"autoupdate={strategy.autoupdate}, big_photo={strategy.big_photo}, "
                       f"lun_bird_top={strategy.lun_bird_top}, total_cost={strategy.total_cost}")
            
            response = session.put(url, json=bid_data, timeout=config.api_timeout)
            
            if response.status_code == 200:
                response_data = response.json()
                if response_data.get('status') in ['success', 'OK']:
                    logger.info(f"Successfully placed smart bid for ad {ad_id}: {strategy.total_cost} UAH ({strategy.zone} zone)")
                    return True
                else:
                    logger.error(f"Smart bid failed for ad {ad_id}: {response_data}")
                    return False
            else:
                logger.error(f"Smart bid request failed for ad {ad_id}. Status: {response.status_code}, Response: {response.text}")
                return False
                
        except requests.exceptions.RequestException as e:
            logger.error(f"Network error placing smart bid for ad {ad_id}: {e}")
            return False
        except Exception as e:
            logger.error(f"Unexpected error placing smart bid for ad {ad_id}: {e}")
            return False
    
    def get_user_ads(self, user: User) -> Dict[int, Dict]:
        """
        Получение списка объявлений пользователя
        
        Args:
            user: Пользователь
            
        Returns:
            Словарь {ad_id: ad_data} или пустой словарь при ошибке
        """
        if not self.auth.is_authenticated(user.id):
            if not self.auth.login(user):
                logger.error(f"Failed to authenticate user {user.id} for getting ads list")
                return {}
        
        session = self.auth.get_user_session(user.id)
        
        try:
            url = f"{config.rieltor_base_url}/api/offers/list/"
            params = {'page': 1, 'limit': 50, 'status': 10}
            
            response = session.get(url, params=params, timeout=config.api_timeout)
            
            if response.status_code == 200:
                data = response.json()
                
                if 'data' in data and 'items' in data['data']:
                    ads = {}
                    for item in data['data']['items']:
                        ad_id = item.get('id')
                        if ad_id:
                            ads[ad_id] = item
                    return ads
                else:
                    logger.warning(f"No ads data in response for user {user.id}")
                    return {}
            else:
                logger.error(f"Failed to get ads list for user {user.id}. Status: {response.status_code}")
                return {}
                
        except requests.exceptions.RequestException as e:
            logger.error(f"Network error getting ads list for user {user.id}: {e}")
            return {}
        except Exception as e:
            logger.error(f"Unexpected error getting ads list for user {user.id}: {e}")
            return {}

    def test_api_access(self, user: User) -> bool:
        """
        Тест доступа к API для пользователя
        
        Args:
            user: Пользователь
            
        Returns:
            True если API доступен
        """
        ads = self.get_ads_list(user, limit=1)
        return ads is not None