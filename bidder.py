import logging
import time
from typing import Dict, List, Any, Optional
from dataclasses import asdict

from config import config
from models import User, RieltorAd, BidResponse, BidStrategy
from bid_optimizer import BidOptimizer
from database import Database
from auth import RieltorAuth
from api import RieltorAPI

logger = logging.getLogger(__name__)


class RieltorBidder:
    """Класс для автоматического переставления ставок на Rieltor.ua"""
    
    def __init__(self, database: Database):
        self.db = database
        self.auth = RieltorAuth(self.db)
        self.api = RieltorAPI(self.auth)
        self.optimizer = BidOptimizer()
    
    def calculate_optimal_bid_strategy(self, ad: RieltorAd, bid_response: BidResponse) -> Optional[BidStrategy]:
        """
        Рассчитывает оптимальную стратегию ставки с учетом тарифных зон
        
        Args:
            ad: Объявление с настройками
            bid_response: Текущее состояние объявления с сайта
            
        Returns:
            Оптимальная стратегия ставки или None если ставка не нужна
        """
        # Проверяем статус представительства
        if bid_response.representability == 1:
            logger.info(f"Ad {ad.ad_id}: Already representative (representability={bid_response.representability}), no bid needed")
            return None
        elif bid_response.representability < 0:
            logger.info(f"Ad {ad.ad_id}: Cannot become representative (representability={bid_response.representability}), group restriction")
            return None
        
        # Определяем ставку конкурента из placeScale
        repr_rate = self._get_competitor_rate(bid_response)
        
        # Проверяем не лидеры ли мы уже (наша общая стоимость >= ставки представителя)
        if repr_rate > 0 and bid_response.total_cost >= repr_rate:
            logger.info(f"Ad {ad.ad_id}: Already leading (our_cost={bid_response.total_cost} >= repr_rate={repr_rate}), no bid needed")
            return None
        
        # Проверяем есть ли конкуренция
        if repr_rate == 0:
            logger.info(f"Ad {ad.ad_id}: No competition found, no bid needed")
            return None
        
        # Рассчитываем оптимальную стратегию для перебития конкурента
        target_cost = repr_rate + config.min_bid_increment
        optimal_strategy = self.optimizer.calculate_optimal_strategy(target_cost, ad.max_bid)
        
        if not optimal_strategy:
            logger.info(f"Ad {ad.ad_id}: Cannot create strategy for target {target_cost} with budget {ad.max_bid}")
            return None
        
        logger.info(f"Ad {ad.ad_id}: Optimal strategy - {self.optimizer.get_strategy_description(optimal_strategy)}")
        return optimal_strategy
    
    def calculate_bid_strategy(self, ad: RieltorAd, bid_response: BidResponse) -> Dict[str, Any]:
        """
        Расчет стратегии ставки на основе тарифных зон Rieltor.ua
        
        Новая логика: используем placeScale для определения ставки конкурента
        Находим следующую позицию выше текущей и её ставку
        
        Тарифные зоны:
        - < 248: Обычная ставка
        - 248-647: "Quickly" (быстрое размещение) -99 грн
        - 648-746: "Bird Premium" (премиум) -499 грн  
        - 747+: "Bird Premium + Quickly" -598 грн
        
        Args:
            ad: Объявление с настройками
            bid_response: Текущее состояние объявления с сайта
            
        Returns:
            Словарь с данными для ставки или None если ставка не нужна
        """
        # Проверяем статус представительства
        if bid_response.representability == 1:
            logger.info(f"Ad {ad.ad_id}: Already representative (representability={bid_response.representability}), no bid needed")
            return None
        elif bid_response.representability < 0:
            logger.info(f"Ad {ad.ad_id}: Cannot become representative (representability={bid_response.representability}), group restriction")
            return None
        
        # Определяем ставку конкурента из placeScale
        repr_rate = self._get_competitor_rate(bid_response)
        current_rate = bid_response.current_rate
        our_new_rate = repr_rate + config.min_bid_increment
        
        # Проверяем не лидеры ли мы уже (наша ставка >= ставки представителя)
        if repr_rate > 0 and current_rate >= repr_rate:
            logger.info(f"Ad {ad.ad_id}: Already leading (our_rate={current_rate} >= repr_rate={repr_rate}), no bid needed")
            return None
        
        # Проверяем можем ли мы перебить
        if repr_rate == 0 or ad.max_bid < our_new_rate:
            logger.info(f"Ad {ad.ad_id}: Cannot outbid. repr_rate={repr_rate}, max_bid={ad.max_bid}, our_new_rate={our_new_rate}")
            return None
        
        bid_data = {
            "rate": 0,
            "autoupdate": int(ad.autoupdate),
            "birdPremium": 0,
            "quickly": 0,
            "itemType": None,
            "operType": None,
            "cityId": None
        }
        
        logger.info(f"Calculating bid for ad {ad.ad_id}: our_new_rate={our_new_rate}, max_bid={ad.max_bid}")
        
        # Рассчитываем стоимость дополнительных опций
        additional_costs = self._calculate_additional_costs(ad, bid_response)
        logger.info(f"Additional costs: {additional_costs} UAH/day")
        
        # Зона 1: < 248 - обычная ставка
        if our_new_rate < 248:
            bid_data["rate"] = our_new_rate
            total_cost = our_new_rate + additional_costs
            logger.info(f"Zone 1: Normal rate {our_new_rate}, total cost: {total_cost}")
        
        # Зона 2: 248-647 - включаем "quickly"
        elif 248 <= our_new_rate <= 647:
            bid_data["quickly"] = 1
            bid_data["rate"] = our_new_rate - 99
            total_cost = bid_data["rate"] + 99 + additional_costs
            logger.info(f"Zone 2: Quickly rate {bid_data['rate']}, total cost: {total_cost}")
        
        # Зона 3: 648-746 - выбираем между Bird Premium и Quickly
        elif 648 <= our_new_rate <= 746:
            if bid_response.is_bird_publication_enabled:
                # Используем Bird Premium
                bid_data["birdPremium"] = 1
                # Если уже включен quickly, отключаем его
                if bid_response.form_quickly:
                    bid_data["quickly"] = 0
                bid_data["rate"] = our_new_rate - 499
                total_cost = bid_data["rate"] + 499 + additional_costs
                logger.info(f"Zone 3: Bird Premium rate {bid_data['rate']}, total cost: {total_cost}")
            else:
                # Bird Premium недоступен, используем только Quickly
                bid_data["quickly"] = 1
                bid_data["rate"] = our_new_rate - 99
                total_cost = bid_data["rate"] + 99 + additional_costs
                logger.info(f"Zone 3: Quickly only rate {bid_data['rate']}, total cost: {total_cost}")
        
        # Зона 4: 747+ - Bird Premium + Quickly (если доступно)
        elif our_new_rate >= 747:
            if bid_response.is_bird_publication_enabled:
                bid_data["birdPremium"] = 1
                bid_data["quickly"] = 1
                bid_data["rate"] = our_new_rate - 598
                total_cost = bid_data["rate"] + 598 + additional_costs
                logger.info(f"Zone 4: Bird Premium + Quickly rate {bid_data['rate']}, total cost: {total_cost}")
            else:
                # Bird Premium недоступен
                bid_data["quickly"] = 1
                bid_data["rate"] = our_new_rate - 99
                total_cost = bid_data["rate"] + 99 + additional_costs
                logger.info(f"Zone 4: Quickly only rate {bid_data['rate']}, total cost: {total_cost}")
        
        # Проверяем общую стоимость против бюджета
        total_cost = bid_data["rate"] + additional_costs
        if bid_data.get("quickly"):
            total_cost += 99
        if bid_data.get("birdPremium"):
            total_cost += 499
            
        if total_cost > ad.max_bid:
            logger.warning(f"Total cost {total_cost} exceeds max budget {ad.max_bid} for ad {ad.ad_id}")
            return None
        
        # Проверяем что итоговая ставка не отрицательная
        if bid_data["rate"] < 0:
            logger.warning(f"Calculated negative rate for ad {ad.ad_id}: {bid_data['rate']}")
            return None
        
        return bid_data
    
    def _get_competitor_rate(self, bid_response: BidResponse) -> int:
        """
        Определение ставки конкурента из placeScale
        
        Логика:
        1. Если representabilityRate > 0, используем его (старая логика)
        2. Иначе ищем в placeScale следующую позицию выше текущей
        3. Если следующей позиции нет, используем минимальную ставку
        
        Args:
            bid_response: Данные об объявлении
            
        Returns:
            Ставка конкурента или 0 если определить не удалось
        """
        # Если есть старое поле, используем его
        if bid_response.representability_rate > 0:
            return bid_response.representability_rate
        
        # Проверяем есть ли данные о позициях
        if not bid_response.place_scale or not bid_response.current_place:
            logger.warning("No place_scale or current_place data available")
            return 0
        
        current_place = bid_response.current_place
        place_scale = bid_response.place_scale
        
        # Ищем следующую позицию выше (с меньшим номером)
        better_positions = [pos for pos in place_scale.keys() if pos < current_place]
        
        if not better_positions:
            # Мы уже на первой позиции или нет лучших позиций
            logger.info(f"Already at top position or no better positions. Current: {current_place}")
            return 0
        
        # Находим ближайшую лучшую позицию
        target_position = max(better_positions)  # максимальная из меньших
        target_rate = place_scale[target_position]
        
        logger.info(f"Competitor rate from placeScale: position {target_position} = {target_rate} UAH")
        return target_rate
    
    def _calculate_additional_costs(self, ad: RieltorAd, bid_response: BidResponse) -> int:
        """
        Расчет стоимости дополнительных опций
        
        Args:
            ad: Настройки объявления 
            bid_response: Текущее состояние объявления
            
        Returns:
            Общая стоимость дополнительных опций в день
        """
        additional_cost = 0
        
        # Автообновление
        if ad.autoupdate:
            additional_cost += 49  # стоимость автообновления
            
        # Другие опции можно добавить позже
        # if ad.some_other_option:
        #     additional_cost += cost
            
        return additional_cost
    
    def process_ad(self, ad: RieltorAd, user: User) -> bool:
        """
        Обработка одного объявления для переставления ставки
        
        Args:
            ad: Объявление
            user: Пользователь
            
        Returns:
            True если обработка прошла успешно (независимо от того была ли сделана ставка)
        """
        logger.info(f"Processing ad {ad.ad_id} for user {user.id}")
        
        # Получаем текущее состояние объявления
        bid_response = self.api.get_ad_details(user, ad.ad_id)
        if not bid_response:
            logger.error(f"Failed to get ad details for ad {ad.ad_id}")
            return False
        
        logger.info(f"Ad {ad.ad_id} current state: repr_rate={bid_response.representability_rate}, "
                   f"current_rate={bid_response.current_rate}, current_place={bid_response.current_place}, "
                   f"representability={bid_response.representability}")
        
        if bid_response.bird_premium or bid_response.lun_top or bid_response.quickly:
            logger.info(f"Ad {ad.ad_id} options: Bird Premium={bid_response.bird_premium}(+{bid_response.cost_bird_premium}), "
                       f"LUN TOP={bid_response.lun_top}(+{bid_response.cost_lun_top}), "
                       f"Quickly={bid_response.quickly}(+{bid_response.cost_quickly}), "
                       f"Total cost={bid_response.total_cost}")
        
        # Обновляем текущую ставку в базе данных с учетом опций
        if ad.current_rate != bid_response.total_cost:
            logger.info(f"Updating current_rate for ad {ad.ad_id}: {ad.current_rate} → {bid_response.total_cost} (base: {bid_response.current_rate}, options: {bid_response.total_cost - bid_response.current_rate})")
            ad.current_rate = bid_response.total_cost
            self.db.create_ad(ad)
        
        # Рассчитываем оптимальную стратегию ставки
        optimal_strategy = self.calculate_optimal_bid_strategy(ad, bid_response)
        
        if not optimal_strategy:
            # Ставка не нужна или невозможна - логирование уже сделано в calculate_optimal_bid_strategy
            # Отключаем автопереставление только если лимит недостаточен (НЕ из-за ограничений группы)
            if bid_response.representability < 0:
                # Групповое ограничение - не отключаем автопереставление, может измениться
                logger.info(f"Ad {ad.ad_id}: Group restriction prevents representability, keeping auto-bidding enabled")
            else:
                repr_rate = self._get_competitor_rate(bid_response)
                if (repr_rate > 0 and 
                    bid_response.total_cost < repr_rate and 
                    ad.max_bid < repr_rate + config.min_bid_increment):
                    # Только в этом случае лимит действительно недостаточен
                    self.db.turn_off_autorebid(user.id, ad.ad_id)
                    self.db.log_bid_attempt(
                        ad.ad_id, user.id, 
                        bid_response.total_cost, 0, 
                        bid_response.representability_rate, 
                        False, "Max bid insufficient"
                    )
            return True
        
        # Пытаемся сделать умную ставку с оптимальными опциями
        success = self.api.place_smart_bid(user, ad.ad_id, optimal_strategy)
        
        # Логируем результат
        self.db.log_bid_attempt(
            ad.ad_id, user.id,
            bid_response.total_cost, optimal_strategy.total_cost,
            bid_response.representability_rate,
            success, f"Smart bid - {optimal_strategy.zone} zone" if success else "Smart bid failed"
        )
        
        if success:
            # Обновляем текущую ставку в БД (общая стоимость с опциями)
            self.db.update_ad_rate(ad.ad_id, optimal_strategy.total_cost)
            logger.info(f"Successfully placed smart bid {optimal_strategy.total_cost} UAH for ad {ad.ad_id} ({optimal_strategy.zone} zone)")
        else:
            logger.error(f"Failed to place smart bid for ad {ad.ad_id}")
        
        return success
    
    def run_single_cycle(self) -> Dict[str, int]:
        """
        Запуск одного цикла переставления для всех активных объявлений
        
        Returns:
            Статистика выполнения
        """
        logger.info("Starting bidder cycle")
        start_time = time.time()
        
        stats = {
            'total_ads': 0,
            'processed': 0,
            'bids_placed': 0,
            'errors': 0,
            'users_processed': 0
        }
        
        # Получаем все объявления с включенным автопереставлением
        ads = self.db.get_ads_for_rebid()
        stats['total_ads'] = len(ads)
        
        if not ads:
            logger.info("No ads found for rebidding")
            return stats
        
        # Группируем по пользователям для эффективности
        ads_by_user = {}
        for ad in ads:
            if ad.user_id not in ads_by_user:
                ads_by_user[ad.user_id] = []
            ads_by_user[ad.user_id].append(ad)
        
        logger.info(f"Found {len(ads)} ads from {len(ads_by_user)} users for processing")
        
        # Обрабатываем каждого пользователя
        for user_id, user_ads in ads_by_user.items():
            user = self.db.get_user(user_id)
            if not user:
                logger.error(f"User {user_id} not found in database")
                stats['errors'] += len(user_ads)
                continue
            
            logger.info(f"Processing {len(user_ads)} ads for user {user_id}")
            stats['users_processed'] += 1
            
            # Обрабатываем объявления пользователя
            for ad in user_ads:
                try:
                    success = self.process_ad(ad, user)
                    stats['processed'] += 1
                    if success:
                        # Здесь мы считаем успехом любую успешную обработку,
                        # даже если ставка не была сделана
                        pass
                except Exception as e:
                    logger.error(f"Error processing ad {ad.ad_id}: {e}")
                    stats['errors'] += 1
                    self.db.log_bid_attempt(
                        ad.ad_id, user.id, 0, 0, 0, False, str(e)
                    )
            
            # Небольшая пауза между пользователями
            time.sleep(1)
        
        # Закрываем все сессии
        self.auth.logout_all()
        
        elapsed_time = time.time() - start_time
        logger.info(f"Bidder cycle completed in {elapsed_time:.2f}s. Stats: {stats}")
        
        return stats
    
    def run_continuous(self, interval: int = None) -> None:
        """
        Запуск непрерывного режима переставления
        
        Args:
            interval: Интервал между циклами в секундах
        """
        if interval is None:
            interval = config.bidder_interval
        
        logger.info(f"Starting continuous bidder with {interval}s interval")
        
        try:
            while True:
                self.run_single_cycle()
                logger.info(f"Sleeping for {interval} seconds...")
                time.sleep(interval)
        except KeyboardInterrupt:
            logger.info("Bidder stopped by user")
        except Exception as e:
            logger.error(f"Bidder crashed: {e}")
            raise
        finally:
            self.auth.logout_all()
    
    def get_stats(self) -> Dict[str, Any]:
        """Получение статистики работы bidder'а"""
        ads = self.db.get_ads_for_rebid()
        users = self.db.get_all_users()
        recent_history = self.db.get_bid_history(limit=100)
        
        return {
            'active_ads': len(ads),
            'total_users': len(users),
            'recent_bids': len([h for h in recent_history if h['success']]),
            'recent_errors': len([h for h in recent_history if not h['success']]),
        }