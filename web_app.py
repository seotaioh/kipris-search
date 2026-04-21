import io
import json
import os

import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill
import requests
from flask import Flask, make_response, render_template_string, request

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

from REST_API import call_kipris_bibliography


app = Flask(__name__)


HTML = """
<!doctype html>
<html lang="ko">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width,initial-scale=1" />
  <title>KIPRIS Plus 검색</title>
  <style>
    :root {
      --bg: linear-gradient(135deg, #f7f8f3, #eef6ff);
      --card: #ffffff;
      --text: #1f2937;
      --accent: #0f766e;
      --accent-2: #f59e0b;
      --error: #b91c1c;
      --border: #d1d5db;
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      font-family: "Segoe UI", "Malgun Gothic", sans-serif;
      color: var(--text);
      background: var(--bg);
      min-height: 100vh;
      padding: 24px;
    }
    .wrap {
      max-width: 980px;
      margin: 0 auto;
    }
    .card {
      background: var(--card);
      border: 1px solid var(--border);
      border-radius: 16px;
      padding: 20px;
      box-shadow: 0 14px 30px rgba(15, 118, 110, 0.08);
      animation: rise .4s ease;
    }
    @keyframes rise {
      from { opacity: .5; transform: translateY(6px); }
      to { opacity: 1; transform: translateY(0); }
    }
    h1 {
      margin: 0 0 14px;
      font-size: clamp(22px, 4vw, 34px);
      letter-spacing: .2px;
    }
    .desc {
      margin-bottom: 16px;
      opacity: .85;
    }
    form {
      display: grid;
      gap: 12px;
      grid-template-columns: 1fr 1fr;
    }
    .full { grid-column: 1 / -1; }
    label {
      font-size: 13px;
      font-weight: 700;
      display: block;
      margin-bottom: 6px;
    }
    input, select {
      width: 100%;
      padding: 10px 12px;
      border: 1px solid var(--border);
      border-radius: 10px;
      font-size: 15px;
    }
    button {
      border: 0;
      background: linear-gradient(90deg, var(--accent), #0ea5e9);
      color: #fff;
      padding: 11px 16px;
      border-radius: 10px;
      font-size: 15px;
      font-weight: 700;
      cursor: pointer;
    }
    .error {
      margin-top: 14px;
      color: var(--error);
      font-weight: 700;
    }
    .advanced {
      border: 1px dashed var(--border);
      border-radius: 12px;
      padding: 10px;
      background: #fcfffe;
    }
    .advanced h3 {
      margin: 0 0 10px;
      font-size: 14px;
      color: #0b4f4a;
    }
    .result {
      margin-top: 18px;
      border-top: 1px dashed var(--border);
      padding-top: 18px;
    }
    .meta {
      display: flex;
      gap: 16px;
      flex-wrap: wrap;
      margin-bottom: 10px;
      font-size: 14px;
    }
    .pill {
      background: #ecfeff;
      border: 1px solid #a5f3fc;
      color: #0f172a;
      border-radius: 99px;
      padding: 6px 10px;
    }
    details {
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 10px 12px;
      margin-top: 10px;
      background: #fafafa;
    }
    summary {
      cursor: pointer;
      font-weight: 700;
      color: #111827;
    }
    table {
      width: 100%;
      border-collapse: collapse;
      margin-top: 10px;
    }
    td {
      border-top: 1px solid #e5e7eb;
      padding: 8px;
      vertical-align: top;
      font-size: 14px;
      word-break: break-all;
    }
    td:first-child {
      width: 32%;
      color: #334155;
      font-weight: 700;
      background: #f9fafb;
    }
    .foot {
      margin-top: 14px;
      font-size: 12px;
      color: #475569;
    }
    .btn-excel {
      display: inline-block;
      margin-top: 12px;
      border: 0;
      background: linear-gradient(90deg, #16a34a, #15803d);
      color: #fff;
      padding: 10px 18px;
      border-radius: 10px;
      font-size: 14px;
      font-weight: 700;
      cursor: pointer;
      text-decoration: none;
    }
    @media (max-width: 760px) {
      form { grid-template-columns: 1fr; }
    }
  </style>
</head>
<body>
  <div class="wrap">
    <div class="card">
      <h1>KIPRIS Plus 특허/실용신안 검색</h1>
      <div class="desc">localhost에서 바로 조회할 수 있는 검색 화면입니다.</div>

      <form method="post">
        <div class="full">
          <label for="service_key">ServiceKey</label>
          <input id="service_key" name="service_key" type="text" value="{{ service_key }}" readonly style="background:#f3f4f6;color:#6b7280;cursor:not-allowed;" />
        </div>

        <div>
          <label for="search_type">검색구분</label>
          <select id="search_type" name="search_type">
            <option value="1" {% if search_type == '1' %}selected{% endif %}>특허</option>
            <option value="2" {% if search_type == '2' %}selected{% endif %}>실용신안</option>
          </select>
        </div>

        <div>
          <label for="application_number">출원번호</label>
          <input id="application_number" name="application_number" type="text" value="{{ application_number }}" placeholder="예: 1020050050026" />
        </div>

        <div class="full advanced">
          <h3>상세 검색(선택)</h3>
          <div style="display:grid;gap:10px;grid-template-columns:1fr 1fr;">
            <div>
              <label for="keyword">키워드(발명의 명칭)</label>
              <input id="keyword" name="keyword" type="text" value="{{ keyword }}" placeholder="예: 배터리" />
            </div>
            <div>
              <label for="applicant">출원인</label>
              <input id="applicant" name="applicant" type="text" value="{{ applicant }}" placeholder="예: 삼성전자" />
            </div>
            <div>
              <label for="inventor">발명자</label>
              <input id="inventor" name="inventor" type="text" value="{{ inventor }}" placeholder="예: 홍길동" />
            </div>
            <div>
              <label for="years">검색 기간</label>
              <select id="years" name="years">
                <option value="">선택 안 함</option>
                {% for y in year_options %}
                <option value="{{ y }}" {% if years == y %}selected{% endif %}>최근 {{ y }}년</option>
                {% endfor %}
              </select>
            </div>
          </div>
        </div>

        <div class="full">
          <button type="submit">검색 실행</button>
        </div>
      </form>

      {% if error %}
      <div class="error">{{ error }}</div>
      {% endif %}

      {% if result %}
      <div class="result">
        <div class="meta">
          <span class="pill">총 검색 건수: {{ result['count'] }}</span>
          {% if result['use_advanced'] %}
          <span class="pill">상세검색</span>
          {% else %}
          <span class="pill">출원번호 단건 조회</span>
          {% endif %}
        </div>

        {% if not result['items'] %}
        <div>조회 결과가 없습니다.</div>
        {% endif %}

        {% for row in result['items'] %}
        <details {% if loop.index == 1 %}open{% endif %}>
          <summary>
            [{{ loop.index }}] {{ row.get('inventionTitle') or row.get('inventionName') or '제목 없음' }}
            &nbsp;<span style="font-weight:400;font-size:12px;color:#64748b;">{{ row.get('applicationNumber','') }} | {{ row.get('registerStatus','') }}</span>
          </summary>
          {% if row.get('drawing') %}
          <div style="margin:8px 0;"><img src="{{ row['drawing'] }}" alt="도면" style="max-height:120px;border:1px solid #e5e7eb;border-radius:6px;" /></div>
          {% endif %}
          <table>
            {% for k, v in row.items() %}
            {% if k not in ('bigDrawing', 'drawing') %}
            <tr>
              <td>{{ k }}</td>
              <td>{{ '' if v is none else v }}</td>
            </tr>
            {% endif %}
            {% endfor %}
            {% if row.get('bigDrawing') %}
            <tr><td>bigDrawing</td><td><a href="{{ row['bigDrawing'] }}" target="_blank">원본 도면 보기</a></td></tr>
            {% endif %}
          </table>
        </details>
        {% endfor %}

        <form method="post" action="/download" style="margin-top:10px;">
          <input type="hidden" name="items_json" value="{{ result['items'] | tojson }}" />
          <input type="hidden" name="keyword" value="{{ keyword }}" />
          <input type="hidden" name="search_type" value="{{ search_type }}" />
          <button type="submit" class="btn-excel">&#128190; 엑셀 다운로드</button>
        </form>
        <div class="foot">검색 결과 키 값은 KIPRIS Plus API 스펙과 응답에 따라 달라질 수 있습니다.</div>
      </div>
      {% endif %}
    </div>
  </div>
</body>
</html>
"""


