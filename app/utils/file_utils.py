from typing import Union
from pathlib import Path

def ensure_directory_exists(directory: Union[str, Path]) -> None:
    Path(directory).mkdir(parents=True, exist_ok=True)
