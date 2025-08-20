from fastapi import FastAPI, Request, BackgroundTasks, Depends
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
import asyncio
import os
from contextlib import asynccontextmanager
import logging
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded

from database import Database
from bidder import RieltorBidder
from web.routes import users, ads, bidder as bidder_routes
from web.auth import routes as auth_routes
from web.auth.dependencies import get_optional_current_user, WebUserResponse
from web.middleware.auth import AuthMiddleware, AdminModeMiddleware

logger = logging.getLogger(__name__)

# Глобальные объекты
db = Database()
rieltor_bidder = RieltorBidder(db)
bidder_task = None

@asynccontextmanager  
async def lifespan(app: FastAPI):
    # Startup
    logger.info("Starting web application")
    yield
    # Shutdown
    global bidder_task
    if bidder_task and not bidder_task.done():
        bidder_task.cancel()
        logger.info("Cancelled bidder task")

# Проверяем режим работы
ADMIN_MODE = os.getenv("ADMIN_MODE", "false").lower() == "true"

# Rate limiter
limiter = Limiter(key_func=get_remote_address)

app = FastAPI(
    title="Rieltor Bidder Web Interface",
    description="Веб-интерфейс для управления автопереставлятелем ставок Rieltor.ua",
    version="1.0.0",
    lifespan=lifespan
)

# Rate limiting exception handler
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

# Добавляем middleware
if not ADMIN_MODE:
    app.add_middleware(AuthMiddleware)

app.add_middleware(AdminModeMiddleware, admin_mode=ADMIN_MODE)

# Статические файлы и шаблоны
app.mount("/static", StaticFiles(directory="web/static"), name="static")
templates = Jinja2Templates(directory="web/templates")

# Подключаем API роуты
app.include_router(auth_routes.router, prefix="/api/auth", tags=["auth"])
app.include_router(users.router, prefix="/api/users", tags=["users"])
app.include_router(ads.router, prefix="/api/ads", tags=["ads"])
app.include_router(bidder_routes.router, prefix="/api/bidder", tags=["bidder"])

# Веб-страницы
@app.get("/", response_class=HTMLResponse)
async def root(request: Request, current_user: WebUserResponse = Depends(get_optional_current_user)):
    """Главная страница - перенаправление в зависимости от аутентификации"""
    if not ADMIN_MODE and not current_user:
        return RedirectResponse(url="/login")
    return RedirectResponse(url="/dashboard")

@app.get("/login", response_class=HTMLResponse) 
async def login_page(request: Request):
    """Страница входа в систему"""
    return templates.TemplateResponse("auth/login.html", {"request": request})

@app.get("/register", response_class=HTMLResponse)
async def register_page(request: Request):
    """Страница регистрации"""
    return templates.TemplateResponse("auth/register.html", {"request": request})

@app.get("/debug-auth")
async def debug_auth(request: Request, current_user: WebUserResponse = Depends(get_optional_current_user)):
    """Отладка аутентификации"""
    import logging
    logging.basicConfig(level=logging.DEBUG)
    logger = logging.getLogger(__name__)
    
    # Get raw cookie
    access_token = request.cookies.get("access_token")
    logger.error(f"DEBUG: Raw access_token cookie: {access_token[:50] + '...' if access_token else 'None'}")
    logger.error(f"DEBUG: ADMIN_MODE: {ADMIN_MODE}")
    logger.error(f"DEBUG: current_user from dependency: {current_user}")
    
    return {
        "admin_mode": ADMIN_MODE,
        "current_user": current_user.dict() if current_user else None,
        "has_cookie": access_token is not None,
        "cookie_prefix": access_token[:50] if access_token else None
    }

@app.get("/dashboard", response_class=HTMLResponse)
async def dashboard(request: Request, current_user: WebUserResponse = Depends(get_optional_current_user)):
    """Главная страница - дашборд"""
    import logging
    logging.basicConfig(level=logging.DEBUG)
    logger = logging.getLogger(__name__)
    
    logger.error(f"DEBUG DASHBOARD: ADMIN_MODE={ADMIN_MODE}, current_user={current_user}")
    
    # Если не в админ-режиме и пользователь не аутентифицирован, перенаправляем на логин
    if not ADMIN_MODE and not current_user:
        logger.error("DEBUG: Redirecting to login - no user authenticated")
        return RedirectResponse(url="/login")
    
    context = {"request": request}
    if current_user:
        context["current_user"] = current_user
    return templates.TemplateResponse("dashboard.html", context)

@app.get("/users", response_class=HTMLResponse)
async def users_page(request: Request, current_user: WebUserResponse = Depends(get_optional_current_user)):
    """Страница управления пользователями"""
    # В админ-режиме доступна всем, в обычном режиме - только аутентифицированным пользователям
    if not ADMIN_MODE and not current_user:
        return RedirectResponse(url="/login")
    
    context = {"request": request}
    if current_user:
        context["current_user"] = current_user
    return templates.TemplateResponse("users.html", context)

@app.get("/ads", response_class=HTMLResponse)
async def ads_page(request: Request, current_user: WebUserResponse = Depends(get_optional_current_user)):
    """Страница управления объявлениями"""
    # Если не в админ-режиме и пользователь не аутентифицирован, перенаправляем на логин
    if not ADMIN_MODE and not current_user:
        return RedirectResponse(url="/login")
    
    context = {"request": request}
    if current_user:
        context["current_user"] = current_user
    return templates.TemplateResponse("ads.html", context)

@app.get("/history", response_class=HTMLResponse)
async def history_page(request: Request, current_user: WebUserResponse = Depends(get_optional_current_user)):
    """Страница истории ставок"""
    # Если не в админ-режиме и пользователь не аутентифицирован, перенаправляем на логин
    if not ADMIN_MODE and not current_user:
        return RedirectResponse(url="/login")
    
    context = {"request": request}
    if current_user:
        context["current_user"] = current_user
    return templates.TemplateResponse("history.html", context)

@app.exception_handler(404)
async def not_found_handler(request: Request, exc):
    return templates.TemplateResponse("404.html", {"request": request}, status_code=404)

@app.exception_handler(500)
async def server_error_handler(request: Request, exc):
    logger.error(f"Server error: {exc}")
    return templates.TemplateResponse("500.html", {"request": request}, status_code=500)