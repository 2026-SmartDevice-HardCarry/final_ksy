import os
from dotenv import load_dotenv
from urllib.parse import unquote

load_dotenv()

def _f(name: str, default: float) -> float:
    v = os.getenv(name)
    return float(v) if v is not None else float(default)

def _i(name: str, default: int) -> int:
    v = os.getenv(name)
    return int(v) if v is not None else int(default)

class Config:
    # 1. 공통 설정
    TZ = os.getenv("TZ", "Asia/Seoul")

    # 2. 날씨 (OpenWeatherMap) 설정
    OWM_API_KEY = os.getenv("OWM_API_KEY", "")
    HOME_LAT = _f("HOME_LAT", 0.0)
    HOME_LON = _f("HOME_LON", 0.0)

    # 3. 교통 (Transport) 및 TAGO API 설정
    # unquote를 사용하여 인코딩된 키값을 정상적으로 변환합니다.
    TAGO_SERVICE_KEY = unquote(os.getenv("TAGO_SERVICE_KEY", ""))
    TAGO_CITY_CODE = os.getenv("TAGO_CITY_CODE", "")
    BUS_STOP_LAT = _f("BUS_STOP_LAT", 0.0)
    BUS_STOP_LON = _f("BUS_STOP_LON", 0.0)
    
    # 카카오 API 및 목적지 정보
    KAKAO_REST_API_KEY = os.getenv("KAKAO_REST_API_KEY", "")
    DEST_LAT = _f("DEST_LAT", 0.0)
    DEST_LON = _f("DEST_LON", 0.0)
    DEST_NAME = os.getenv("DEST_NAME", "목적지")

    # 4. 카메라 및 영상 처리 설정
    CAM_INDEX = _i("CAM_INDEX", 0)
    CAM_WIDTH = _i("CAM_WIDTH", 480)
    CAM_HEIGHT = _i("CAM_HEIGHT", 480)