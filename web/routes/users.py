from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel
from typing import List, Optional
import os

from models import User
from database import Database
from web.auth.dependencies import get_optional_current_user, WebUserResponse, is_admin_user

router = APIRouter()

class UserCreate(BaseModel):
    phone: str
    password: str
    name: Optional[str] = None

class UserResponse(BaseModel):
    id: int
    phone: str
    name: Optional[str]
    ads_count: int = 0
    active_ads_count: int = 0

@router.get("/", response_model=List[UserResponse])
async def get_users(
    current_user: WebUserResponse = Depends(get_optional_current_user),
    is_admin: bool = Depends(is_admin_user)
):
    """Получение списка пользователей"""
    db = Database()
    
    if not current_user:
        raise HTTPException(status_code=401, detail="Требуется аутентификация")
    
    # Администратор видит всех пользователей, обычный пользователь - только себя
    if is_admin:
        users = db.get_all_users()
    else:
        # Обычный пользователь видит только себя
        user = db.get_user(current_user.rieltor_user_id)
        users = [user] if user else []

    result = []
    for user in users:
        ads = db.get_ads_by_user(user.id)
        result.append(UserResponse(
            id=user.id,
            phone=user.phone,
            name=user.name,
            ads_count=len(ads),
            active_ads_count=len([ad for ad in ads if ad.automatic_rebid])
        ))

    return result

@router.post("/", response_model=UserResponse)  
async def create_user(user: UserCreate):
    """Создание нового пользователя"""
    db = Database()

    try:
        user_id = db.create_user(user.phone, user.password, user.name)
        return UserResponse(
            id=user_id,
            phone=user.phone,
            name=user.name,
            ads_count=0,
            active_ads_count=0
        )
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Ошибка создания пользователя: {str(e)}")

@router.get("/{user_id}", response_model=UserResponse)
async def get_user(user_id: int):
    """Получение пользователя по ID"""
    db = Database()
    user = db.get_user(user_id)

    if not user:
        raise HTTPException(status_code=404, detail="Пользователь не найден")

    ads = db.get_ads_by_user(user_id)
    return UserResponse(
        id=user.id,
        phone=user.phone,
        name=user.name,
        ads_count=len(ads),
        active_ads_count=len([ad for ad in ads if ad.automatic_rebid])
    )