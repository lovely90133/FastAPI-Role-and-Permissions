from fastapi import FastAPI
from app.api.v1.api import api_router
from app.middleware.audit_log_middleware import AuditLogMiddleware
from app.db.session import engine
from app.db.base import Base
import app.models
from sqlalchemy import inspect
import logging

logger = logging.getLogger(__name__)

app = FastAPI(title="Fast API - Roles and Permissions API")

app.add_middleware(AuditLogMiddleware)

app.include_router(api_router, prefix="/api/v1")

@app.on_event("startup")
async def startup_event():
    inspector = inspect(engine)
    existing_tables = inspector.get_table_names()
    
    tables_to_check = ['audit_logs', 'users', 'roles', 'permissions', 'user_roles', 'role_permissions']
    missing_tables = [table for table in tables_to_check if table not in existing_tables]
    
    if missing_tables:
        logger.info(f"Missing tables detected: {missing_tables}. Creating them now...")
        Base.metadata.create_all(bind=engine)
        logger.info("Missing tables created successfully.")
    else:
        logger.info("All required tables already exist.")

@app.get("/")
def root():
    return {"message": "Welcome to Fast API - Roles and Permissions API"}
