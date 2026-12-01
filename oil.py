"""오피넷 유가 조회. 사용법: python3 oil.py [유종코드] [지역코드]
예) python3 oil.py            -> 전국 평균 + 서울 휘발유 최저가 Top10
    python3 oil.py D047 02    -> 전국 평균 + 경기 경유 최저가 Top10
유종: C004 실내등유, B027 휘발유, D047 경유, B034 고급휘발유, K015 LPG
지역: 01 서울, 02 경기, 03 강원, 04 충북, 05 충남, 06 전북, 07 전남,
      08 경북, 09 경남, 10 부산, 11 제주, 14 대구, 15 인천, 16 광주,
      17 대전, 18 울산, 19 세종
"""
import json
import math
import os
import ssl
import sys
import urllib.parse
import urllib.request
from pathlib import Path

BASE = "https://www.opinet.co.kr/api/"
# 회사망은 SSL 검사 프록시가 인증서를 바꿔 끼움 → 맥 키체인에서 뽑은 ca.pem 사용
_ca = Path(__file__).with_name("ca.pem")
CTX = ssl.create_default_context(cafile=_ca if _ca.exists() else None)


def env(name):
    """.env → 환경변수 순으로 값 찾기. 없으면 ''."""
    f = Path(__file__).with_name(".env")
    if f.exists():
        for line in f.read_text().splitlines():
            k, _, v = line.partition("=")
            if k.strip() == name and v.strip():
                return v.strip()
    return os.environ.get(name, "")


def load_key():
    key = env("OPINET_KEY")
    if not key:
        sys.exit("키 없음: .env 파일에 OPINET_KEY=발급받은키 를 넣어주세요.")
    return key


def call(api, **params):
    params.update(out="json", code=load_key())
    url = BASE + api + "?" + urllib.parse.urlencode(params)
    with urllib.request.urlopen(url, timeout=10, context=CTX) as r:
        return json.load(r)["RESULT"]["OIL"]


def wgs84_to_katec(lat, lon):
    """WGS84 위경도 → 오피넷 KATEC(x, y). 7변수 datum 변환 + Bessel TM 투영."""
    # 1) WGS84 위경도 → 지구중심 좌표(XYZ)
    a, f = 6378137.0, 1 / 298.257223563
    e2 = f * (2 - f)
    p, l = math.radians(lat), math.radians(lon)
    n = a / math.sqrt(1 - e2 * math.sin(p) ** 2)
    X, Y, Z = n * math.cos(p) * math.cos(l), n * math.cos(p) * math.sin(l), n * (1 - e2) * math.sin(p)
    # 2) WGS84 → Bessel (오피넷/proj towgs84 값의 역변환, 회전각이 작아 부호 반전으로 근사)
    sec = math.radians(1 / 3600)
    dx, dy, dz = 115.80, -474.99, -674.11
    rx, ry, rz, s = -1.16 * sec, 2.31 * sec, 1.63 * sec, -6.43e-6
    X, Y, Z = (dx + (1 + s) * (X - rz * Y + ry * Z),
               dy + (1 + s) * (rz * X + Y - rx * Z),
               dz + (1 + s) * (-ry * X + rx * Y + Z))
    # 3) XYZ → Bessel 위경도 (반복 계산)
    a, f = 6377397.155, 1 / 299.1528128
    e2 = f * (2 - f)
    l = math.atan2(Y, X)
    r = math.hypot(X, Y)
    p = math.atan2(Z, r * (1 - e2))
    for _ in range(5):
        n = a / math.sqrt(1 - e2 * math.sin(p) ** 2)
        p = math.atan2(Z + e2 * n * math.sin(p), r)
    # 4) TM 투영 (KATEC: 원점 38N 128E, k0=0.9999, 가산 400000/600000)
    k0, p0, l0 = 0.9999, math.radians(38), math.radians(128)
    ep2 = e2 / (1 - e2)

    def arc(ph):  # 적도~위도 ph 자오선 길이
        return a * ((1 - e2 / 4 - 3 * e2**2 / 64 - 5 * e2**3 / 256) * ph
                    - (3 * e2 / 8 + 3 * e2**2 / 32 + 45 * e2**3 / 1024) * math.sin(2 * ph)
                    + (15 * e2**2 / 256 + 45 * e2**3 / 1024) * math.sin(4 * ph)
                    - (35 * e2**3 / 3072) * math.sin(6 * ph))

    n = a / math.sqrt(1 - e2 * math.sin(p) ** 2)
    t, c = math.tan(p) ** 2, ep2 * math.cos(p) ** 2
    A = (l - l0) * math.cos(p)
    x = 400000 + k0 * n * (A + (1 - t + c) * A**3 / 6 + (5 - 18 * t + t**2 + 72 * c - 58 * ep2) * A**5 / 120)
    y = 600000 + k0 * (arc(p) - arc(p0) + n * math.tan(p) * (
        A**2 / 2 + (5 - t + 9 * c + 4 * c**2) * A**4 / 24 + (61 - 58 * t + t**2 + 600 * c - 330 * ep2) * A**6 / 720))
    return x, y


