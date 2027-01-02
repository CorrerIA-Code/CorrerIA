/* O QR Code de um texto curto (até a versão 10, correção M): a conta do shared/python/qr.py, para a tela desenhar sem internet. O tests/test_card_code.py compara os dois. */
var FIXING = [10, 16, 26, 18, 24, 16, 18, 22, 22, 26], BLOCKS = [1, 1, 1, 2, 2, 4, 4, 4, 5, 5];
var QR_MASKS = [function(x, y){ return (x + y) % 2 === 0; }, function(x, y){ return y % 2 === 0; }, function(x){ return x % 3 === 0; }, function(x, y){ return (x + y) % 3 === 0; },
  function(x, y){ return (Math.floor(x / 3) + Math.floor(y / 2)) % 2 === 0; }, function(x, y){ return x * y % 2 + x * y % 3 === 0; }, function(x, y){ return (x * y % 2 + x * y % 3) % 2 === 0; },
  function(x, y){ return ((x + y) % 2 + x * y % 3) % 2 === 0; }];
var POWERS = [1], LOGS = [0, 0];
for (var p = 1; p < 255; p++){ POWERS[p] = POWERS[p - 1] * 2 ^ (POWERS[p - 1] & 0x80 ? 0x11D : 0); LOGS[POWERS[p]] = p; }
function timesInField(a, b){ return a && b ? POWERS[(LOGS[a] + LOGS[b]) % 255] : 0; }
function fixingBytes(data, many){
  var g = [1], rest = new Array(many).fill(0);
  for (var i = 0; i < many; i++) g = g.concat(0).map(function(a, j){ return a ^ timesInField(j ? g[j - 1] : 0, POWERS[i]); });
  data.forEach(function(d){ var f = d ^ rest[0]; rest = rest.slice(1).concat(0).map(function(r, j){ return r ^ timesInField(g[j + 1], f); }); });
  return rest;
}
function smallSquares(v){
  if (v === 1) return [];
  var n = Math.floor(v / 7) + 2, step = Math.floor((v * 4 + n * 2 + 1) / (n * 2 - 2)) * 2, out = [];
  for (var i = 0; i < n - 1; i++) out.unshift(v * 4 + 10 - i * step);
  return [6].concat(out);
}
function dataBytes(v){
  var free = (16 * v + 128) * v + 64, n = Math.floor(v / 7) + 2;
  if (v >= 2) free -= (25 * n - 10) * n - 55 + (v >= 7 ? 36 : 0);
  return Math.floor(free / 8) - FIXING[v - 1] * BLOCKS[v - 1];
}
function bitsOf(n, size){ return n.toString(2).padStart(size, '0'); }
function qrBytes(text){
  var b = Array.from(new TextEncoder().encode(text)), v = 1;
  while (v <= 10 && 4 + (v < 10 ? 8 : 16) + 8 * b.length > 8 * dataBytes(v)) v++;
  if (v > 10) return null;
  var fits = 8 * dataBytes(v), bits = '0100' + bitsOf(b.length, v < 10 ? 8 : 16) + b.map(function(c){ return bitsOf(c, 8); }).join('');
  bits += '0'.repeat(Math.min(4, fits - bits.length)); bits += '0'.repeat((8 - bits.length % 8) % 8);
  var data = bits.match(/.{8}/g).map(function(x){ return parseInt(x, 2); });
  for (var pad = 0xEC; data.length < fits / 8; pad = pad === 0xEC ? 0x11 : 0xEC) data.push(pad);
  var n = BLOCKS[v - 1], short = Math.floor(data.length / n), long = data.length % n, blocks = [], at = 0, out = [];
  for (var k = 0; k < n; k++){ var size = short + (k >= n - long ? 1 : 0); blocks.push(data.slice(at, at + size)); at += size; }
  for (var j = 0; j <= short; j++) blocks.forEach(function(x){ if (j < x.length) out.push(x[j]); });
  var fixed = blocks.map(function(x){ return fixingBytes(x, FIXING[v - 1]); });
  for (j = 0; j < FIXING[v - 1]; j++) fixed.forEach(function(x){ out.push(x[j]); });
  return {v:v, bytes:out};
}
function withCheck(value, by, size){
  var r = value << size;
  while (r.toString(2).length > size && r) r ^= by << (r.toString(2).length - by.toString(2).length);
  return value << size | r;
}
function putKind(m, mask){
  var t = m.length, f = withCheck(mask, 0x537, 10) ^ 0x5412;
  for (var i = 0; i < 15; i++){
    var b = !!(f >> i & 1);
    if (i < 8){ m[i + (i > 5 ? 1 : 0)][8] = b; m[8][t - 1 - i] = b; } else { m[8][15 - i - (i > 8 ? 1 : 0)] = b; m[t - 15 + i][8] = b; }
  }
  m[t - 8][8] = true;
}
function fixedDrawing(v){
  var t = v * 4 + 17, m = [], at = smallSquares(v);
  for (var i = 0; i < t; i++) m.push(new Array(t).fill(null));
  [[3, 3], [t - 4, 3], [3, t - 4]].forEach(function(c){
    for (var dy = -4; dy < 5; dy++) for (var dx = -4; dx < 5; dx++){ var x = c[0] + dx, y = c[1] + dy, far = Math.max(Math.abs(dx), Math.abs(dy)); if (x >= 0 && x < t && y >= 0 && y < t) m[y][x] = far !== 2 && far !== 4; }
  });
  for (i = 8; i < t - 8; i++) m[6][i] = m[i][6] = i % 2 === 0;
  at.forEach(function(cy){ at.forEach(function(cx){
    if (cx === 6 && cy === 6 || cx === 6 && cy === t - 7 || cx === t - 7 && cy === 6) return;
    for (var dy = -2; dy < 3; dy++) for (var dx = -2; dx < 3; dx++) m[cy + dy][cx + dx] = Math.max(Math.abs(dx), Math.abs(dy)) !== 1;
  }); });
  if (v >= 7){ var mark = withCheck(v, 0x1F25, 12); for (i = 0; i < 18; i++) m[Math.floor(i / 3)][t - 11 + i % 3] = m[t - 11 + i % 3][Math.floor(i / 3)] = !!(mark >> i & 1); }
  putKind(m, 0);
  return m;
}
function freePlaces(m){
  var t = m.length, out = [], n = 0;
  for (var c = t - 1; c > 0; c -= 2, n++){
    var right = c <= 6 ? c - 1 : c;
    for (var i = 0; i < t; i++){ var y = n % 2 ? i : t - 1 - i; [right, right - 1].forEach(function(x){ if (m[y][x] === null) out.push([x, y]); }); }
  }
  return out;
}
// quanto o desenho atrapalha a leitura: fica o de menor castigo
function penaltyOf(m){
  var t = m.length, total = 0, dark = 0, across = m, down = m.map(function(_, x){ return m.map(function(l){ return l[x]; }); });
  across.concat(down).forEach(function(l){
    var s = l.map(Number).join('');
    (s.match(/0+|1+/g) || []).forEach(function(r){ if (r.length >= 5) total += r.length - 2; });
    var edge = '0000' + s + '0000';
    for (var i = 0; i < t - 2; i++) ['00001011101', '10111010000'].forEach(function(x){ if (edge.startsWith(x, i)) total += 40; });
  });
  for (var y = 0; y < t; y++) for (var x = 0; x < t; x++){ if (m[y][x]) dark++; if (y < t - 1 && x < t - 1 && m[y][x] === m[y][x + 1] && m[y][x] === m[y + 1][x] && m[y][x] === m[y + 1][x + 1]) total += 3; }
  return total + 10 * Math.floor(Math.abs(dark * 20 - t * t * 10) / (t * t));
}
/* as linhas de quadradinhos do QR Code (true = escuro), sem a margem; null quando o texto não cabe */
export function qrMatrix(text){
  var q = qrBytes(text); if (!q) return null;
  var frame = fixedDrawing(q.v), at = freePlaces(frame), bits = [], best = null;
  q.bytes.forEach(function(c){ for (var k = 7; k >= 0; k--) bits.push(c >> k & 1); });
  QR_MASKS.forEach(function(mask, n){
    var m = frame.map(function(l){ return l.slice(); });
    at.forEach(function(c, i){ m[c[1]][c[0]] = !!(bits[i] || 0) !== mask(c[0], c[1]); });
    putKind(m, n);
    var bad = penaltyOf(m); if (!best || bad < best[0]) best = [bad, m];
  });
  return best[1];
}
