from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime


class AuditLogBase(BaseModel):
    action: str
    target_type: str
    target_id: Optional[int] = None
    request_ip: str
    user_agent: Optional[str] = None
    endpoint: Optional[str] = None
    method: Optional[str] = None
    details: Optional[str] = None


class AuditLogCreate(AuditLogBase):
    actor_id: Optional[int] = None


class AuditLogResponse(BaseModel):
    id: int
    actor_id: Optional[int] = None
    actor_username: Optional[str] = None
    action: str
    target_type: str
    target_id: Optional[int] = None
    request_ip: str
    user_agent: Optional[str] = None
    endpoint: Optional[str] = None
    method: Optional[str] = None
    created_at: datetime
    details: Optional[str] = None

    class Config:
        from_attributes = True


class AuditLogListResponse(BaseModel):
    total: int
    skip: int
    limit: int
    logs: List[AuditLogResponse]
