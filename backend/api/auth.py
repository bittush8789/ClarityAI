import time
import threading
from typing import Dict, Tuple, Optional
from fastapi import HTTPException, Request, status, Depends
from backend.utils.logger import get_logger

logger = get_logger("security_auth")

class IPRateLimiter:
    """
    Thread-safe in-memory IP-based rate limiter.
    Provides simple DDoS/abuse prevention for public API endpoints.
    """
    def __init__(self, requests_limit: int = 30, window_seconds: int = 60):
        self.requests_limit = requests_limit
        self.window_seconds = window_seconds
        self.history: Dict[str, list] = {}
        self.lock = threading.Lock()

    def is_rate_limited(self, ip: str) -> bool:
        with self.lock:
            now = time.time()
            # Initialize or filter history for this IP
            ip_history = self.history.get(ip, [])
            ip_history = [t for t in ip_history if now - t < self.window_seconds]
            
            if len(ip_history) >= self.requests_limit:
                self.history[ip] = ip_history  # update filtered list
                return True
                
            ip_history.append(now)
            self.history[ip] = ip_history
            return False

# Global limiters: 30 uploads/requests per minute
api_limiter = IPRateLimiter(requests_limit=45, window_seconds=60)

def rate_limit_dependency(request: Request):
    """
    FastAPI dependency to enforce simple rate limiting.
    """
    client_ip = request.client.host if request.client else "unknown_ip"
    if api_limiter.is_rate_limited(client_ip):
        logger.warning(f"Rate limit exceeded for IP: {client_ip}")
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Rate limit exceeded. Maximum 45 requests per minute allowed."
        )


# --- JWT AUTHENTICATION STUBS ---
# This layer is configured and ready for production JWT migration.
def get_current_user_optional(request: Request) -> Optional[dict]:
    """
    Stub for extracting authenticated user details from JWT token headers.
    Returns None for guest sessions, or a user dictionary when authorization is provided.
    """
    auth_header = request.headers.get("Authorization")
    if not auth_header:
        return None
        
    try:
        # Expected header: Bearer <jwt_token>
        if auth_header.startswith("Bearer "):
            token = auth_header.split(" ")[1]
            # In a production system:
            # payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
            # return {"user_id": payload.get("sub"), "username": payload.get("username")}
            logger.info("JWT authentication token detected but JWT parser is in simulation stub.")
            return {"user_id": 1, "username": "simulated_user"}
    except Exception as e:
        logger.warning(f"Failed to parse auth header: {e}")
        
    return None
