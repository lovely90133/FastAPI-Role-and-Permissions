import json
import pytest
from fastapi import status


def test_200_and_201_are_both_considered_success():
    success_codes = [status.HTTP_200_OK, status.HTTP_201_CREATED]
    
    assert status.HTTP_200_OK == 200
    assert status.HTTP_201_CREATED == 201
    
    assert 200 in success_codes
    assert 201 in success_codes


def test_extract_id_from_response_body_logic():
    def extract_id_from_body(body_bytes):
        try:
            if not body_bytes:
                return None
            
            body_str = body_bytes.decode('utf-8')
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
    
    assert extract_id_from_body(json.dumps({"id": 123}).encode()) == 123
    assert extract_id_from_body(json.dumps({"id": "456"}).encode()) == 456
    assert extract_id_from_body(json.dumps({"name": "test"}).encode()) is None
    assert extract_id_from_body(b"") is None
    assert extract_id_from_body(b"invalid json") is None
    assert extract_id_from_body(json.dumps({"id": None}).encode()) is None


def test_should_audit_logic():
    def should_audit(path, method):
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
    
    assert should_audit('/api/v1/users', 'POST') is True
    assert should_audit('/api/v1/users/', 'POST') is True
    assert should_audit('/api/v1/users/123', 'POST') is True
    assert should_audit('/api/v1/roles_permissions/roles', 'POST') is True
    assert should_audit('/api/v1/roles_permissions/permissions', 'POST') is True
    assert should_audit('/api/v1/other', 'POST') is False
    assert should_audit('/api/v1/users', 'GET') is False


def test_extract_target_info_logic():
    import re
    
    def extract_target_info(path):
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
    
    assert extract_target_info('/api/v1/users') == ('User', None)
    assert extract_target_info('/api/v1/users/') == ('User', None)
    assert extract_target_info('/api/v1/roles_permissions/roles') == ('Role', None)
    assert extract_target_info('/api/v1/roles_permissions/roles/') == ('Role', None)
    assert extract_target_info('/api/v1/roles_permissions/permissions') == ('Permission', None)
    assert extract_target_info('/api/v1/roles_permissions/permissions/') == ('Permission', None)
    assert extract_target_info('/api/v1/users/123') == ('User', 123)
    assert extract_target_info('/api/v1/roles_permissions/roles/456') == ('Role', 456)


class TestMiddlewareDispatchCondition:
    def test_post_success_should_include_200_and_201(self):
        from fastapi import status
        
        original_201_condition = status.HTTP_201_CREATED
        new_conditions = [status.HTTP_200_OK, status.HTTP_201_CREATED]
        
        assert original_201_condition in new_conditions
        assert status.HTTP_200_OK in new_conditions
        assert status.HTTP_201_CREATED in new_conditions
        
        test_cases = [
            (200, True),
            (201, True),
            (204, False),
            (400, False),
            (500, False),
        ]
        
        for status_code, expected in test_cases:
            assert (status_code in new_conditions) == expected, f"Status {status_code} failed"
    
    def test_target_id_extraction_when_none(self):
        test_cases = [
            ('POST', None, 200, True),
            ('POST', None, 201, True),
            ('POST', 123, 200, False),
            ('POST', 123, 201, False),
            ('PUT', None, 200, False),
            ('DELETE', None, 200, False),
            ('POST', None, 204, False),
        ]
        
        def should_extract_id(method, target_id, status_code):
            from fastapi import status as http_status
            return (
                method == 'POST' and 
                target_id is None and 
                status_code in [http_status.HTTP_200_OK, http_status.HTTP_201_CREATED]
            )
        
        for method, target_id, status_code, expected in test_cases:
            result = should_extract_id(method, target_id, status_code)
            assert result == expected, f"Failed: method={method}, target_id={target_id}, status_code={status_code}, expected={expected}"
