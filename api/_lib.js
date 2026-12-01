// 공용 함수 (파일명이 _로 시작해서 Vercel이 API로 노출하지 않음)
const crypto = require('node:crypto');

// 이 API를 부를 수 있는 페이지 주소 (GitHub Pages, 로컬)
const ORIGINS = new Set(['https://kuns0820.github.io', 'http://localhost:8000']);

/** CORS 처리 + 비밀번호 확인. 요청을 계속 처리해도 되면 true. */
function guard(req, res) {
  const origin = req.headers.origin;
  if (ORIGINS.has(origin)) {
    res.setHeader('Access-Control-Allow-Origin', origin);
    res.setHeader('Access-Control-Allow-Headers', 'Authorization');
    res.setHeader('Vary', 'Origin');
  }
  if (req.method === 'OPTIONS') {  // 브라우저 사전 확인 요청
    res.statusCode = 204;
    res.end();
    return false;
  }
  const pw = process.env.APP_PASSWORD || '';
  if (!pw) {
    if (process.env.VERCEL) {  // 공개 서버인데 비밀번호가 없으면 막음
      json(res, 500, { error: '서버에 APP_PASSWORD가 설정되지 않았어요.' });
      return false;
    }
    return true;  // 내 PC(로컬)는 비밀번호 없이
  }
  const auth = req.headers.authorization || '';
  let given = '';
  try { given = Buffer.from(auth.replace(/^Basic /, ''), 'base64').toString().split(':').slice(1).join(':'); } catch {}
  const a = Buffer.from(given), b = Buffer.from(pw);
  if (auth.startsWith('Basic ') && a.length === b.length && crypto.timingSafeEqual(a, b)) return true;
  // 401만 보냄 (WWW-Authenticate 없이 → 브라우저 기본 로그인 창 대신 페이지가 비밀번호를 물어봄)
  json(res, 401, { error: '비밀번호가 필요해요' });
  return false;
}

function json(res, code, obj) {
  res.statusCode = code;
  res.setHeader('Content-Type', 'application/json; charset=utf-8');
  res.end(JSON.stringify(obj));
}

async function opinet(api, params) {
  const q = new URLSearchParams({ ...params, out: 'json', code: process.env.OPINET_KEY || '' });
  const r = await fetch(`https://www.opinet.co.kr/api/${api}?${q}`, { signal: AbortSignal.timeout(10000) });
  if (!r.ok) throw new Error(`HTTP${r.status}`);
  return (await r.json()).RESULT.OIL;
}

// ── 좌표 변환: WGS84 위경도 ↔ 오피넷 KATEC (7변수 datum 변환 + Bessel TM 투영) ──
const rad = d => d * Math.PI / 180, deg = r => r * 180 / Math.PI;
const WGS = { a: 6378137.0, f: 1 / 298.257223563 };
const BES = { a: 6377397.155, f: 1 / 299.1528128 };
const SEC = rad(1 / 3600);
// 오피넷/proj towgs84 값 (Bessel → WGS84). 반대 방향은 부호 반전으로 근사 (회전각이 작아 오차 무시 가능)
const TOWGS = [-115.80, 474.99, 674.11, 1.16 * SEC, -2.31 * SEC, -1.63 * SEC, 6.43e-6];
const K0 = 0.9999, P0 = rad(38), L0 = rad(128), FE = 400000, FN = 600000;

function toXYZ(lat, lon, { a, f }) {
  const e2 = f * (2 - f), p = rad(lat), l = rad(lon);
  const n = a / Math.sqrt(1 - e2 * Math.sin(p) ** 2);
  return [n * Math.cos(p) * Math.cos(l), n * Math.cos(p) * Math.sin(l), n * (1 - e2) * Math.sin(p)];
}

function fromXYZ([X, Y, Z], { a, f }) {
  const e2 = f * (2 - f), r = Math.hypot(X, Y);
  let p = Math.atan2(Z, r * (1 - e2));
  for (let i = 0; i < 5; i++) {
    const n = a / Math.sqrt(1 - e2 * Math.sin(p) ** 2);
    p = Math.atan2(Z + e2 * n * Math.sin(p), r);
  }
  return [deg(p), deg(Math.atan2(Y, X))];
}

