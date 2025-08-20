# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Development Commands

### Setup and Installation
```bash
# Recommended: use virtual environment
python -m venv venv
source venv/bin/activate  # Linux/Mac
# venv\Scripts\activate   # Windows

pip install -r requirements.txt

# For web interface support, also install:
pip install fastapi uvicorn jinja2

# For security features, also install:
pip install slowapi cryptography

cp .env.example .env
# Edit .env file with your configuration
python main.py test  # Test connection to Rieltor.ua
```

### Running the Application
```bash
# Single run
python main.py bidder run

# Continuous mode with custom interval  
python main.py bidder run --continuous --interval 180

# Check status and history
python main.py bidder status
python main.py history --limit 50
```

### User and Ad Management
```bash
python main.py user add --phone "+380501234567" --password "password" --name "Name"
python main.py ad add --user-id 1 --ad-id 12345 --max-bid 1000
python main.py ad toggle --user-id 1 --ad-id 12345  # Enable/disable auto-bidding
python main.py ad update-max-bid --user-id 1 --ad-id 12345 --max-bid 2000  # Update bid limit
python main.py ad delete --user-id 1 --ad-id 12345  # Delete ad from tracking (with confirmation)
python main.py ad list --user-id 1  # List user's ads
```

### Testing and Debugging
```bash
export LOG_LEVEL=DEBUG  # Enable verbose logging
python main.py test     # Connection testing

# Debug API responses and data structures
python debug_api.py <ad_id> <user_id>  # Analyze API response format

# Run smart bidding tests (offline, no real API calls)
python test_smart_bidding.py  # Test bidding logic in various scenarios
```

### Code Quality and Linting
```bash
# Note: No specific linting/formatting tools configured
# Standard Python linting can be applied as needed
python -m py_compile *.py  # Basic syntax check
```

### Web Interface (Alternative to CLI)
```bash
# Start web server (FastAPI)
python -m web.app

# Or using uvicorn directly
uvicorn web.app:app --host 0.0.0.0 --port 8000 --reload

# Admin mode for development/transition (bypass authentication)
export ADMIN_MODE=true
uvicorn web.app:app --reload
```

## Architecture Overview

**Technology:** Python application with dual interfaces (CLI + Web) and SQLite database for Rieltor.ua real estate platform automation.

**Core Components:**
- `main.py` - CLI interface using Click framework
- `bidder.py` - Smart bidding algorithm with Rieltor.ua pricing zones logic
- `bid_optimizer.py` - Service for optimal bid calculations considering pricing zones
- `api.py` - Rieltor.ua API integration layer
- `auth.py` - Session management and authentication
- `database.py` - SQLite operations (users, ads, bid_history tables)
- `models.py` - Dataclasses with JSON serialization
- `config.py` - Environment-based configuration management
- `crypto_utils.py` - CLI password encryption/decryption utilities
- `web/` - FastAPI web application with HTML templates and REST routes
- `debug_api.py` - API response analysis tool for debugging

**Key API Endpoints:**
- `/api/offers/pickup-item/{ad_id}/` - Get detailed ad information with placeScale
- `/api/offers/list/` - Get user's ads list with representability status
- `/api/offers/bid/{ad_id}/` - Place bid on specific ad

**Key Architecture Patterns:**
- Dual interface architecture: CLI (Click) + Web (FastAPI) sharing business logic
- Layered architecture: Interface → Business Logic → Data Access → API Integration
- Environment-based configuration via python-dotenv
- Context managers for database connections
- Type hints throughout codebase
- Dataclass models with JSON serialization support

## Business Logic - Rieltor.ua Pricing Zones

The application implements sophisticated bidding based on Rieltor.ua's pricing tiers:

- **< 248 UAH:** Standard placement
- **248-647 UAH:** "Quickly" feature (bid - 99 UAH)
- **648-746 UAH:** "Bird Premium" feature (bid - 499 UAH) 
- **747+ UAH:** Combined features (bid - 598 UAH)

## Smart Bidding Logic

The bidder uses intelligent algorithms to optimize bidding:

- **Representative Status Detection:** Checks `representability` field (1=representative, others=not representative)
- **Leadership Analysis:** Compares `current_rate >= repr_rate` to avoid unnecessary bids when already leading
- **Real-time Synchronization:** Updates `current_rate` from API response to ensure accurate decisions
- **Competitor Rate Detection:** Uses `_get_competitor_rate()` to parse `placeScale` data for next position
- **Pricing Zone Calculation:** Automatically applies Rieltor.ua pricing rules and additional costs
- **Budget Protection:** Respects user-defined maximum bid limits and disables auto-bidding when exceeded

