// 내 PC에서 실행: npm run dev → http://localhost:8000 (Vercel 없이 같은 함수로 동작)
const http = require('node:http');
const fs = require('node:fs');
const path = require('node:path');
const routes = { '/api/around': require('./api/around'), '/api/config': require('./api/config') };

http.createServer((req, res) => {
  const p = new URL(req.url, 'http://x').pathname;
  if (routes[p]) return routes[p](req, res);
  if (p === '/' || p === '/index.html') {
    res.setHeader('Content-Type', 'text/html; charset=utf-8');
    return fs.createReadStream(path.join(__dirname, 'index.html')).pipe(res);
  }
  res.statusCode = 404;
  res.end();
}).listen(8000, '127.0.0.1', () => console.log('http://localhost:8000 열기 (종료: Ctrl+C)'));
