from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from pydantic import BaseModel
import asyncio
import logging
import os

from bidder import RieltorBidder
from database import Database
from web.auth.dependencies import get_optional_current_user, WebUserResponse, is_admin_user

router = APIRouter()
logger = logging.getLogger(__name__)

# Глобальная переменная для задачи bidder'а
bidder_task = None

class BidderStatus(BaseModel):
    is_running: bool
    stats: dict

@router.get("/status", response_model=BidderStatus)
async def get_bidder_status(
    current_user: WebUserResponse = Depends(get_optional_current_user),
    is_admin: bool = Depends(is_admin_user)
):
    """Получение статуса bidder'а"""
    global bidder_task
    db = Database()
    
    if not current_user:
        raise HTTPException(status_code=401, detail="Требуется аутентификация")

    is_running = bidder_task is not None and not bidder_task.done()
    
    # Администратор видит общую статистику, обычный пользователь - только свою
    if is_admin:
        rieltor_bidder = RieltorBidder(db)
        stats = rieltor_bidder.get_stats()
    else:
        # Статистика только для текущего пользователя
        user_ads = db.get_ads_by_user(current_user.rieltor_user_id)
        user_ad_ids = [ad.ad_id for ad in user_ads]
        
        # История только по объявлениям текущего пользователя
        recent_history = db.get_bid_history(limit=100)
        user_history = [h for h in recent_history if h.get('ad_id') in user_ad_ids]
        
        stats = {
            'active_ads': len(user_ads),
            'total_users': 1,  # Текущий пользователь
            'recent_bids': len([h for h in user_history if h['success']]),
            'recent_errors': len([h for h in user_history if not h['success']]),
        }

    return BidderStatus(is_running=is_running, stats=stats)

@router.post("/start")
async def start_bidder(interval: int = 300):
    """Запуск bidder'а в непрерывном режиме"""
    global bidder_task

    if bidder_task and not bidder_task.done():
        return {"status": "already_running", "message": "Bidder уже работает"}

    db = Database()
    rieltor_bidder = RieltorBidder(db)

    async def run_bidder():
        logger.info(f"Starting continuous bidder with {interval}s interval")
        while True:
            try:
                rieltor_bidder.run_single_cycle()
                await asyncio.sleep(interval)
            except asyncio.CancelledError:
                logger.info("Bidder task cancelled")
                break
            except Exception as e:
                logger.error(f"Bidder error: {e}")
                await asyncio.sleep(interval)

    bidder_task = asyncio.create_task(run_bidder())
    return {"status": "started", "interval": interval}

@router.post("/stop")
async def stop_bidder():
    """Остановка bidder'а"""
    global bidder_task

    if bidder_task and not bidder_task.done():
        bidder_task.cancel()
        try:
            await bidder_task
        except asyncio.CancelledError:
            pass
        return {"status": "stopped"}

    return {"status": "not_running", "message": "Bidder не был запущен"}

@router.post("/run-once")  
async def run_once():
    """Одиночный запуск bidder'а"""
    db = Database()
    rieltor_bidder = RieltorBidder(db)

    try:
        stats = rieltor_bidder.run_single_cycle()
        return {"status": "completed", "stats": stats}
    except Exception as e:
        logger.error(f"Single run error: {e}")
        return {"status": "error", "message": str(e)}

@router.get("/history")
async def get_bid_history(
    current_user: WebUserResponse = Depends(get_optional_current_user),
    is_admin: bool = Depends(is_admin_user),
    ad_id: int = None, 
    limit: int = 50
):
    """Получение истории ставок"""
    db = Database()
    
    if not current_user:
        raise HTTPException(status_code=401, detail="Требуется аутентификация")
    
    # Администратор видит всю историю, обычный пользователь - только свою
    if is_admin:
        history = db.get_bid_history(ad_id, limit)
    else:
        # Фильтруем историю по объявлениям текущего пользователя
        user_ads = db.get_ads_by_user(current_user.rieltor_user_id)
        user_ad_ids = [ad.ad_id for ad in user_ads]
        
        if ad_id and ad_id not in user_ad_ids:
            # Если запрашиваемое объявление не принадлежит пользователю
            history = []
        else:
            history = db.get_bid_history(ad_id, limit)
            # Фильтруем результаты по объявлениям пользователя
            history = [h for h in history if h.get('ad_id') in user_ad_ids]
    
    return {"history": history}