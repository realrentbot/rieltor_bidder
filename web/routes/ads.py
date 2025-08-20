from fastapi import APIRouter, HTTPException, Query, Depends
from pydantic import BaseModel
from typing import List, Optional
import os

from models import RieltorAd
from database import Database
from web.auth.dependencies import get_optional_current_user, WebUserResponse, is_admin_user

router = APIRouter()

class AdCreate(BaseModel):
    ad_id: int
    user_id: int
    max_bid: int
    automatic_rebid: bool = True

class AdUpdate(BaseModel):
    max_bid: int
    automatic_rebid: bool
    autoupdate: bool = False
    quickly: bool = False
    bird_premium: bool = False

class AdResponse(BaseModel):
    ad_id: int
    user_id: int
    user_phone: str
    max_bid: int
    current_rate: int
    automatic_rebid: bool
    autoupdate: bool = False
    quickly: bool = False
    bird_premium: bool = False

@router.get("/", response_model=List[AdResponse])
async def get_ads(
    current_user: WebUserResponse = Depends(get_optional_current_user),
    is_admin: bool = Depends(is_admin_user),
    user_id: Optional[int] = Query(None)
):
    """Получение списка объявлений"""
    db = Database()
    
    if not current_user:
        raise HTTPException(status_code=401, detail="Требуется аутентификация")
    
    # Администратор видит все объявления, обычный пользователь - только свои
    if is_admin:
        if user_id:
            ads = db.get_ads_by_user(user_id)
        else:
            ads = db.get_ads_for_rebid()
    else:
        # Обычный пользователь видит только свои объявления
        ads = db.get_ads_by_user(current_user.rieltor_user_id)

    result = []
    for ad in ads:
        user = db.get_user(ad.user_id)
        result.append(AdResponse(
            ad_id=ad.ad_id,
            user_id=ad.user_id,
            user_phone=user.phone if user else "Unknown",
            max_bid=ad.max_bid,
            current_rate=ad.current_rate,
            automatic_rebid=ad.automatic_rebid,
            autoupdate=ad.autoupdate,
            quickly=ad.quickly,
            bird_premium=ad.bird_premium
        ))

    return result

@router.post("/", response_model=AdResponse)
async def create_ad(ad: AdCreate):
    """Добавление объявления для отслеживания"""
    db = Database()

    # Проверяем существование пользователя
    user = db.get_user(ad.user_id)
    if not user:
        raise HTTPException(status_code=404, detail="Пользователь не найден")

    try:
        rieltor_ad = RieltorAd(
            ad_id=ad.ad_id,
            user_id=ad.user_id,
            max_bid=ad.max_bid,
            automatic_rebid=ad.automatic_rebid
        )

        db.create_ad(rieltor_ad)

        return AdResponse(
            ad_id=ad.ad_id,
            user_id=ad.user_id,
            user_phone=user.phone,
            max_bid=ad.max_bid,
            current_rate=0,
            automatic_rebid=ad.automatic_rebid,
            autoupdate=rieltor_ad.autoupdate,
            quickly=rieltor_ad.quickly,
            bird_premium=rieltor_ad.bird_premium
        )
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Ошибка создания объявления: {str(e)}")

@router.put("/{ad_id}", response_model=AdResponse)
async def update_ad(ad_id: int, ad_update: AdUpdate, user_id: int = Query(...)):
    """Обновление настроек объявления"""
    db = Database()
    
    # Получаем существующее объявление
    ads = db.get_ads_by_user(user_id)
    existing_ad = next((a for a in ads if a.ad_id == ad_id), None)
    
    if not existing_ad:
        raise HTTPException(status_code=404, detail="Объявление не найдено")
    
    # Получаем пользователя
    user = db.get_user(user_id)
    if not user:
        raise HTTPException(status_code=404, detail="Пользователь не найден")
    
    try:
        # Создаем обновленное объявление
        updated_ad = RieltorAd(
            ad_id=ad_id,
            user_id=user_id,
            max_bid=ad_update.max_bid,
            automatic_rebid=ad_update.automatic_rebid,
            autoupdate=ad_update.autoupdate,
            quickly=ad_update.quickly,
            bird_premium=ad_update.bird_premium
        )
        
        # Сохраняем изменения
        db.create_ad(updated_ad)  # create_ad обновляет существующие записи
        
        return AdResponse(
            ad_id=ad_id,
            user_id=user_id,
            user_phone=user.phone,
            max_bid=ad_update.max_bid,
            current_rate=existing_ad.current_rate,
            automatic_rebid=ad_update.automatic_rebid,
            autoupdate=ad_update.autoupdate,
            quickly=ad_update.quickly,
            bird_premium=ad_update.bird_premium
        )
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Ошибка обновления объявления: {str(e)}")

@router.put("/{ad_id}/toggle")
async def toggle_ad(ad_id: int, user_id: int = Query(...)):
    """Включение/выключение автопереставления для объявления"""
    db = Database()

    ads = db.get_ads_by_user(user_id)
    ad = next((a for a in ads if a.ad_id == ad_id), None)

    if not ad:
        raise HTTPException(status_code=404, detail="Объявление не найдено")

    if ad.automatic_rebid:
        db.turn_off_autorebid(user_id, ad_id)
        status = "disabled"
    else:
        ad.automatic_rebid = True
        db.create_ad(ad)
        status = "enabled"

    return {"status": status, "ad_id": ad_id}

@router.delete("/{ad_id}")
async def delete_ad(ad_id: int, user_id: int = Query(...)):
    """Удаление объявления из отслеживания"""
    db = Database()
    db.delete_ad(user_id, ad_id)
    return {"status": "deleted", "ad_id": ad_id}