"""좌표 변환 왕복 확인. 실행: python3 test_coords.py"""
import math

from oil import katec_to_wgs84, wgs84_to_katec

for lat, lon in [(37.5665, 126.9780), (35.1796, 129.0756), (33.4996, 126.5312), (38.2, 128.6)]:
    la, lo = katec_to_wgs84(*wgs84_to_katec(lat, lon))
    err = math.hypot((la - lat) * 111000, (lo - lon) * 111000 * math.cos(math.radians(lat)))
    assert err < 5, (lat, lon, err)

# 10km 조회용 배치(가운데 + 7.5km 둘레 8곳, 각 5km)가 반경 10km 원을 빈틈없이 덮는지
centers = [(0, 0)] + [(7500 * math.cos(k * math.pi / 4), 7500 * math.sin(k * math.pi / 4)) for k in range(8)]
for r in range(0, 10001, 250):
    for deg in range(0, 360, 2):
        px, py = r * math.cos(math.radians(deg)), r * math.sin(math.radians(deg))
        assert any(math.hypot(px - cx, py - cy) <= 5000 for cx, cy in centers), (r, deg)
print("OK")
