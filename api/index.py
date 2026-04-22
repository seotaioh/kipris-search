# -*- coding: utf-8 -*-
"""
KIPRIS 특허 검색 — Vercel Serverless Flask App
경로: /api/index.py  (vercel.json 라우팅이 모든 경로를 여기로 연결)
"""

import os
import datetime as dt

import requests
import xmltodict
from flask import Flask, request, jsonify, render_template_string

DEFAULT_SERVICE_KEY = os.environ.get(
    "KIPRIS_SERVICE_KEY",
    "JzMicpF=51mTWCaPznnO9hVHdKNb6aBPVfTuCeXUF=Y=",
)

BASE_URL = "http://plus.kipris.or.kr/kipo-api/kipi/patUtiModInfoSearchSevice"
ADV_SEARCH_URL = f"{BASE_URL}/getAdvancedSearch"
APPLNO_SEARCH_URL = f"{BASE_URL}/getBibliographySumryInfoSearch"
ABSTRACT_URL = f"{BASE_URL}/getAbstractInfoSearch"

app = Flask(__name__)


# ---------- PWA 자산 ----------
MANIFEST_JSON = {
    "name": "KIPRIS 특허 검색",
    "short_name": "특허검색",
    "description": "KIPRIS Plus API 기반 특허/실용신안 검색 도구",
    "start_url": "/",
    "display": "standalone",
    "orientation": "portrait",
    "background_color": "#ffffff",
    "theme_color": "#1a4d8f",
    "lang": "ko",
    "icons": [
        {"src": "/icon-192.png", "sizes": "192x192", "type": "image/png", "purpose": "any maskable"},
        {"src": "/icon-512.png", "sizes": "512x512", "type": "image/png", "purpose": "any maskable"},
    ],
}

SERVICE_WORKER_JS = """
const CACHE = 'kipris-v1';
const ASSETS = ['/', '/manifest.json'];
self.addEventListener('install', e => {
  e.waitUntil(caches.open(CACHE).then(c => c.addAll(ASSETS)).then(()=>self.skipWaiting()));
});
self.addEventListener('activate', e => {
  e.waitUntil(self.clients.claim());
});
self.addEventListener('fetch', e => {
  const url = new URL(e.request.url);
  // API 호출은 항상 네트워크 우선
  if (url.pathname.startsWith('/api/')) return;
  // 정적 자원은 캐시 우선, 실패 시 네트워크
  e.respondWith(
    caches.match(e.request).then(r => r || fetch(e.request).then(resp => {
      const copy = resp.clone();
      caches.open(CACHE).then(c => c.put(e.request, copy));
      return resp;
    }).catch(() => caches.match('/')))
  );
});
"""

# 단순 PNG 아이콘 (네이비 배경 + 흰색 'P')
def _make_icon(size: int) -> bytes:
    """PIL 없이 작동하는 매우 단순한 단색 PNG 생성기 — 네이비 배경."""
    import struct, zlib
    # 단색 PNG: 모든 픽셀을 (#1a4d8f)로 채움
    r, g, b = 0x1a, 0x4d, 0x8f
    raw = b''.join(b'\x00' + bytes([r, g, b]) * size for _ in range(size))
    def chunk(tag, data):
        return struct.pack('>I', len(data)) + tag + data + struct.pack('>I', zlib.crc32(tag + data) & 0xffffffff)
    sig = b'\x89PNG\r\n\x1a\n'
    ihdr = struct.pack('>IIBBBBB', size, size, 8, 2, 0, 0, 0)
    idat = zlib.compress(raw, 9)
    return sig + chunk(b'IHDR', ihdr) + chunk(b'IDAT', idat) + chunk(b'IEND', b'')


# ---------- API 호출 ----------
def _get(url, params, service_key):
    params["ServiceKey"] = service_key
    r = requests.get(url, params=params, timeout=25)
    r.raise_for_status()
    return xmltodict.parse(r.content)


def _items_to_records(items):
    if not items:
        return []
    if isinstance(items, dict):
        items = [items]
    rows = []
    for it in items:
        if not isinstance(it, dict):
            continue
        rows.append({
            "출원번호":   it.get("applicationNumber") or it.get("ApplicationNumber") or "",
            "출원일":     it.get("applicationDate")   or it.get("ApplicationDate")   or "",
            "공개번호":   it.get("openNumber")        or it.get("OpenNumber")        or "",
            "공개일":     it.get("openDate")          or it.get("OpenDate")          or "",
            "등록번호":   it.get("registerNumber")    or it.get("RegistrationNumber") or "",
            "등록일":     it.get("registerDate")      or it.get("RegistrationDate")  or "",
            "발명의명칭": it.get("inventionTitle")    or it.get("InventionName")     or "",
            "출원인":     it.get("applicantName")     or it.get("ApplicantName")     or "",
            "발명자":     it.get("inventorName")      or it.get("InventorName")      or "",
            "IPC":        it.get("ipcNumber")         or it.get("IpcNumber")         or "",
            "초록":       it.get("astrtCont")         or it.get("Abstract")          or "",
            "법적상태":   it.get("registerStatus")    or it.get("LastDisposal")      or "",
        })
    return rows


