// GET /api/config → 카카오 JS 키(브라우저용 공개 키, 등록 도메인에서만 동작) + 기본 위치
// 기본 위치는 개인 주소일 수 있어 저장소가 아닌 환경변수 DEFAULT_PLACE에 둠
const { guard, json } = require('./_lib');

module.exports = (req, res) => {
  if (!guard(req, res)) return;
  json(res, 200, { kakaoKey: process.env.KAKAO_JS_KEY || '', defaultPlace: process.env.DEFAULT_PLACE || '' });
};
