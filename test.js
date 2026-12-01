// 좌표 변환 왕복 + 10km 배치 커버리지 확인. 실행: npm test
const assert = require('node:assert');
const { wgs84ToKatec, katecToWgs84, RING } = require('./api/_lib');

// 1) 왕복 오차 5m 미만
for (const [lat, lon] of [[37.5665, 126.978], [35.1796, 129.0756], [33.4996, 126.5312], [38.2, 128.6]]) {
  const [la, lo] = katecToWgs84(...wgs84ToKatec(lat, lon));
  const err = Math.hypot((la - lat) * 111000, (lo - lon) * 111000 * Math.cos(lat * Math.PI / 180));
  assert(err < 5, `${lat},${lon} 오차 ${err}m`);
}
// 2) 이전 Python 버전과 같은 값 (서울시청 → KATEC 309910, 552073)
const [x, y] = wgs84ToKatec(37.5665, 126.978);
assert(Math.abs(x - 309910) < 1 && Math.abs(y - 552073) < 1, `KATEC ${x},${y}`);
// 3) 10km 원 안 모든 점이 5km 원 9개 중 하나에 들어감
for (let r = 0; r <= 10000; r += 250)
  for (let d = 0; d < 360; d += 2) {
    const px = r * Math.cos(d * Math.PI / 180), py = r * Math.sin(d * Math.PI / 180);
    assert(RING.some(([cx, cy]) => Math.hypot(px - cx, py - cy) <= 5000), `빈틈 ${r}m ${d}°`);
  }
console.log('OK');
