from dataclasses import dataclass
from typing import Optional, Dict
from dataclasses_json import dataclass_json


@dataclass_json
@dataclass
class User:
    """Пользователь с учетными данными Rieltor.ua"""
    id: int
    phone: str
    password: str
    name: Optional[str] = None


@dataclass_json
@dataclass
class RieltorAd:
    """Объявление на Rieltor.ua для автопереставления"""
    ad_id: int
    user_id: int
    max_bid: int
    automatic_rebid: bool = True
    autoupdate: bool = False
    bird_premium: bool = False
    daily_cost: int = 0
    representability: bool = False
    quickly: bool = False
    current_rate: int = 0
    

@dataclass_json
@dataclass
class BidResponse:
    """Ответ API при получении данных объявления"""
    representability_rate: int
    current_rate: int
    is_bird_publication_enabled: bool
    form_quickly: bool = False
    # Новые поля для работы с placeScale
    current_place: int = 0  # текущая позиция (realCityPlace)
    place_scale: Dict[int, int] = None  # карта позиций и ставок {позиция: ставка}
    min_rate: int = 0  # минимальная ставка (minRentaRate)
    representability: int = 0  # статус представителя (1 = представитель)
    # Опции и их стоимости
    bird_premium: bool = False  # Bird Premium включен
    lun_top: bool = False  # LUN TOP включен
    quickly: bool = False  # Quickly включен
    cost_bird_premium: int = 0  # стоимость Bird Premium
    cost_lun_top: int = 0  # стоимость LUN TOP  
    cost_quickly: int = 0  # стоимость Quickly
    total_cost: int = 0  # общая стоимость с опциями
    
    def __post_init__(self):
        if self.place_scale is None:
            self.place_scale = {}


@dataclass_json
@dataclass
class BidStrategy:
    """Стратегия оптимальной ставки с учетом опций"""
    target_cost: int  # Целевая сумма для достижения
    base_rate: int    # Базовая ставка (rate)
    autoupdate: bool = False      # Автообновление (+49)
    big_photo: bool = False       # Большое фото + метка (+99)
    lun_bird_top: bool = False    # ЛУН + Bird TOP (+499)
    total_cost: int = 0           # Общая стоимость
    zone: str = "basic"           # Тарифная зона
    
    def __post_init__(self):
        """Автоматический расчет общей стоимости"""
        self.total_cost = self.base_rate
        if self.autoupdate:
            self.total_cost += 49
        if self.big_photo:
            self.total_cost += 99
        if self.lun_bird_top:
            self.total_cost += 499


@dataclass_json
@dataclass
class AdListItem:
    """Элемент списка объявлений"""
    id: int
    title: str
    status: int
    price: int
    created_at: str