FIXED_SERVICE_KEY = os.getenv("KIPRIS_SERVICE_KEY", "")


@app.route("/", methods=["GET", "POST"])
def index():
    service_key = FIXED_SERVICE_KEY
    search_type = "1"
    application_number = ""
    keyword = ""
    applicant = ""
    inventor = ""
    years = ""
    year_options = [str(i) for i in range(1, 11)]
    result = None
    error = None

    if request.method == "POST":
        service_key = request.form.get("service_key", "").strip()
        search_type = request.form.get("search_type", "1").strip()
        application_number = request.form.get("application_number", "").strip()
        keyword = request.form.get("keyword", "").strip()
        applicant = request.form.get("applicant", "").strip()
        inventor = request.form.get("inventor", "").strip()
        years = request.form.get("years", "").strip()

        service_key = FIXED_SERVICE_KEY
        if not service_key:
            error = "ServiceKey를 입력하세요."
        elif search_type not in {"1", "2"}:
            error = "검색구분은 1(특허) 또는 2(실용신안)만 가능합니다."
        elif not any([application_number, keyword, applicant, inventor]):
            error = "출원번호 또는 상세 검색어(키워드/출원인/발명자) 중 하나 이상 입력하세요."
        elif years and years not in set(year_options):
            error = "검색 기간은 1년~10년 범위에서 선택하세요."
        else:
            try:
                result = call_kipris_bibliography(
                    service_key=service_key,
                    application_number=application_number,
                    search_type=search_type,
                    keyword=keyword,
                    applicant=applicant,
                    inventor=inventor,
                    years=years,
                )
            except requests.RequestException as exc:
                error = f"네트워크/HTTP 오류: {exc}"
            except ValueError as exc:
                error = str(exc)
            except Exception as exc:
                error = f"응답 처리 오류: {exc}"

    return render_template_string(
        HTML,
        service_key=service_key,
        search_type=search_type,
        application_number=application_number,
        keyword=keyword,
        applicant=applicant,
        inventor=inventor,
        years=years,
        year_options=year_options,
        result=result,
        error=error,
    )


