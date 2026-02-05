from flask import Flask, render_template, jsonify, request, Response, session
from datetime import datetime
import threading
import time
import pytz
import cv2
import numpy as np

from config import Config
from db import init_db, log_event
from cv.condition_cv import ConditionEstimatorCV
# policy 모듈은 ui_mode 결정을 위해 유지하거나, 필요 없다면 제거 가능합니다.
from logic.policy import apply_policy

# 기존 import 하단에 추가
from services.kakao_mobility import get_taxi_time
from services.openweather import get_openweather
from services.tago import get_nearby_stops, get_arrivals_by_stop
from services.calendar_core import get_todays_events, today_kst
import os

app = Flask(__name__, template_folder="web/templates", static_folder="web/static")
app.secret_key = "mirror_secret_key_1234"
init_db()

tz = pytz.timezone(Config.TZ)

# ====== 글로벌 공유 자원 ======
cv_lock = threading.Lock()
cv_state = {
    "state": "noface",
    "face_detected": False,
    "blink_per_min": 0.0,
    "closed_ratio_10s": 1.0,
    "head_motion_std": 0.0,
    "last_update_ts": 0.0
}
latest_frame = None 

# 라즈베리파이로부터 영상을 받는 입구
@app.route('/upload_frame', methods=['POST'])
def upload_frame():
    global latest_frame
    try:
        # 헤더에서 사용자 ID 추출 및 세션 저장
        user_id = request.headers.get('User-ID', 'Unknown')
        if user_id != "Unknown":
            session['user_id'] = user_id

        img_byte = request.data
        nparr = np.frombuffer(img_byte, np.uint8)
        latest_frame = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
        return "OK", 200
    except Exception as e:
        return str(e), 500

# ====== CV 스레드 (피로도 분석) ======
def cv_loop():
    global latest_frame
    est = ConditionEstimatorCV() 
    
    while True:
        # 전역 변수에 저장된 프레임을 분석기로 전달
        st = est.step(external_frame=latest_frame) 
        
        with cv_lock:
            cv_state.update({
                "state": st.state,
                "face_detected": st.face_detected,
                "blink_per_min": st.blink_per_min,
                "closed_ratio_10s": st.closed_ratio_10s,
                "head_motion_std": st.head_motion_std,
                "last_update_ts": st.last_update_ts
            })
        time.sleep(0.1)

threading.Thread(target=cv_loop, daemon=True).start()

# ====== 영상 송출 (브라우저 전송) ======
@app.route('/video_feed')
def video_feed():
    def generate():
        global latest_frame
        while True:
            if latest_frame is not None:
                frame = cv2.flip(latest_frame, 1)
                ret, buffer = cv2.imencode('.jpg', frame)
                if ret:
                    yield (b'--frame\r\n'
                           b'Content-Type: image/jpeg\r\n\r\n' + buffer.tobytes() + b'\r\n')
            time.sleep(0.1)
    return Response(generate(), mimetype='multipart/x-mixed-replace; boundary=frame')

@app.route("/")
def dashboard():
    current_user = session.get('user_id', 'Unknown')
    now = datetime.now(tz)

    with cv_lock:
        cond = dict(cv_state)

    # UI 모드 결정을 위한 최소한의 정책 적용
    policy = apply_policy(cond["state"])

    # [핵심] 피로도 데이터만 HTML로 전송 (날씨, 버스, 리스크 등 모두 제거)
    return render_template(
        "dashboard.html",
        current_user=current_user,
        now=now.strftime("%Y-%m-%d %H:%M"),
        cond=cond,
        policy=policy
    )

#===============================추가================================

