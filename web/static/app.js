// ===== 1. 초기화 및 인터랙션 로직 =====
document.addEventListener("DOMContentLoaded", function () {
    // 페이지 로드 시 지하철 정보 로드
    
    // 화면 전체에 클릭 이벤트 연결 (사용자 활동 감지 및 CV 상태 갱신용)
    document.body.addEventListener("click", sendInteraction);
});

async function sendInteraction() {
    try {
        await fetch("/api/interaction", { 
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ type: "touch", timestamp: Date.now() })
        });
    } catch (e) {
        console.error("인터랙션 전송 실패:", e);
    }
}

// ===== 2. 공통 변수 (타이머 및 캐시) =====
let searchTimeout = null;
let busSearchTimeout = null;
let subwaySearchTimeout = null;
let searchTimeout2 = null;

let cachedPlaces = [];
let cachedStops = [];
let cachedStations = [];
let cachedPlaces2 = [];

// ===== 3. 택시 및 목적지 검색 (자동완성) =====
function onDestinationInput() {
    const input = document.getElementById("destInput");
    const query = input.value.trim();
    if (searchTimeout) clearTimeout(searchTimeout);
    if (query.length < 2) { hideDropdown(); return; }

    searchTimeout = setTimeout(() => { searchPlaces(query); }, 300);
}

async function searchPlaces(query) {
    const dropdown = document.getElementById("placeDropdown");
    const status = document.getElementById("voiceStatus");

    try {
        const response = await fetch(`/api/search_destination?q=${encodeURIComponent(query)}`);
        const data = await response.json();

        if (data.ok && data.all_places && data.all_places.length > 0) {
            cachedPlaces = data.all_places;
            showDropdown(cachedPlaces);
            status.textContent = `${cachedPlaces.length}개 결과`;
        } else {
            hideDropdown();
            status.textContent = data.error || "검색 결과 없음";
        }
    } catch (e) {
        status.textContent = `검색 오류: ${e.message}`;
        hideDropdown();
    }
}

function showDropdown(places) {
    const dropdown = document.getElementById("placeDropdown");
    dropdown.innerHTML = "";
    places.forEach((place, index) => {
        const item = document.createElement("div");
        item.className = "dropdown-item";
        item.innerHTML = `<div class="item-name">${place.name}</div><div class="item-address">${place.address}</div>`;
        item.onclick = () => selectPlace(index);
        dropdown.appendChild(item);
    });
    dropdown.style.display = "block";
}

function hideDropdown() {
    const dropdown = document.getElementById("placeDropdown");
    if (dropdown) dropdown.style.display = "none";
}

async function selectPlace(index) {
    const place = cachedPlaces[index];
    if (!place) return;
    hideDropdown();
    try {
        const response = await fetch(`/api/search_destination?q=${encodeURIComponent(place.name)}`);
        const data = await response.json();
        if (data.ok) updateTaxiInfo(place, data.taxi);
    } catch (e) { console.error("장소 선택 오류:", e); }
}

function updateTaxiInfo(place, taxi) {
    document.getElementById("currentDestName").textContent = place.name;
    const duration = document.getElementById("currentDuration");
    const fare = document.getElementById("currentFare");

    if (taxi && taxi.ok) {
        duration.textContent = `${taxi.duration_min}분`;
        fare.textContent = `💰 ${taxi.taxi_fare.toLocaleString()}원`;
    } else {
        duration.textContent = "--";
        fare.textContent = "정보 없음";
    }
}

// ===== 4. 버스 정류장 기능 (TAGO API) =====
function onBusStopInput() {
    const input = document.getElementById("busStopInput");
    const query = input.value.trim();
    if (busSearchTimeout) clearTimeout(busSearchTimeout);
    if (query.length < 1) { hideBusDropdown(); return; }

    busSearchTimeout = setTimeout(() => { searchBusStops(query); }, 300);
}

async function searchBusStops(query) {
    try {
        const response = await fetch(`/api/search_bus_stop?q=${encodeURIComponent(query)}`);
        const data = await response.json();
        if (data.ok && data.all_stops) {
            cachedStops = data.all_stops;
            showBusDropdown(cachedStops);
        }
    } catch (e) { console.error("버스 검색 오류:", e); }
}

function showBusDropdown(stops) {
    const dropdown = document.getElementById("busStopDropdown");
    dropdown.innerHTML = "";
    stops.forEach((stop, index) => {
        const item = document.createElement("div");
        item.className = "dropdown-item";
        item.innerHTML = `<div class="item-name">${stop.nodeNm} <span class="stop-no">#${stop.nodeNo || ''}</span></div>`;
        item.onclick = () => selectBusStop(index);
        dropdown.appendChild(item);
    });
    dropdown.style.display = "block";
}

function hideBusDropdown() {
    const dropdown = document.getElementById("busStopDropdown");
    if (dropdown) dropdown.style.display = "none";
}

async function selectBusStop(index) {
    const stop = cachedStops[index];
    if (!stop) return;
    hideBusDropdown();
    try {
        const response = await fetch(`/api/search_bus_stop?nodeId=${stop.nodeId}&nodeNm=${stop.nodeNm}`);
        const data = await response.json();
        if (data.ok) updateBusInfo(stop, data);
    } catch (e) { console.error("버스 정보 업데이트 오류:", e); }
}

