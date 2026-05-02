from sqlalchemy.orm import Session
from sqlalchemy import desc
from app.models.audit_log import AuditLog
from app.models.user import User
from app.schemas.audit_log import AuditLogCreate
from typing import List, Optional, Tuple


def create_audit_log(db: Session, audit_log: AuditLogCreate) -> AuditLog:
    db_audit_log = AuditLog(
        actor_id=audit_log.actor_id,
        action=audit_log.action,
        target_type=audit_log.target_type,
        target_id=audit_log.target_id,
        request_ip=audit_log.request_ip,
        user_agent=audit_log.user_agent,
        endpoint=audit_log.endpoint,
        method=audit_log.method,
        details=audit_log.details
    )
    db.add(db_audit_log)
    db.commit()
    db.refresh(db_audit_log)
    return db_audit_log


def get_audit_log(db: Session, log_id: int) -> Optional[AuditLog]:
    return db.query(AuditLog).filter(AuditLog.id == log_id).first()


def get_audit_logs_paginated(
    db: Session,
    skip: int = 0,
    limit: int = 10,
    actor_id: Optional[int] = None,
    action: Optional[str] = None,
    target_type: Optional[str] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None
) -> Tuple[List[AuditLog], int]:
    query = db.query(AuditLog)
    
    if actor_id is not None:
        query = query.filter(AuditLog.actor_id == actor_id)
    if action:
        query = query.filter(AuditLog.action.ilike(f"%{action}%"))
    if target_type:
        query = query.filter(AuditLog.target_type.ilike(f"%{target_type}%"))
    if start_date:
        query = query.filter(AuditLog.created_at >= start_date)
    if end_date:
        query = query.filter(AuditLog.created_at <= end_date)
    
    total = query.count()
    
    logs = query.order_by(desc(AuditLog.created_at)).offset(skip).limit(limit).all()
    
    return logs, total


def get_actor_username(db: Session, actor_id: Optional[int]) -> Optional[str]:
    if actor_id is None:
        return None
    user = db.query(User).filter(User.id == actor_id).first()
    return user.username if user else None
