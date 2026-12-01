// 내 PC에서 실행: npm run dev → http://localhost:8000 (Vercel 없이 같은 함수로 동작)
const http = require('node:http');
const page = require('./api/page');
const around = require('./api/around');

http.createServer((req, res) => {
  const p = new URL(req.url, 'http://x').pathname;
  if (p === '/' || p === '/index.html') return page(req, res);
  if (p === '/api/around') return around(req, res);
  res.statusCode = 404;
  res.end();
}).listen(8000, '127.0.0.1', () => console.log('http://localhost:8000 열기 (종료: Ctrl+C)'));