def search_keyword(service_key, keyword, years, scope="title", max_rows=300):
    today = dt.date.today()
    from_d = today.replace(year=today.year - years).strftime("%Y%m%d")
    to_d = today.strftime("%Y%m%d")
    parts = [p for p in keyword.strip().split() if p]
    kw = "*".join(parts) if len(parts) > 1 else keyword.strip()

    all_items, page = [], 1
    while len(all_items) < max_rows:
        params = {
            "patent": "true", "utility": "true",
            "application": "true", "open": "true", "publication": "true",
            "registration": "true", "rejection": "true", "destruction": "true",
            "cancel": "true", "invalid": "true", "abandonment": "true",
            "pageNo": page, "numOfRows": 30,
            "applicationDate": f"{from_d}~{to_d}",
            "sortSpec": "AD", "descSort": "true",
        }
        if scope == "title":
            params["inventionTitle"] = kw
        else:
            params["word"] = kw
        data = _get(ADV_SEARCH_URL, params, service_key)
        try:
            body = data["response"]["body"]
            items = (body.get("items") or {}).get("item", [])
        except (KeyError, TypeError):
            break
        if not items:
            break
        recs = _items_to_records(items)
        all_items.extend(recs)
        total = int((body.get("count") or {}).get("totalCount", 0) or 0)
        if len(all_items) >= total or page > 20:
            break
        page += 1
    return all_items[:max_rows]


def search_applno(service_key, appl_no):
    params = {"applicationNumber": appl_no.replace("-", "").strip()}
    data = _get(APPLNO_SEARCH_URL, params, service_key)
    try:
        item = data["response"]["body"]["items"]["item"]
    except (KeyError, TypeError):
        return []
    return _items_to_records(item)


def fetch_abstract(service_key, appl_no):
    """출원번호로 초록만 조회."""
    try:
        data = _get(ABSTRACT_URL, {"applicationNumber": appl_no.replace("-", "").strip()}, service_key)
        item = data["response"]["body"]["items"]["item"]
        if isinstance(item, list):
            item = item[0] if item else {}
        return (item or {}).get("astrtCont", "") or ""
    except Exception:
        return ""


