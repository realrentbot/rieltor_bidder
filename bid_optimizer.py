"""
Сервис оптимизации ставок с учетом тарифных зон Rieltor.ua
"""

from typing import Optional
from models import BidStrategy
import logging

logger = logging.getLogger(__name__)

class BidOptimizer:
    """Оптимизатор ставок с учетом тарифных зон и опций"""
    
    # Константы стоимости опций
    AUTOUPDATE_COST = 49
    BIG_PHOTO_COST = 99
    LUN_BIRD_TOP_COST = 499
    
    # Границы тарифных зон
    ZONE_AUTOUPDATE_START = 248
    ZONE_BIG_PHOTO_START = 348
    ZONE_LUN_BIRD_TOP_START = 648
    
    def calculate_optimal_strategy(self, target_cost: int, max_budget: int) -> Optional[BidStrategy]:
        """
        Рассчитывает оптимальную стратегию ставки для достижения целевой суммы
        
        Args:
            target_cost: Целевая сумма для перебития конкурента
            max_budget: Максимальный бюджет пользователя
            
        Returns:
            Оптимальная стратегия ставки или None если превышен бюджет
        """
        if target_cost > max_budget:
            logger.warning(f"Target cost {target_cost} exceeds max budget {max_budget}")
            return None
        
        if target_cost < self.ZONE_AUTOUPDATE_START:
            # Зона 1: Только базовая ставка (до 248)
            return BidStrategy(
                target_cost=target_cost,
                base_rate=target_cost,
                zone="basic"
            )
        
        elif target_cost <= self.ZONE_BIG_PHOTO_START:
            # Зона 2: Автообновление оптимально (248-348)
            base_rate = target_cost - self.AUTOUPDATE_COST
            return BidStrategy(
                target_cost=target_cost,
                base_rate=base_rate,
                autoupdate=True,
                zone="autoupdate"
            )
        
        elif target_cost < self.ZONE_LUN_BIRD_TOP_START:
            # Зона 3: Большое фото оптимально (348-647)
            base_rate = target_cost - self.BIG_PHOTO_COST
            return BidStrategy(
                target_cost=target_cost,
                base_rate=base_rate,
                big_photo=True,
                zone="big_photo"
            )
        
        else:
            # Зона 4: ЛУН + Bird TOP оптимально (648+)
            if target_cost >= self.ZONE_LUN_BIRD_TOP_START:
                # Используем минимальную базовую ставку + ЛУН + Bird TOP
                return BidStrategy(
                    target_cost=target_cost,
                    base_rate=149,  # Минимальная базовая ставка
                    lun_bird_top=True,
                    zone="lun_bird_top"
                )
            else:
                # Если цель меньше 648, но больше 347 - используем большое фото
                base_rate = target_cost - self.BIG_PHOTO_COST
                return BidStrategy(
                    target_cost=target_cost,
                    base_rate=base_rate,
                    big_photo=True,
                    zone="big_photo"
                )
    
    def get_next_bid_increment(self, current_total_cost: int, competitor_rate: int, max_budget: int) -> Optional[BidStrategy]:
        """
        Рассчитывает следующую оптимальную ставку для перебития конкурента
        
        Args:
            current_total_cost: Текущая общая стоимость нашей ставки
            competitor_rate: Ставка конкурента для перебития
            max_budget: Максимальный бюджет
            
        Returns:
            Стратегия для перебития конкурента или None
        """
        target_cost = competitor_rate + 1  # Минимальная сумма для перебития
        return self.calculate_optimal_strategy(target_cost, max_budget)
    
    def compare_strategies(self, strategy_a: BidStrategy, strategy_b: BidStrategy) -> BidStrategy:
        """
        Сравнивает две стратегии и возвращает более эффективную
        
        Args:
            strategy_a: Первая стратегия
            strategy_b: Вторая стратегия
            
        Returns:
            Более эффективная стратегия
        """
        # Приоритет: меньшая стоимость при равной эффективности
        if strategy_a.total_cost <= strategy_b.total_cost:
            return strategy_a
        return strategy_b
    
    def is_zone_change_beneficial(self, current_strategy: BidStrategy, new_target: int) -> bool:
        """
        Проверяет, выгодно ли изменить тарифную зону
        
        Args:
            current_strategy: Текущая стратегия
            new_target: Новая целевая сумма
            
        Returns:
            True если смена зоны выгодна
        """
        new_strategy = self.calculate_optimal_strategy(new_target, new_target + 100)
        
        if not new_strategy:
            return False
        
        # Смена зоны выгодна если:
        # 1. Новая зона дает больше возможностей (опций)
        # 2. Или экономит деньги при той же эффективности
        
        current_options_count = sum([
            current_strategy.autoupdate,
            current_strategy.big_photo, 
            current_strategy.lun_bird_top
        ])
        
        new_options_count = sum([
            new_strategy.autoupdate,
            new_strategy.big_photo,
            new_strategy.lun_bird_top
        ])
        
        # Больше опций = лучше
        if new_options_count > current_options_count:
            return True
        
        # При равных опциях - меньшая стоимость лучше
        if new_options_count == current_options_count:
            return new_strategy.total_cost <= current_strategy.total_cost
        
        return False
    
    def get_strategy_description(self, strategy: BidStrategy) -> str:
        """
        Возвращает описание стратегии для логирования
        """
        options = []
        if strategy.autoupdate:
            options.append(f"Автообновление(+{self.AUTOUPDATE_COST})")
        if strategy.big_photo:
            options.append(f"Большое фото(+{self.BIG_PHOTO_COST})")
        if strategy.lun_bird_top:
            options.append(f"ЛУН+Bird TOP(+{self.LUN_BIRD_TOP_COST})")
        
        options_str = ", ".join(options) if options else "Нет опций"
        
        return f"Зона: {strategy.zone}, Базовая ставка: {strategy.base_rate}, Опции: {options_str}, Итого: {strategy.total_cost}"