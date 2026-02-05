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
    # 1. 공통 및 위치 설정
    TZ = os.getenv("TZ", "Asia/Seoul")
    HOME_LAT = _f("HOME_LAT", 0.0)
    HOME_LON = _f("HOME_LON", 0.0)

    # 2. 날씨 (OpenWeatherMap)
    OWM_API_KEY = os.getenv("OWM_API_KEY", "")

    # 3. 교통 (Transport) 및 카카오 API
    # 서비스 키는 인코딩 이슈 방지를 위해 unquote 처리
    TAGO_SERVICE_KEY = unquote(os.getenv("TAGO_SERVICE_KEY", ""))
    TAGO_CITY_CODE = os.getenv("TAGO_CITY_CODE", "")
    BUS_STOP_LAT = _f("BUS_STOP_LAT", 0.0)
    BUS_STOP_LON = _f("BUS_STOP_LON", 0.0)
    
    KAKAO_REST_API_KEY = os.getenv("KAKAO_REST_API_KEY", "")
    DEST_LAT = _f("DEST_LAT", 0.0)
    DEST_LON = _f("DEST_LON", 0.0)
    DEST_NAME = os.getenv("DEST_NAME", "목적지")

    # 4. 할 일 목록 (캘린더)
    # 구글 캘린더의 '비공개 주소(iCal 형식)' URL
    SMARTMIRROR_ICS_URL = os.getenv("SMARTMIRROR_ICS_URL", "")

    # 5. 모바일 모니터링 및 데이터 백업 (GitHub DB용)
    # 깃허브에 올릴 요약 파일 이름 및 경로
    SUMMARY_JSON_PATH = os.path.join(os.getcwd(), "summary.json")
    GITHUB_REPO_URL = "https://github.com/2026-SmartDevice-HardCarry/final_ksy"

    # 6. 카메라 및 영상 처리
    CAM_INDEX = _i("CAM_INDEX", 0)
    CAM_WIDTH = _i("CAM_WIDTH", 480)
    CAM_HEIGHT = _i("CAM_HEIGHT", 270)