# ---------- HTML ----------
HTML = """<!doctype html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<meta name="theme-color" content="#1a4d8f">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-status-bar-style" content="black-translucent">
<meta name="apple-mobile-web-app-title" content="특허검색">
<link rel="manifest" href="/manifest.json">
<link rel="apple-touch-icon" href="/icon-192.png">
<title>KIPRIS 특허 검색</title>
<style>
  *{box-sizing:border-box}
  body{font-family:-apple-system,"Segoe UI","맑은 고딕",sans-serif;max-width:1100px;margin:24px auto;padding:0 16px;color:#222}
  h1{color:#1a4d8f;margin-bottom:4px}
  .sub{color:#666;margin-bottom:20px}
  fieldset{border:1px solid #d0d7de;border-radius:8px;padding:14px 18px;margin-bottom:14px;background:#fafbfc}
  legend{font-weight:600;color:#1a4d8f;padding:0 6px}
  label{display:inline-block;min-width:110px}
  input[type=text],input[type=number]{padding:7px 10px;border:1px solid #c8d1da;border-radius:6px;font-size:14px}
  input[type=text].full{width:70%}
  button{background:#1a4d8f;color:#fff;border:0;padding:9px 18px;border-radius:6px;font-size:14px;cursor:pointer;margin-right:6px}
  button.gray{background:#5a6470}
  button:disabled{background:#aab;cursor:wait}
  table{width:100%;border-collapse:collapse;font-size:13px;margin-top:8px}
  th{background:#eef3f9;text-align:left;padding:8px 6px;border-bottom:2px solid #c8d1da}
  td{padding:7px 6px;border-bottom:1px solid #eee;vertical-align:top}
  tr:hover td{background:#f7faff;cursor:pointer}
  #status{color:#1a4d8f;margin:8px 0;font-weight:500}
  .row{margin:8px 0}
  .hint{font-size:12px;color:#888;margin-top:4px}
  /* 모달 */
  .modal-bg{display:none;position:fixed;inset:0;background:rgba(0,0,0,.45);z-index:50;align-items:center;justify-content:center}
  .modal-bg.show{display:flex}
  .modal{background:#fff;border-radius:10px;max-width:780px;width:92%;max-height:86vh;
         overflow:auto;padding:22px 26px;box-shadow:0 12px 32px rgba(0,0,0,.25)}
  .modal h2{margin:0 0 10px;color:#1a4d8f;font-size:18px}
  .meta{font-size:13px;color:#444;margin-bottom:14px;line-height:1.65}
  .meta b{color:#1a4d8f}
  .abs-title{font-weight:600;color:#1a4d8f;margin:6px 0 6px}
  .abs-body{background:#f6f8fb;border:1px solid #e1e7ef;border-radius:6px;padding:12px 14px;
            font-size:13.5px;line-height:1.7;white-space:pre-wrap;min-height:80px}
  .modal-close{float:right;background:#5a6470;color:#fff;border:0;padding:6px 12px;
               border-radius:5px;cursor:pointer;font-size:13px}
  /* 설치 배너 */
  #installBar{display:none;position:fixed;left:50%;bottom:18px;transform:translateX(-50%);
              background:#1a4d8f;color:#fff;padding:10px 18px;border-radius:24px;
              box-shadow:0 6px 18px rgba(0,0,0,.25);font-size:14px;z-index:40}
  #installBar button{background:#fff;color:#1a4d8f;border:0;padding:5px 12px;
                     border-radius:14px;font-weight:600;cursor:pointer;margin-left:10px}
  /* 모바일 반응형 */
  @media (max-width: 720px) {
    body{margin:12px auto;padding:0 10px}
    h1{font-size:20px}
    label{min-width:auto;display:block;margin-bottom:4px}
    input[type=text].full{width:100%}
    fieldset{padding:10px 12px}
    button{padding:10px 14px;font-size:14px;margin-bottom:4px}
    table{font-size:12px}
    th,td{padding:6px 4px}
    /* 모바일에선 일부 컬럼 숨김 */
    th:nth-child(2), td:nth-child(2),
    th:nth-child(5), td:nth-child(5){display:none}
    .modal{padding:16px 18px}
    .modal h2{font-size:16px}
  }
</style>
</head>
<body>
  <h1>🔍 KIPRIS 특허 검색</h1>
  <div class="sub">키워드 / 출원번호 검색 · 1~10년 범위 · CSV 다운로드 · 📱 앱 설치 가능</div>

  <div id="installBar">
    📲 홈 화면에 설치하시겠어요?
    <button id="btnInstall">설치</button>
    <button id="btnDismiss" style="background:transparent;color:#fff;border:1px solid #fff">닫기</button>
  </div>

  <fieldset>
    <legend>① API Key</legend>
    <div class="row">
      <label>ServiceKey:</label>
      <input id="apikey" type="text" class="full" value="{{ default_key }}">
    </div>
    <div class="sub" style="margin:0">plus.kipris.or.kr 발급 키</div>
  </fieldset>

  <fieldset>
    <legend>② 검색 조건</legend>
    <div class="row">
      <label>검색 방식:</label>
      <label style="min-width:auto"><input type="radio" name="mode" value="keyword" checked> 일반 검색(키워드)</label>
      &nbsp;&nbsp;
      <label style="min-width:auto"><input type="radio" name="mode" value="applno"> 출원번호 검색</label>
    </div>
    <div class="row">
      <label id="qlabel">검색어:</label>
      <input id="query" type="text" class="full" placeholder="예: 오거 제빙기 (공백=모두 포함)">
    </div>
    <div class="row">
      <label>검색 범위:</label>
      <label style="min-width:auto"><input type="radio" name="scope" value="title" checked> 발명의 명칭(권장)</label>
      &nbsp;&nbsp;
      <label style="min-width:auto"><input type="radio" name="scope" value="all"> 전체(명칭+초록+청구항)</label>
    </div>
    <div class="row">
      <label>검색 기간:</label>
      <input id="years" type="number" min="1" max="10" value="5"> 년 (1~10)
    </div>
    <div class="row" style="margin-top:14px">
      <button id="btnSearch">🔍 검색 실행</button>
      <button id="btnCsv" class="gray">📄 CSV 다운로드</button>
      <button id="btnClear" class="gray">🧹 초기화</button>
    </div>
  </fieldset>

  <div id="status">대기 중…</div>

  <fieldset>
    <legend>③ 검색 결과</legend>
    <div class="hint">💡 행을 클릭하면 초록(상세)을 볼 수 있습니다.</div>
    <div id="results">검색 결과가 여기에 표시됩니다.</div>
  </fieldset>

  <!-- 상세 모달 -->
  <div id="modalBg" class="modal-bg" onclick="if(event.target===this)closeModal()">
    <div class="modal">
      <button class="modal-close" onclick="closeModal()">닫기 ✕</button>
      <h2 id="mTitle">발명 상세</h2>
      <div class="meta" id="mMeta"></div>
      <div class="abs-title">📄 초록</div>
      <div class="abs-body" id="mAbs">불러오는 중…</div>
    </div>
  </div>

<script>
const $ = id => document.getElementById(id);
let lastRows = [];

document.querySelectorAll('input[name=mode]').forEach(r => {
  r.addEventListener('change', () => {
    const m = document.querySelector('input[name=mode]:checked').value;
    $('qlabel').textContent = m === 'applno' ? '출원번호:' : '검색어:';
    $('query').placeholder = m === 'applno' ? '예: 1020230012345' : '예: 오거 제빙기 (공백=모두 포함)';
  });
});

$('btnSearch').onclick = async () => {
  const apikey = $('apikey').value.trim();
  const query = $('query').value.trim();
  const mode = document.querySelector('input[name=mode]:checked').value;
  const scope = document.querySelector('input[name=scope]:checked').value;
  const years = parseInt($('years').value, 10);
  if (!apikey) { alert('API Key를 입력하세요.'); return; }
  if (!query) { alert('검색어 또는 출원번호를 입력하세요.'); return; }

  $('btnSearch').disabled = true;
  $('status').textContent = '검색 중…';
  $('results').innerHTML = '';
  try {
    const r = await fetch('/api/search', {
      method:'POST', headers:{'Content-Type':'application/json'},
      body: JSON.stringify({apikey, query, mode, scope, years})
    });
    const data = await r.json();
    if (!r.ok) throw new Error(data.error || '검색 실패');
    lastRows = data.rows || [];
    if (!lastRows.length) {
      $('status').textContent = '결과 없음';
      $('results').innerHTML = '<i>일치하는 결과가 없습니다.</i>';
    } else {
      $('status').textContent = `검색 완료 — ${lastRows.length.toLocaleString()} 건`;
      renderTable(lastRows);
    }
  } catch (e) {
    $('status').textContent = '오류: ' + e.message;
  } finally {
    $('btnSearch').disabled = false;
  }
};

function esc(s){return (s??'').toString().replace(/</g,'&lt;');}

function renderTable(rows) {
  const cols = ['출원번호','출원일','발명의명칭','출원인','IPC','법적상태'];
  let html = '<table><thead><tr>' +
             cols.map(c=>`<th>${c}</th>`).join('') + '</tr></thead><tbody>';
  rows.forEach((r, i) => {
    html += `<tr data-idx="${i}">` + cols.map(c=>`<td>${esc(r[c])}</td>`).join('') + '</tr>';
  });
  html += '</tbody></table>';
  $('results').innerHTML = html;
  $('results').querySelectorAll('tr[data-idx]').forEach(tr => {
    tr.addEventListener('click', () => openModal(parseInt(tr.dataset.idx, 10)));
  });
}

async function openModal(idx) {
  const r = lastRows[idx];
  if (!r) return;
  $('mTitle').textContent = r['발명의명칭'] || '(제목 없음)';
  $('mMeta').innerHTML =
    `<b>출원번호:</b> ${esc(r['출원번호'])} &nbsp; <b>출원일:</b> ${esc(r['출원일'])}<br>` +
    `<b>출원인:</b> ${esc(r['출원인'])}<br>` +
    `<b>발명자:</b> ${esc(r['발명자'])}<br>` +
    `<b>IPC:</b> ${esc(r['IPC'])}<br>` +
    `<b>등록번호:</b> ${esc(r['등록번호'])} &nbsp; <b>법적상태:</b> ${esc(r['법적상태'])}`;
  $('modalBg').classList.add('show');

  let abs = (r['초록'] || '').trim();
  if (abs) {
    $('mAbs').textContent = abs;
  } else {
    $('mAbs').textContent = '불러오는 중…';
    try {
      const apikey = $('apikey').value.trim();
      const resp = await fetch('/api/abstract', {
        method:'POST', headers:{'Content-Type':'application/json'},
        body: JSON.stringify({apikey, applno: r['출원번호']})
      });
      const data = await resp.json();
      abs = (data.abstract || '').trim();
      r['초록'] = abs;  // 캐시
      $('mAbs').textContent = abs || '(초록 없음)';
    } catch (e) {
      $('mAbs').textContent = '초록 조회 실패: ' + e.message;
    }
  }
}

function closeModal() {
  $('modalBg').classList.remove('show');
}
document.addEventListener('keydown', e => { if (e.key === 'Escape') closeModal(); });

// ===== PWA: 서비스워커 등록 + 설치 프롬프트 =====
if ('serviceWorker' in navigator) {
  window.addEventListener('load', () => navigator.serviceWorker.register('/sw.js').catch(()=>{}));
}
let deferredPrompt = null;
window.addEventListener('beforeinstallprompt', e => {
  e.preventDefault();
  deferredPrompt = e;
  if (!localStorage.getItem('installDismissed')) $('installBar').style.display = 'block';
});
$('btnInstall').onclick = async () => {
  if (!deferredPrompt) return;
  deferredPrompt.prompt();
  await deferredPrompt.userChoice;
  deferredPrompt = null;
  $('installBar').style.display = 'none';
};
$('btnDismiss').onclick = () => {
  localStorage.setItem('installDismissed', '1');
  $('installBar').style.display = 'none';
};
window.addEventListener('appinstalled', () => $('installBar').style.display = 'none');

// CSV는 클라이언트에서 직접 생성 (서버리스에서 상태 보관 불가)
$('btnCsv').onclick = () => {
  if (!lastRows.length) { alert('먼저 검색을 수행하세요.'); return; }
  const cols = ['출원번호','출원일','공개번호','공개일','등록번호','등록일',
                '발명의명칭','출원인','발명자','IPC','초록','법적상태'];
  const esc = v => {
    const s = (v ?? '').toString().replace(/"/g, '""');
    return /[",\\n\\r]/.test(s) ? `"${s}"` : s;
  };
  const lines = [cols.join(',')];
  for (const r of lastRows) lines.push(cols.map(c => esc(r[c])).join(','));
  const csv = '\\uFEFF' + lines.join('\\r\\n');
  const blob = new Blob([csv], {type:'text/csv;charset=utf-8;'});
  const url = URL.createObjectURL(blob);
  const ts = new Date().toISOString().replace(/[-:T]/g,'').slice(0,14);
  const a = document.createElement('a');
  a.href = url; a.download = `patent_search_${ts}.csv`;
  document.body.appendChild(a); a.click();
  document.body.removeChild(a); URL.revokeObjectURL(url);
};

$('btnClear').onclick = () => {
  $('query').value = '';
  $('results').innerHTML = '검색 결과가 여기에 표시됩니다.';
  $('status').textContent = '대기 중…';
  lastRows = [];
};
</script>
</body>
</html>
"""


