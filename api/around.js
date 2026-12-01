// GET /api/around?lat&lon&prodcd&radius → 반경 내 주유소 (가격순)
const { authorized, json, opinet, wgs84ToKatec, katecToWgs84, RING } = require('./_lib');

const PRODS = new Set(['C004', 'B027', 'D047', 'B034', 'K015']);
const RADII = new Set(['1000', '3000', '5000', '10000']);

module.exports = async (req, res) => {
  if (!authorized(req, res)) return;
  const q = new URL(req.url, 'http://x').searchParams;
  const lat = +q.get('lat'), lon = +q.get('lon');
  const prodcd = q.get('prodcd') || 'C004', radius = q.get('radius') || '3000';
  if (!(lat >= 33 && lat <= 39 && lon >= 124 && lon <= 132) || !PRODS.has(prodcd) || !RADII.has(radius)) {
    return json(res, 400, { error: '위치/유종/반경을 확인해 주세요' });
  }
  try {
    const [x, y] = wgs84ToKatec(lat, lon), r = +radius;
    // 오피넷은 최대 5km라 10km는 9번 나눠 조회해 합침
    const centers = r <= 5000 ? [[0, 0]] : RING;
    const parts = await Promise.all(centers.map(([dx, dy]) => opinet('aroundAll.do', {
      x: (x + dx).toFixed(0), y: (y + dy).toFixed(0), radius: Math.min(r, 5000), prodcd, sort: 1 })));
    const merged = new Map(parts.flat().map(o => [o.UNI_ID, o]));  // 겹쳐 조회된 주유소 제거
    const out = [];
    for (const o of merged.values()) {
      // KATEC은 미터 단위 평면 좌표라 거리 = 두 점 사이 직선거리
      o.DISTANCE = Math.hypot(o.GIS_X_COOR - x, o.GIS_Y_COOR - y);
      if (o.DISTANCE > r || !(+o.PRICE > 0)) continue;  // 0원 = 가격 미신고
      [o.lat, o.lon] = katecToWgs84(o.GIS_X_COOR, o.GIS_Y_COOR);  // 지도 표시용
      out.push(o);
    }
    json(res, 200, out.sort((a, b) => a.PRICE - b.PRICE || a.DISTANCE - b.DISTANCE));
  } catch (e) {  // 에러 메시지에 키가 든 URL이 섞일 수 있어 이름만 반환
    json(res, 502, { error: `조회 실패 (${e.name})` });
  }
};
