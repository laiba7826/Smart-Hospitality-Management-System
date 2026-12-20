"""HTTP route modules. Controller modules remain the compatibility implementation."""

from app.routes import booking, guest_requests, room, staff

__all__ = ["booking", "guest_requests", "room", "staff"]
