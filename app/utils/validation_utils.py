from typing import Dict, Optional

def validate_request_headers(
    headers: Dict[str, str],
    required_fields: Optional[list[str]] = None
) -> bool:
    if required_fields is None:
        required_fields = ['Host', 'Authorization']
        
    return all(field in headers for field in required_fields)