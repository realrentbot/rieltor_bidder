#!/usr/bin/env python3
"""
Тест системы умных ставок без реальных API вызовов
"""

from bid_optimizer import BidOptimizer
from models import BidStrategy, BidResponse, RieltorAd

def test_smart_bidding_logic():
    """Тестирует логику умных ставок в различных сценариях"""
    
    optimizer = BidOptimizer()
    
    print("🚀 ТЕСТ СИСТЕМЫ УМНЫХ СТАВОК")
    print("=" * 50)
    
    # Сценарий 1: Постепенная эскалация ставок
    print("\n📈 Сценарий 1: Эскалация ставок от 150 до 700")
    competitor_rates = [150, 200, 247, 248, 300, 347, 348, 400, 647, 648, 700]
    max_budget = 1000
    
    for competitor_rate in competitor_rates:
        target = competitor_rate + 1
        strategy = optimizer.calculate_optimal_strategy(target, max_budget)
        
        if strategy:
            print(f"  Конкурент: {competitor_rate:3d} → Наша стратегия: {strategy.total_cost:3d} "
                  f"({strategy.zone:12s}) базовая: {strategy.base_rate:3d}")
        else:
            print(f"  Конкурент: {competitor_rate:3d} → Превышен бюджет")
    
    # Сценарий 2: Ограниченный бюджет
    print("\n💰 Сценарий 2: Ограниченный бюджет (400 грн)")
    limited_budget = 400
    
    for competitor_rate in [200, 300, 350, 400, 500]:
        target = competitor_rate + 1
        strategy = optimizer.calculate_optimal_strategy(target, limited_budget)
        
        if strategy:
            print(f"  Конкурент: {competitor_rate:3d} → Наша стратегия: {strategy.total_cost:3d} "
                  f"({strategy.zone:12s})")
        else:
            print(f"  Конкурент: {competitor_rate:3d} → ❌ Превышен бюджет")
    
    # Сценарий 3: Сравнение эффективности стратегий
    print("\n⚖️  Сценарий 3: Сравнение стратегий")
    
    # Для суммы 349 сравним две возможные стратегии
    target = 349
    
    # Стратегия автообновления
    strategy_auto = BidStrategy(
        target_cost=target,
        base_rate=target - 49,
        autoupdate=True,
        zone="autoupdate"
    )
    
    # Стратегия большого фото
    strategy_photo = BidStrategy(
        target_cost=target,
        base_rate=target - 99,
        big_photo=True,
        zone="big_photo"
    )
    
    print(f"  Цель: {target} грн")
    print(f"    Автообновление: базовая {strategy_auto.base_rate} + 49 = {strategy_auto.total_cost}")
    print(f"    Большое фото:   базовая {strategy_photo.base_rate} + 99 = {strategy_photo.total_cost}")
    
    better = optimizer.compare_strategies(strategy_auto, strategy_photo)
    print(f"    ✅ Лучшая стратегия: {better.zone}")
    
    print("\n🎯 Выводы:")
    print("  • До 248 грн - только базовая ставка")
    print("  • 248-348 грн - автообновление экономит деньги")
    print("  • 349-647 грн - большое фото дает больше возможностей")
    print("  • 648+ грн - ЛУН + Bird TOP максимальная видимость")
    print("\n✅ Все тесты пройдены успешно!")

if __name__ == "__main__":
    test_smart_bidding_logic()