@app.route("/")
def index():
    return render_template_string(HTML, default_key=DEFAULT_SERVICE_KEY)


# ---------- PWA 라우트 ----------
@app.route("/manifest.json")
def manifest():
    from flask import Response
    import json as _json
    return Response(_json.dumps(MANIFEST_JSON, ensure_ascii=False),
                    mimetype="application/manifest+json")


@app.route("/sw.js")
def service_worker():
    from flask import Response
    return Response(SERVICE_WORKER_JS, mimetype="application/javascript")


@app.route("/icon-192.png")
def icon_192():
    from flask import Response
    return Response(_make_icon(192), mimetype="image/png")


@app.route("/icon-512.png")
def icon_512():
    from flask import Response
    return Response(_make_icon(512), mimetype="image/png")


@app.route("/api/abstract", methods=["POST"])
def api_abstract():
    data = request.get_json(force=True)
    apikey = (data.get("apikey") or "").strip()
    appl_no = (data.get("applno") or "").strip()
    if not apikey or not appl_no:
        return jsonify({"error": "apikey/applno 필요"}), 400
    return jsonify({"abstract": fetch_abstract(apikey, appl_no)})


@app.route("/api/search", methods=["POST"])
def api_search():
    data = request.get_json(force=True)
    apikey = (data.get("apikey") or "").strip()
    query = (data.get("query") or "").strip()
    mode = data.get("mode") or "keyword"
    scope = data.get("scope") or "title"
    years = int(data.get("years") or 5)
    if not apikey or not query:
        return jsonify({"error": "apikey/query 필요"}), 400
    try:
        if mode == "applno":
            rows = search_applno(apikey, query)
        else:
            rows = search_keyword(apikey, query, years, scope=scope)
        return jsonify({"rows": rows})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


# Vercel은 모듈의 `app` 변수를 자동으로 WSGI 앱으로 인식
if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
