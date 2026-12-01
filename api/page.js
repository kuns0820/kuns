// GET / → 비밀번호 확인 후 페이지에 카카오 JS 키를 넣어 내보냄
const fs = require('node:fs');
const path = require('node:path');
const { authorized } = require('./_lib');

const TEMPLATE = fs.readFileSync(path.join(__dirname, '_page.html'), 'utf8');

module.exports = (req, res) => {
  if (!authorized(req, res)) return;
  // 카카오 JS 키는 브라우저용 공개 키(등록 도메인에서만 동작). 형식이 맞을 때만 넣음
  const key = /^[0-9a-f]{32}$/.test(process.env.KAKAO_JS_KEY || '') ? process.env.KAKAO_JS_KEY : '';
  res.setHeader('Content-Type', 'text/html; charset=utf-8');
  res.setHeader('Cache-Control', 'no-store');
  res.end(TEMPLATE.replace('__KAKAO_JS_KEY__', key));
};