**Critical Logic Flows:**
1. Fetch ad details from API (`/api/offers/pickup-item/` + `/api/offers/list/`)
2. Sync `current_rate` from API to database if changed
3. Check `representability == 1` → stop if already representative
4. Check `representability < 0` → stop if group restriction (cannot become representative)
5. Check `current_rate >= repr_rate` → stop if already leading
6. Calculate `new_rate = repr_rate + min_increment` and validate against `max_bid`
7. Place bid and log result

**Group Restrictions:**
- `representability = -3` indicates group has existing representative
- System detects "group_has_a_promoted_realty" restriction
- Auto-bidding remains enabled (restriction may change)
- Prevents wasteful spending on impossible representative bids

## Database Schema

**Tables:**
- `users` - Authentication credentials for Rieltor.ua accounts
- `rieltor_ads` - Ad tracking settings (ad_id, max_bid, automatic_rebid, current_rate)
- `bid_history` - Complete audit trail of bidding attempts with success/failure status

**Key Fields:**
- `current_rate` - Real-time synchronized bid amount from Rieltor.ua API
- `representability` - Representative status (0=not representative, 1=representative, 2=other status)
- `automatic_rebid` - Auto-bidding enabled/disabled flag

**Security Updates:**
- `users.password_hash` - bcrypt hash for web authentication (CLI users)
- `users.encrypted_password` - AES-256 encrypted password for Rieltor.ua API calls
- Automatic migration of existing plaintext passwords to encrypted format

**Web Authentication Tables:**
- `web_users` - Web interface users with JWT authentication
  - Links to Rieltor users via `rieltor_user_id` foreign key
  - Stores `email` for login and `password_hash` (bcrypt)
  - Separate from CLI user credentials for security isolation

## Configuration

Environment variables in `.env`:
- `DATABASE_PATH` - SQLite database file path
- `LOG_LEVEL` - Logging verbosity (DEBUG, INFO, WARNING, ERROR)
- `LOG_FILE` - Log file path
- `LOG_TO_CONSOLE` - Enable console logging
- `BIDDER_INTERVAL` - Default cycle interval in seconds
- `MIN_BID_INCREMENT` - Minimum bid increment amount
- `API_TIMEOUT` - HTTP request timeout
- `MAX_RETRIES` - Maximum API retry attempts
- `USER_AGENT` - HTTP User-Agent header for requests
- `TELEGRAM_BOT_TOKEN` - Telegram bot token for notifications (optional)
- `TELEGRAM_CHAT_ID` - Telegram chat ID for notifications (optional)
- `JWT_SECRET_KEY` - Secret key for JWT token signing (**MUST be set in production**)
- `ACCESS_TOKEN_EXPIRE_HOURS` - JWT token expiration time in hours (default: 24)
- `ADMIN_MODE` - Enable admin mode for development/transition (true/false, default: false)
- `CLI_MASTER_KEY` - Master key for CLI password encryption (**MUST be set in production**)
- `PRODUCTION` or `ENVIRONMENT=production` - Enables production security settings (HTTPS cookies, strict SameSite)

## Extension Points

- **New CLI commands:** Add to click groups in `main.py` (e.g., `ad update-max-bid`, `ad delete`)
- **Web routes:** Add new routes in `web/routes/` directory
- **Bidding strategies:** Modify logic in `bidder.py` and `bid_optimizer.py` (representative detection, pricing zones, group restrictions)
- **API methods:** Extend `RieltorAPI` class in `api.py` (new endpoints, data parsing)
- **Data models:** Add to `models.py` and update database schema in `database.py`
- **Database operations:** Add new methods in `database.py` (e.g., `delete_ad()`)
- **Web templates:** Add HTML templates in `web/templates/`
- **Testing:** Add new test scenarios to `test_smart_bidding.py` for offline testing

## Important Notes

- Application manages real estate ad bidding automation for Rieltor.ua platform
- Dual interface: CLI for automation/scripting, web interface for manual management
- **Smart bidding algorithms** prevent unnecessary spending and optimize bid placement
- **Real-time synchronization** ensures accurate bid decisions based on current market state
- **Representative status detection** automatically stops bidding when leading position achieved
- **Group restriction detection** prevents wasteful bidding when representative status impossible
- All operations are logged for audit purposes with detailed success/failure tracking
- Database uses row-level locking for concurrent safety
- Session management handles Rieltor.ua authentication automatically
- Comprehensive error handling with automatic recovery and bid limit protection
- FastAPI web interface provides REST API and HTML dashboard  
- Business logic shared between CLI and web interfaces with consistent behavior
- **Secure authentication system** with JWT tokens and bcrypt password hashing
- **User isolation** - each web user sees only their own Rieltor account data
- **Admin mode support** for development and transition period via `ADMIN_MODE=true`
- **Dual authentication model** - separate web users linked to existing Rieltor CLI users

## Authentication System