function updateBusInfo(stop, data) {
    document.getElementById("currentStopName").textContent = stop.nodeNm;
    document.getElementById("currentETA").textContent = data.eta_min !== null ? `${data.eta_min}분` : "--";
    const arrivals = document.getElementById("busArrivals");
    arrivals.innerHTML = "";
    data.arrivals?.forEach(a => {
        const row = document.createElement("div");
        row.className = "row bus-row";
        row.innerHTML = `<div class="left"><span class="bus-no">${a.routeNo}</span> → ${a.endNodeNm}</div><div class="right">${a.arrTimeMin}분</div>`;
        arrivals.appendChild(row);
    });
}

// ===== 5. 지하철 정보 기능 =====
async function loadDefaultSubwaySchedule() {
    try {
        const response = await fetch('/api/search_subway_station');
        const data = await response.json();
        if (data.ok && data.station) updateSubwayInfo(data.station, data);
    } catch (e) { console.error("지하철 초기화 실패:", e); }
}

function updateSubwayInfo(station, data) {
    document.getElementById("currentSubwayStation").textContent = `${station.subwayStationName} (${station.subwayRouteName})`;
    const renderList = (targetId, list) => {
        const target = document.getElementById(targetId);
        target.innerHTML = list?.length ? "" : '<div class="sub">운행 종료</div>';
        list?.forEach(item => {
            const timeStr = item.depTime.substring(0, 2) + ":" + item.depTime.substring(2, 4);
            const row = document.createElement("div");
            row.className = "row";
            row.innerHTML = `<div class="left">${timeStr} → ${item.endSubwayStationNm}</div><div class="right">${item.eta_min}분후</div>`;
            target.appendChild(row);
        });
    };
    renderList("subwayUpList", data.schedule.U);
    renderList("subwayDownList", data.schedule.D);
    
    const allTrains = [...(data.schedule.U || []), ...(data.schedule.D || [])];
    document.getElementById("subwayNextETA").textContent = allTrains.length ? `${Math.min(...allTrains.map(t => t.eta_min))}분` : "--";
}

// ===== 6. 도착시간 기반 확률 계산 (Commute Probability) =====
function onDestinationInput2() {
    const query = document.getElementById("destInput2").value.trim();
    if (searchTimeout2) clearTimeout(searchTimeout2);
    if (query.length < 2) { hideDropdown2(); return; }
    searchTimeout2 = setTimeout(() => { searchPlaces2(query); }, 300);
}

async function searchPlaces2(query) {
    try {
        const response = await fetch(`/api/search_destination?q=${encodeURIComponent(query)}`);
        const data = await response.json();
        if (data.ok && data.all_places) {
            cachedPlaces2 = data.all_places;
            showDropdown2(cachedPlaces2);
        }
    } catch (e) { console.error("확률용 목적지 검색 오류:", e); }
}

function showDropdown2(places) {
    const dropdown = document.getElementById("placeDropdown2");
    dropdown.innerHTML = "";
    places.forEach((place, index) => {
        const item = document.createElement("div");
        item.className = "dropdown-item";
        item.innerHTML = `<div>${place.name}</div>`;
        item.onclick = () => {
            document.getElementById("destInput2").value = place.name;
            document.getElementById("destLat2").value = place.lat;
            document.getElementById("destLon2").value = place.lon;
            document.getElementById("destName2").value = place.name;
            hideDropdown2();
        };
        dropdown.appendChild(item);
    });
    dropdown.style.display = "block";
}

function hideDropdown2() {
    const dropdown = document.getElementById("placeDropdown2");
    if (dropdown) dropdown.style.display = "none";
}

async function calcCommuteProb() {
    const resultEl = document.getElementById("probResult");
    const arrive = document.getElementById("arriveTime").value;
    const lat = document.getElementById("destLat2").value;
    const lon = document.getElementById("destLon2").value;

    if (!arrive || !lat) { resultEl.textContent = "시간과 목적지를 선택하세요."; return; }
    resultEl.textContent = "계산 중...";

    try {
        const res = await fetch("/api/commute_probability", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ arrive_hhmm: arrive, dest: { lat: parseFloat(lat), lon: parseFloat(lon) } })
        });
        const data = await res.json();
        if (data.ok) {
            const fmt = (v) => v ? Math.round(v.p_on_time * 100) + "%" : "--";
            resultEl.innerHTML = `
                <div class="prob-summary">${data.now} → ${arrive} (${data.time_budget_min}분 남음)</div>
                <div class="prob-item taxi">🚕 택시: ${fmt(data.probabilities.taxi)}</div>
                <div class="prob-item bus">🚌 버스: ${fmt(data.probabilities.bus)}</div>
                <div class="prob-item subway">🚇 지하철: ${fmt(data.probabilities.subway)}</div>
            `;
        }
    } catch (e) { resultEl.textContent = "연결 실패"; }
}

// ===== 7. 외부 클릭 시 드롭다운 닫기 =====
document.addEventListener("click", function (e) {
    if (!e.target.closest(".search-container")) {
        hideDropdown(); hideBusDropdown(); hideDropdown2();
    }
});