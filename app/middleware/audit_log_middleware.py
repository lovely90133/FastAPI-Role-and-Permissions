from fastapi import Request, status
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import Response
from starlette.responses import StreamingResponse, JSONResponse
from sqlalchemy.orm import Session
from app.db.session import SessionLocal
from app.utils.dependencies import get_user_from_token
from app.crud.audit_log import create_audit_log
from app.schemas.audit_log import AuditLogCreate
import re
import json
from typing import Optional, Tuple


class AuditLogMiddleware(BaseHTTPMiddleware):
    def __init__(self, app):
        super().__init__(app)
        
        self.action_mappings = {
            'POST': 'create',
            'PUT': 'update',
            'DELETE': 'delete'
        }
        
        self.target_type_mappings = {
            'users': 'User',
            'roles': 'Role',
            'permissions': 'Permission'
        }
    
    def extract_target_info(self, path: str, method: str) -> Tuple[Optional[str], Optional[int]]:
        path = path.rstrip('/')
        
        patterns = [
            (r'^/api/v1/users/(\d+)/roles/(\d+)$', 'UserRole'),
            (r'^/api/v1/roles/(\d+)/permissions/(\d+)$', 'RolePermission'),
            (r'^/api/v1/users/(\d+)$', 'User'),
            (r'^/api/v1/users$', 'User'),
            (r'^/api/v1/roles_permissions/roles/(\d+)$', 'Role'),
            (r'^/api/v1/roles_permissions/roles$', 'Role'),
            (r'^/api/v1/roles_permissions/permissions/(\d+)$', 'Permission'),
            (r'^/api/v1/roles_permissions/permissions$', 'Permission'),
        ]
        
        for pattern, target_type in patterns:
            match = re.match(pattern, path)
            if match:
                groups = match.groups()
                if len(groups) >= 1:
                    target_id = int(groups[0]) if groups[0].isdigit() else None
                else:
                    target_id = None
                return target_type, target_id
        
        return None, None
    
    def should_audit(self, path: str, method: str) -> bool:
        if method not in ['POST', 'PUT', 'DELETE']:
            return False
        
        audit_paths = [
            '/api/v1/users',
            '/api/v1/roles_permissions/roles',
            '/api/v1/roles_permissions/permissions',
        ]
        
        for audit_path in audit_paths:
            if path.startswith(audit_path):
                return True
        
        return False
    
    def get_request_ip(self, request: Request) -> str:
        x_forwarded_for = request.headers.get('x-forwarded-for')
        if x_forwarded_for:
            return x_forwarded_for.split(',')[0].strip()
        
        x_real_ip = request.headers.get('x-real-ip')
        if x_real_ip:
            return x_real_ip
        
        client_host = request.client.host if request.client else 'unknown'
        return client_host
    
    def get_user_agent(self, request: Request) -> Optional[str]:
        return request.headers.get('user-agent')
    
    def get_current_user_from_request(self, request: Request, db: Session):
        auth_header = request.headers.get('authorization')
        if not auth_header:
            return None
        
        if not auth_header.startswith('Bearer '):
            return None
        
        token = auth_header[7:]
        return get_user_from_token(db, token)
    
    async def read_response_body(self, response: Response) -> Tuple[bytes, Response]:
        if isinstance(response, StreamingResponse):
            body = b""
            async for chunk in response.body_iterator:
                body += chunk
            
            async def new_body_iterator():
                yield body
            
            new_response = StreamingResponse(
                content=new_body_iterator(),
                status_code=response.status_code,
                headers=dict(response.headers),
                media_type=response.media_type
            )
            return body, new_response
        
        if hasattr(response, 'body') and response.body is not None:
            return response.body, response
        
        return b"", response
    
    def extract_id_from_response_body(self, body: bytes) -> Optional[int]:
        try:
            if not body:
                return None
            
            body_str = body.decode('utf-8')
            if not body_str.strip():
                return None
            
            data = json.loads(body_str)
            
            if isinstance(data, dict) and 'id' in data:
                id_value = data['id']
                if isinstance(id_value, int):
                    return id_value
                elif isinstance(id_value, str) and id_value.isdigit():
                    return int(id_value)
            
            return None
        except (json.JSONDecodeError, UnicodeDecodeError):
            return None
    
    async def dispatch(self, request: Request, call_next):
        path = request.url.path
        method = request.method
        
        if not self.should_audit(path, method):
            response = await call_next(request)
            return response
        
        db: Session = SessionLocal()
        try:
            current_user = self.get_current_user_from_request(request, db)
            actor_id = current_user.id if current_user else None
            
            target_type, target_id = self.extract_target_info(path, method)
            
            action = self.action_mappings.get(method, 'unknown')
            
            request_ip = self.get_request_ip(request)
            user_agent = self.get_user_agent(request)
            
            response = await call_next(request)
            
            if response.status_code in [status.HTTP_200_OK, status.HTTP_201_CREATED, status.HTTP_204_NO_CONTENT]:
                if method == 'POST' and target_id is None and response.status_code in [status.HTTP_200_OK, status.HTTP_201_CREATED]:
                    body, response = await self.read_response_body(response)
                    extracted_id = self.extract_id_from_response_body(body)
                    if extracted_id is not None:
                        target_id = extracted_id
                
                audit_log_create = AuditLogCreate(
                    actor_id=actor_id,
                    action=action,
                    target_type=target_type or 'Unknown',
                    target_id=target_id,
                    request_ip=request_ip,
                    user_agent=user_agent,
                    endpoint=path,
                    method=method,
                    details=f"Status: {response.status_code}"
                )
                
                create_audit_log(db=db, audit_log=audit_log_create)
            
            return response
            
        except Exception as e:
            try:
                audit_log_create = AuditLogCreate(
                    actor_id=None,
                    action='error',
                    target_type='Unknown',
                    target_id=None,
                    request_ip=self.get_request_ip(request),
                    user_agent=self.get_user_agent(request),
                    endpoint=path,
                    method=method,
                    details=f"Error: {str(e)}"
                )
                create_audit_log(db=db, audit_log=audit_log_create)
            except:
                pass
            raise e
        finally:
            db.close()