**Security Features:**
- JWT tokens with configurable expiration (default 24 hours)
- bcrypt password hashing with salt for web users
- AES-256 encryption for CLI user passwords (reversible for API authentication)
- HTTP-only secure cookies for token storage
- CSRF protection via SameSite cookie settings
- Password strength validation (8+ chars, mixed case, numbers)
- User session isolation and automatic logout
- Rate limiting for authentication endpoints (5 login, 3 register per minute)
- Failed login attempt logging with IP tracking
- Production security mode (secure cookies, strict SameSite)
- No plaintext credential logging or debug file creation

**Authentication Flow:**
1. **Registration:** User creates web account linked to existing Rieltor CLI user
2. **Login:** Email/password authentication returns JWT token stored in secure cookie  
3. **Authorization:** Middleware validates JWT on protected routes, redirects to login if invalid
4. **User Context:** Each request includes current user context for data isolation

**Web Interface Modes:**
- **User Mode** (default): Authenticated users see only their own data
- **Admin Mode**: Development/transition mode with full access (set `ADMIN_MODE=true`)

## Security Checklist for Production

**CRITICAL - Must be set before production deployment:**

1. **Environment Variables:**
   ```bash
   # Generate secure keys
   JWT_SECRET_KEY=your_secure_jwt_secret_at_least_32_characters_long
   CLI_MASTER_KEY=your_secure_master_key_for_cli_password_encryption
   PRODUCTION=true  # Enables secure cookies and strict SameSite
   ```

2. **Database Security:**
   - CLI user passwords are automatically encrypted with AES-256
   - Web user passwords are hashed with bcrypt + salt
   - Automatic migration from plaintext passwords on first startup

3. **Web Security:**
   - Rate limiting: 5 login attempts per minute, 3 registration attempts per minute
   - Failed login attempts logged with IP addresses
   - HTTP-only secure cookies in production mode
   - No debug files created with credentials

4. **Network Security:**
   - Use HTTPS in production (required for secure cookies)

## 🚀 Production Deployment

The application is containerized and ready for production deployment on Hetzner VPS:

### Quick Deploy Commands
```bash
# Clone repository
git clone https://github.com/YOUR_USERNAME/rieltor-bidder.git
cd rieltor-bidder

# Configure environment
cp .env.production .env
nano .env  # Edit with your production values

# Deploy with Docker Compose
./deploy.sh
```

### 🏗️ Production Architecture
- **Containerization:** Docker + Docker Compose
- **Reverse Proxy:** Nginx with SSL termination
- **Security:** Role-based access control (admin/user roles)
- **Monitoring:** Health checks and structured logging
- **Backup:** Automated database backup strategies
- **CI/CD:** GitHub Actions for automated deployment

### 📋 VPS Requirements
- **Provider:** Hetzner Cloud (recommended)
- **Specs:** Minimum 2GB RAM, 20GB SSD
- **OS:** Ubuntu 20.04+ or Debian 11+
- **Docker:** 20.10+ with Docker Compose 2.0+
- **Domain:** Optional but recommended for SSL

### 🔐 Role-Based Security System
- **Admin Users:** Full access to all data and users
- **Regular Users:** Access only to their own data and ads
- **Authentication:** JWT tokens with secure HTTP-only cookies
- **Password Security:** bcrypt hashing + AES-256 CLI encryption

### 📊 Key Production Features
- **SSL/TLS:** Let's Encrypt integration
- **Rate Limiting:** API and authentication endpoint protection  
- **Health Monitoring:** Automated container health checks
- **Log Management:** Structured logging with rotation
- **Database Security:** Encrypted passwords and secure migrations
- **Session Management:** Automatic logout and token expiration

### 📁 Production File Structure
```
├── Dockerfile                 # Container configuration
├── docker-compose.yml         # Multi-service orchestration
├── nginx.conf                 # Reverse proxy configuration
├── .env.production           # Production environment template
├── deploy.sh                 # Automated deployment script
├── DEPLOY.md                 # Detailed deployment guide
└── .github/workflows/        # CI/CD automation
    └── deploy.yml            # GitHub Actions workflow
```

### 🔧 Management Commands
```bash
# Deploy/Update application
./deploy.sh

# Monitor logs
docker-compose logs -f

# Restart services
docker-compose restart

# Backup database
cp data/rieltor.db backups/rieltor-$(date +%Y%m%d).db

# Update from Git
git pull origin main && ./deploy.sh
```

For detailed deployment instructions, see [DEPLOY.md](DEPLOY.md)
   - Configure proper firewall rules
   - Consider placing behind reverse proxy (nginx/apache)

**Security Features Enabled:**
- ✅ Password encryption/hashing
- ✅ Rate limiting on auth endpoints  
- ✅ Failed login attempt logging
- ✅ Secure cookie settings
- ✅ No credential debugging/logging
- ✅ JWT token expiration
- ✅ Password strength validation