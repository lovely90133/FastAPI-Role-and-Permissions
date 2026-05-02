from fastapi import APIRouter, Depends, Query, HTTPException, status
from sqlalchemy.orm import Session
from typing import Optional
from app.utils.dependencies import get_db, role_required
from app.models.user import User
from app.crud.audit_log import get_audit_logs_paginated, get_audit_log, get_actor_username
from app.schemas.audit_log import AuditLogResponse, AuditLogListResponse

router = APIRouter()

@router.get("/", response_model=AuditLogListResponse, dependencies=[Depends(role_required(["admin"]))])
def list_audit_logs(
    skip: int = Query(0, ge=0, description="Number of records to skip"),
    limit: int = Query(10, ge=1, le=100, description="Maximum number of records to return"),
    actor_id: Optional[int] = Query(None, description="Filter by actor ID"),
    action: Optional[str] = Query(None, description="Filter by action type (create, update, delete)"),
    target_type: Optional[str] = Query(None, description="Filter by target type (User, Role, Permission)"),
    start_date: Optional[str] = Query(None, description="Filter by start date (YYYY-MM-DD)"),
    end_date: Optional[str] = Query(None, description="Filter by end date (YYYY-MM-DD)"),
    db: Session = Depends(get_db)
):
    logs, total = get_audit_logs_paginated(
        db=db,
        skip=skip,
        limit=limit,
        actor_id=actor_id,
        action=action,
        target_type=target_type,
        start_date=start_date,
        end_date=end_date
    )
    
    log_responses = []
    for log in logs:
        actor_username = get_actor_username(db, log.actor_id)
        log_response = AuditLogResponse(
            id=log.id,
            actor_id=log.actor_id,
            actor_username=actor_username,
            action=log.action,
            target_type=log.target_type,
            target_id=log.target_id,
            request_ip=log.request_ip,
            user_agent=log.user_agent,
            endpoint=log.endpoint,
            method=log.method,
            created_at=log.created_at,
            details=log.details
        )
        log_responses.append(log_response)
    
    return AuditLogListResponse(
        total=total,
        skip=skip,
        limit=limit,
        logs=log_responses
    )

@router.get("/{log_id}", response_model=AuditLogResponse, dependencies=[Depends(role_required(["admin"]))])
def get_single_audit_log(
    log_id: int,
    db: Session = Depends(get_db)
):
    log = get_audit_log(db, log_id)
    if not log:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Audit log not found"
        )
    
    actor_username = get_actor_username(db, log.actor_id)
    return AuditLogResponse(
        id=log.id,
        actor_id=log.actor_id,
        actor_username=actor_username,
        action=log.action,
        target_type=log.target_type,
        target_id=log.target_id,
        request_ip=log.request_ip,
        user_agent=log.user_agent,
        endpoint=log.endpoint,
        method=log.method,
        created_at=log.created_at,
        details=log.details
    )
