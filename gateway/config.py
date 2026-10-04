import sys
from pathlib import Path
from pydantic_settings import BaseSettings

GATEWAY_DIR = Path(__file__).resolve().parent
ROOT_DIR = GATEWAY_DIR.parent

P1_DIR = ROOT_DIR / "P1"
P2_DIR = ROOT_DIR / "P2"
P3_DIR = ROOT_DIR / "P3"

class Settings(BaseSettings):
    APP_NAME: str = "Pathway Financial Agents Unified Gateway"
    HOST: str = "0.0.0.0"
    PORT: int = 8000
    
    P1_PORT: int = 8001
    P1_BASE_URL: str = "http://localhost:8001"
    PYTHON_EXEC: str = sys.executable

settings = Settings()