# 1. 외출 모드 1단계: 교통 정보 페이지 (Jinja2 렌더링용)
@app.route("/traffic")
def traffic_page():
    now = datetime.now(tz)
    
    # [날씨 정보] traffic.html 하단 스크립트에서 참조하기 위해 필요
    weather = get_openweather(Config.OWM_API_KEY, Config.HOME_LAT, Config.HOME_LON)

    # [버스 정보] TAGO 서비스 연동 (Config의 정류장 좌표 기준)
    eta_min = None
    chosen_stop = None
    arrivals_preview = []
    try:
        # services.tago 모듈에서 근처 정류장 검색
        near = get_nearby_stops(Config.TAGO_SERVICE_KEY, Config.BUS_STOP_LAT, Config.BUS_STOP_LON, num_rows=1)
        if near.get("ok") and near["stops"]:
            chosen_stop = near["stops"][0]
            # 해당 정류장의 실시간 도착 정보 조회
            arr = get_arrivals_by_stop(Config.TAGO_SERVICE_KEY, Config.TAGO_CITY_CODE, chosen_stop["nodeId"])
            eta_min = arr.get("eta_min")
            arrivals_preview = (arr.get("arrivals") or [])[:5]
    except Exception as e:
        print(f"Bus API Error: {e}")

    # [택시 정보] 카카오 모빌리티 (Config의 목적지 기준)
    taxi = get_taxi_time(
        Config.KAKAO_REST_API_KEY, 
        Config.HOME_LAT, Config.HOME_LON,
        Config.DEST_LAT, Config.DEST_LON
    )

    # HTML이 요구하는 모든 변수명을 일치시켜 전송
    return render_template(
        "traffic.html", 
        now=now.strftime("%H:%M"),
        taxi=taxi,
        dest_name=Config.DEST_NAME,
        stop=chosen_stop,
        eta_min=eta_min,
        arrivals_preview=arrivals_preview,
        weather=weather
    )

# 2. app.js의 목적지 검색 자동완성을 위한 API
@app.route("/api/search_destination")
def api_search_destination():
    query = request.args.get("q", "").strip()
    if not query:
        return jsonify({"ok": False, "error": "검색어가 없습니다"})
    
    from services.kakao_local import search_keyword
    search_result = search_keyword(Config.KAKAO_REST_API_KEY, query, x=Config.HOME_LON, y=Config.HOME_LAT)
    
    if not search_result.get("ok") or not search_result.get("places"):
        return jsonify({"ok": False, "error": "검색 결과 없음"})
    
    place = search_result["places"][0]
    taxi_result = get_taxi_time(Config.KAKAO_REST_API_KEY, Config.HOME_LAT, Config.HOME_LON, place["lat"], place["lon"])
    
    return jsonify({
        "ok": True,
        "destination": {"name": place["name"], "address": place["address"], "lat": place["lat"], "lon": place["lon"]},
        "taxi": taxi_result if taxi_result.get("ok") else None,
        "all_places": search_result["places"]
    })

# 3. app.js의 정시 도착 확률 계산을 위한 API
@app.route("/api/commute_probability", methods=["POST"])
def api_commute_prob():
    from logic.commute_probability import compute_probabilities
    data = request.json
    arrive_hhmm = data.get("arrive_hhmm")
    dest = data.get("dest", {})
    
    # 예시: 현재 시간 기준으로 남은 시간 및 확률 계산 로직 연동
    probs = compute_probabilities(
        time_budget_min=30, # 임시 테스트값
        taxi_duration_min=15, 
        taxi_distance_m=5000,
        bus_wait_min=5,
        subway_wait_min=3
    )
    return jsonify({
        "ok": True, 
        "now": datetime.now(tz).strftime("%H:%M"), 
        "probabilities": probs,
        "time_budget_min": 30,
        "arrive_hhmm": arrive_hhmm
    })

# 4. 터치 인터랙션 수신 (415 에러 방지용)
@app.route("/api/interaction", methods=['POST'])
def handle_user_interaction():
    return jsonify({"status": "success"}), 200

@app.route("/todo")
def todo_page():
    ics_url = os.environ.get("SMARTMIRROR_ICS_URL", "").strip()
    if not ics_url:
        return "ICS URL이 설정되지 않았습니다.", 400
    
    events = get_todays_events(ics_url)
    return render_template(
        "todo.html",
        events=events,
        today=today_kst().strftime("%Y-%m-%d"),
        now=datetime.now(tz).strftime("%H:%M")
    )

# 할 일 완료 체크를 위한 API
@app.route("/api/todo/complete", methods=["POST"])
def complete_todo():
    data = request.json
    # 여기서 필요하다면 append_outcome_log 로직을 호출하여 파일에 기록합니다.
    # 지금은 성공 응답만 보냅니다.
    return jsonify({"ok": True})

#===================================================================

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8080, debug=False)