function helmert([X, Y, Z], [dx, dy, dz, rx, ry, rz, s], sign = 1) {
  [dx, dy, dz, rx, ry, rz, s] = [dx, dy, dz, rx, ry, rz, s].map(v => v * sign);
  return [dx + (1 + s) * (X - rz * Y + ry * Z), dy + (1 + s) * (rz * X + Y - rx * Z), dz + (1 + s) * (-ry * X + rx * Y + Z)];
}

const E2 = BES.f * (2 - BES.f), EP2 = E2 / (1 - E2);
const arc = ph => BES.a * ((1 - E2 / 4 - 3 * E2 ** 2 / 64 - 5 * E2 ** 3 / 256) * ph  // 적도~위도 ph 자오선 길이
  - (3 * E2 / 8 + 3 * E2 ** 2 / 32 + 45 * E2 ** 3 / 1024) * Math.sin(2 * ph)
  + (15 * E2 ** 2 / 256 + 45 * E2 ** 3 / 1024) * Math.sin(4 * ph)
  - (35 * E2 ** 3 / 3072) * Math.sin(6 * ph));

function wgs84ToKatec(lat, lon) {
  const [bl, bo] = fromXYZ(helmert(toXYZ(lat, lon, WGS), TOWGS, -1), BES);
  const p = rad(bl), l = rad(bo);
  const n = BES.a / Math.sqrt(1 - E2 * Math.sin(p) ** 2);
  const t = Math.tan(p) ** 2, c = EP2 * Math.cos(p) ** 2, A = (l - L0) * Math.cos(p);
  const x = FE + K0 * n * (A + (1 - t + c) * A ** 3 / 6 + (5 - 18 * t + t ** 2 + 72 * c - 58 * EP2) * A ** 5 / 120);
  const y = FN + K0 * (arc(p) - arc(P0) + n * Math.tan(p) * (A ** 2 / 2 + (5 - t + 9 * c + 4 * c ** 2) * A ** 4 / 24
    + (61 - 58 * t + t ** 2 + 600 * c - 330 * EP2) * A ** 6 / 720));
  return [x, y];
}

function katecToWgs84(x, y) {
  const e1 = (1 - Math.sqrt(1 - E2)) / (1 + Math.sqrt(1 - E2));
  const mu = (arc(P0) + (y - FN) / K0) / (BES.a * (1 - E2 / 4 - 3 * E2 ** 2 / 64 - 5 * E2 ** 3 / 256));
  const p1 = mu + (3 * e1 / 2 - 27 * e1 ** 3 / 32) * Math.sin(2 * mu) + (21 * e1 ** 2 / 16 - 55 * e1 ** 4 / 32) * Math.sin(4 * mu)
    + (151 * e1 ** 3 / 96) * Math.sin(6 * mu) + (1097 * e1 ** 4 / 512) * Math.sin(8 * mu);
  const n1 = BES.a / Math.sqrt(1 - E2 * Math.sin(p1) ** 2);
  const r1 = BES.a * (1 - E2) / (1 - E2 * Math.sin(p1) ** 2) ** 1.5;
  const t1 = Math.tan(p1) ** 2, c1 = EP2 * Math.cos(p1) ** 2, d = (x - FE) / (n1 * K0);
  const p = p1 - (n1 * Math.tan(p1) / r1) * (d ** 2 / 2 - (5 + 3 * t1 + 10 * c1 - 4 * c1 ** 2 - 9 * EP2) * d ** 4 / 24
    + (61 + 90 * t1 + 298 * c1 + 45 * t1 ** 2 - 252 * EP2 - 3 * c1 ** 2) * d ** 6 / 720);
  const l = L0 + (d - (1 + 2 * t1 + c1) * d ** 3 / 6 + (5 - 2 * c1 + 28 * t1 - 3 * c1 ** 2 + 8 * EP2 + 24 * t1 ** 2) * d ** 5 / 120) / Math.cos(p1);
  return fromXYZ(helmert(toXYZ(deg(p), deg(l), BES), TOWGS, 1), WGS);
}

// 10km 조회용: 가운데 + 7.5km 둘레 8곳, 각 5km → 반경 10km 원을 빈틈없이 덮음
// ponytail: 10km 전용 배치. 더 큰 반경이 필요하면 둘레를 한 겹 더 추가
const RING = [[0, 0], ...Array.from({ length: 8 }, (_, k) => [7500 * Math.cos(k * Math.PI / 4), 7500 * Math.sin(k * Math.PI / 4)])];

module.exports = { guard, json, opinet, wgs84ToKatec, katecToWgs84, RING };