def katec_to_wgs84(x, y):
    """오피넷 KATEC(x, y) → WGS84 (위도, 경도). wgs84_to_katec의 역방향."""
    # 1) TM 역투영 → Bessel 위경도
    a, f = 6377397.155, 1 / 299.1528128
    e2 = f * (2 - f)
    ep2 = e2 / (1 - e2)
    k0, p0, l0 = 0.9999, math.radians(38), math.radians(128)
    e4, e6 = e2**2, e2**3
    m0 = a * ((1 - e2 / 4 - 3 * e4 / 64 - 5 * e6 / 256) * p0
              - (3 * e2 / 8 + 3 * e4 / 32 + 45 * e6 / 1024) * math.sin(2 * p0)
              + (15 * e4 / 256 + 45 * e6 / 1024) * math.sin(4 * p0)
              - (35 * e6 / 3072) * math.sin(6 * p0))
    mu = (m0 + (y - 600000) / k0) / (a * (1 - e2 / 4 - 3 * e4 / 64 - 5 * e6 / 256))
    e1 = (1 - math.sqrt(1 - e2)) / (1 + math.sqrt(1 - e2))
    p1 = (mu + (3 * e1 / 2 - 27 * e1**3 / 32) * math.sin(2 * mu)
          + (21 * e1**2 / 16 - 55 * e1**4 / 32) * math.sin(4 * mu)
          + (151 * e1**3 / 96) * math.sin(6 * mu) + (1097 * e1**4 / 512) * math.sin(8 * mu))
    n1 = a / math.sqrt(1 - e2 * math.sin(p1) ** 2)
    r1 = a * (1 - e2) / (1 - e2 * math.sin(p1) ** 2) ** 1.5
    t1, c1 = math.tan(p1) ** 2, ep2 * math.cos(p1) ** 2
    d = (x - 400000) / (n1 * k0)
    p = p1 - (n1 * math.tan(p1) / r1) * (
        d**2 / 2 - (5 + 3 * t1 + 10 * c1 - 4 * c1**2 - 9 * ep2) * d**4 / 24
        + (61 + 90 * t1 + 298 * c1 + 45 * t1**2 - 252 * ep2 - 3 * c1**2) * d**6 / 720)
    l = l0 + (d - (1 + 2 * t1 + c1) * d**3 / 6
              + (5 - 2 * c1 + 28 * t1 - 3 * c1**2 + 8 * ep2 + 24 * t1**2) * d**5 / 120) / math.cos(p1)
    # 2) Bessel 위경도 → XYZ
    n = a / math.sqrt(1 - e2 * math.sin(p) ** 2)
    X, Y, Z = n * math.cos(p) * math.cos(l), n * math.cos(p) * math.sin(l), n * (1 - e2) * math.sin(p)
    # 3) Bessel → WGS84 (오피넷/proj towgs84 값 그대로)
    sec = math.radians(1 / 3600)
    dx, dy, dz = -115.80, 474.99, 674.11
    rx, ry, rz, s = 1.16 * sec, -2.31 * sec, -1.63 * sec, 6.43e-6
    X, Y, Z = (dx + (1 + s) * (X - rz * Y + ry * Z),
               dy + (1 + s) * (rz * X + Y - rx * Z),
               dz + (1 + s) * (-ry * X + rx * Y + Z))
    # 4) XYZ → WGS84 위경도
    a, f = 6378137.0, 1 / 298.257223563
    e2 = f * (2 - f)
    l = math.atan2(Y, X)
    r = math.hypot(X, Y)
    p = math.atan2(Z, r * (1 - e2))
    for _ in range(5):
        n = a / math.sqrt(1 - e2 * math.sin(p) ** 2)
        p = math.atan2(Z + e2 * n * math.sin(p), r)
    return math.degrees(p), math.degrees(l)


def main():
    load_key()  # 키 없으면 출력 전에 종료
    prodcd = sys.argv[1] if len(sys.argv) > 1 else "B027"
    area = sys.argv[2] if len(sys.argv) > 2 else "01"

    print("[전국 평균]")
    for o in call("avgAllPrice.do"):
        print(f"  {o['PRODNM']:<8} {float(o['PRICE']):>8,.0f}원  ({float(o['DIFF']):+.2f})")

    print(f"\n[최저가 Top10] 유종={prodcd} 지역={area}")
    for i, o in enumerate(call("lowTop10.do", prodcd=prodcd, area=area), 1):
        print(f"  {i:>2}. {float(o['PRICE']):>6,.0f}원  {o['OS_NM']}  {o.get('NEW_ADR') or o.get('VAN_ADR', '')}")


if __name__ == "__main__":
    main()