# 엑셀 컬럼 한글 매핑 (우선순위 순서 유지)
EXCEL_COLUMNS = [
    ("inventionTitle",    "발명의 명칭"),
    ("applicationNumber", "출원번호"),
    ("applicationDate",   "출원일"),
    ("applicantName",     "출원인"),
    ("inventorName",      "발명자"),
    ("registerNumber",    "등록번호"),
    ("registerDate",      "등록일"),
    ("registerStatus",    "등록상태"),
    ("openNumber",        "공개번호"),
    ("openDate",          "공개일"),
    ("publicationNumber", "공고번호"),
    ("publicationDate",   "공고일"),
    ("ipcNumber",         "IPC 분류"),
    ("astrtCont",         "요약"),
    ("bigDrawing",        "도면 URL"),
]


def _make_excel(items, keyword="", search_type="1"):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "검색결과"

    # 헤더 스타일
    hdr_fill = PatternFill("solid", fgColor="0F766E")
    hdr_font = Font(bold=True, color="FFFFFF", size=11)
    hdr_align = Alignment(horizontal="center", vertical="center", wrap_text=True)

    # 지정 컬럼 목록 + 응답에 있는 나머지 컬럼 동적 추가
    mapped_keys = {k for k, _ in EXCEL_COLUMNS}
    extra_keys = []
    for row in items:
        for k in row.keys():
            if k not in mapped_keys and k not in extra_keys:
                extra_keys.append(k)

    columns = EXCEL_COLUMNS + [(k, k) for k in extra_keys]

    # 헤더 행
    for col_idx, (_, label) in enumerate(columns, start=1):
        cell = ws.cell(row=1, column=col_idx, value=label)
        cell.fill = hdr_fill
        cell.font = hdr_font
        cell.alignment = hdr_align

    # 데이터 행
    wrap = Alignment(wrap_text=True, vertical="top")
    for row_idx, item in enumerate(items, start=2):
        for col_idx, (key, _) in enumerate(columns, start=1):
            val = item.get(key, "")
            cell = ws.cell(row=row_idx, column=col_idx, value="" if val is None else str(val))
            cell.alignment = wrap
        # 짝수 행 연한 배경
        if row_idx % 2 == 0:
            light = PatternFill("solid", fgColor="F0FDF4")
            for col_idx in range(1, len(columns) + 1):
                ws.cell(row=row_idx, column=col_idx).fill = light

    # 열 너비 자동 조정
    col_widths = {"요약": 50, "발명의 명칭": 40, "도면 URL": 30}
    for col_idx, (_, label) in enumerate(columns, start=1):
        ws.column_dimensions[openpyxl.utils.get_column_letter(col_idx)].width = col_widths.get(label, 18)

    ws.row_dimensions[1].height = 22
    ws.freeze_panes = "A2"

    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return buf


@app.route("/download", methods=["POST"])
def download():
    items_json = request.form.get("items_json", "[]")
    keyword = request.form.get("keyword", "result")
    search_type = request.form.get("search_type", "1")

    try:
        items = json.loads(items_json)
    except (json.JSONDecodeError, ValueError):
        items = []

    if not items:
        return "다운로드할 데이터가 없습니다.", 400

    buf = _make_excel(items, keyword=keyword, search_type=search_type)

    from datetime import datetime
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    type_label = "특허" if search_type == "1" else "실용신안"
    filename = f"KIPRIS_{type_label}_{keyword or 'search'}_{ts}.xlsx"

    response = make_response(buf.read())
    response.headers["Content-Type"] = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    response.headers["Content-Disposition"] = f"attachment; filename*=UTF-8''{filename}"
    return response


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)