import logging
from typing import Optional

def setup_logging(
    level: int = logging.INFO,
    format_str: Optional[str] = None
) -> logging.Logger:
    if format_str is None:
        format_str = '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        
    logging.basicConfig(
        level=level,
        format=format_str
    )
    return logging.getLogger(__name__)
