"""로컬 유가 웹페이지. 실행: python3 server.py → http://localhost:8000"""
import json
import math
import re
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from oil import call, env, katec_to_wgs84, wgs84_to_katec

PRODS = {"C004", "B027", "D047", "B034", "K015"}
RADII = {"1000", "3000", "5000", "10000"}


def around_stations(x, y, radius, prodcd):
    """KATEC(x, y) 기준 반경 내 주유소. 오피넷은 최대 5km라 그보다 크면 여러 번 나눠 조회해 합침."""
    if radius <= 5000:
        st = call("aroundAll.do", x=f"{x:.0f}", y=f"{y:.0f}", radius=str(radius), prodcd=prodcd, sort="1")
        return [o for o in st if float(o["PRICE"]) > 0]  # 0원 = 가격 미신고
    # 가운데 1곳 + 7.5km 둘레 8곳에서 각각 5km 조회 → 반경 10km 원을 빈틈없이 덮음
    # ponytail: 10km 전용 배치. 더 큰 반경이 필요하면 둘레를 한 겹 더 추가
    centers = [(x, y)] + [(x + 7500 * math.cos(k * math.pi / 4), y + 7500 * math.sin(k * math.pi / 4)) for k in range(8)]
    with ThreadPoolExecutor(len(centers)) as ex:
        parts = ex.map(lambda c: call("aroundAll.do", x=f"{c[0]:.0f}", y=f"{c[1]:.0f}", radius="5000",
                                      prodcd=prodcd, sort="1"), centers)
        merged = {o["UNI_ID"]: o for part in parts for o in part}  # 겹쳐 조회된 주유소 제거
    out = []
    for o in merged.values():
        # KATEC은 미터 단위 평면 좌표라 거리 = 두 점 사이 직선거리
        o["DISTANCE"] = math.hypot(float(o["GIS_X_COOR"]) - x, float(o["GIS_Y_COOR"]) - y)
        if o["DISTANCE"] <= radius and float(o["PRICE"]) > 0:  # 0원 = 가격 미신고
            out.append(o)
    return sorted(out, key=lambda o: (o["PRICE"], o["DISTANCE"]))


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        u = urlparse(self.path)
        if u.path == "/api/around":
            return self.around(parse_qs(u.query))
        if u.path not in ("/", "/index.html"):  # .env, ca.pem 등은 내보내지 않음
            return self.send_error(404)
        # 카카오 JS 키는 브라우저에서 쓰는 공개용 키(도메인 제한). 형식이 맞을 때만 페이지에 넣음
        key = env("KAKAO_JS_KEY")
        key = key if re.fullmatch(r"[0-9a-f]{32}", key) else ""
        body = Path(__file__).with_name("index.html").read_text().replace("__KAKAO_JS_KEY__", key).encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def around(self, q):
        try:
            lat, lon = float(q["lat"][0]), float(q["lon"][0])
        except (KeyError, ValueError):
            lat = lon = 0
        prodcd = q.get("prodcd", ["C004"])[0]
        radius = q.get("radius", ["3000"])[0]
        if not (33 <= lat <= 39 and 124 <= lon <= 132) or prodcd not in PRODS or radius not in RADII:
            return self.reply(400, {"error": "위치/유종/반경을 확인해 주세요"})
        try:
            x, y = wgs84_to_katec(lat, lon)
            st = around_stations(x, y, int(radius), prodcd)
            for o in st:  # 지도 표시용 위경도
                o["lat"], o["lon"] = katec_to_wgs84(float(o["GIS_X_COOR"]), float(o["GIS_Y_COOR"]))
        except Exception as e:  # 에러 메시지에 키 포함된 URL이 섞일 수 있어 타입만 반환
            return self.reply(502, {"error": f"조회 실패 ({type(e).__name__})"})
        self.reply(200, st)

    def reply(self, code, obj):
        body = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    print("http://localhost:8000 열기 (종료: Ctrl+C)")
    HTTPServer(("127.0.0.1", 8000), Handler).serve_forever()  # 내 PC에서만 접속 가능
