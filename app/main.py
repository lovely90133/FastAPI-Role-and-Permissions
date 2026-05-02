from fastapi import FastAPI
from app.api.v1.api import api_router
from app.middleware.audit_log_middleware import AuditLogMiddleware

app = FastAPI(title="Fast API - Roles and Permissions API")

app.add_middleware(AuditLogMiddleware)

app.include_router(api_router, prefix="/api/v1")

@app.get("/")
def root():
    return {"message": "Welcome to Fast API - Roles and Permissions API"}