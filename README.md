# KIPRIS 특허 검색 — 웹 + 앱(PWA) / Vercel 배포

## ✨ 특징

하나의 코드로 **웹 + 앱** 모두 제공:

- 🌐 **웹**: Vercel URL로 브라우저에서 바로 사용
- 📱 **앱(PWA)**: 홈 화면에 설치 → 독립 앱처럼 실행
  - Android Chrome / 데스크톱 Chrome·Edge → 주소창 오른쪽 **설치** 아이콘
  - iOS Safari → 공유 → **홈 화면에 추가**
- 📴 기본 UI는 오프라인 캐시(Service Worker) — API 호출은 항상 실시간

## 🚀 Vercel 배포 (1회 1~2분)

```bash
cd C:\Users\hanumul1\Desktop\claud\patent-vercel

vercel login        # ① 브라우저 인증 (GitHub/Email)
vercel --prod       # ② 프로덕션 배포 → 공개 URL 발급
```

배포 완료 시 다음 형태의 **공개 URL**이 출력됩니다:

```
✔ Production: https://patent-vercel-xxxx.vercel.app
```

이후 코드 수정 시 `vercel --prod` 한 번이면 재배포.

### GitHub 연동 자동 배포 (선택)

1. 이 폴더를 GitHub 저장소에 push
2. https://vercel.com/new → 저장소 Import → Deploy
3. 이후 `git push` 할 때마다 자동 재배포

## 🔑 API Key를 환경변수로 분리 (권장)

Vercel Dashboard → 프로젝트 → **Settings → Environment Variables**

| Key | Value |
|---|---|
| `KIPRIS_SERVICE_KEY` | 본인 KIPRIS Plus ServiceKey |

저장 후 `vercel --prod`로 재배포 시 적용.

## 📱 앱 설치 방법

### Android / 데스크톱 Chrome·Edge
- URL 접속 → 화면 하단 **"홈 화면에 설치"** 배너 클릭
- 또는 주소창 오른쪽 **⊕ 설치** 아이콘 클릭

### iPhone / iPad (Safari)
- URL 접속 → 공유 버튼 → **"홈 화면에 추가"**
- 홈 화면의 아이콘 터치 시 풀스크린 앱 모드로 실행

## 🧪 로컬 테스트

```bash
pip install -r requirements.txt
python api/index.py
# → http://localhost:5000
```

## 📁 구조

```
patent-vercel/
├── api/
│   └── index.py          # Flask 앱 + PWA 자산(동적 생성)
├── vercel.json           # 라우팅
├── requirements.txt
└── README.md
```

## ⚙️ 기능 요약

| 기능 | 내용 |
|---|---|
| 검색 방식 | 일반 검색(키워드) / 출원번호 |
| 검색 범위 | 발명의 명칭(권장) / 전체(명칭+초록+청구항) |
| 다중 단어 | 공백 구분 시 AND 조건 (모두 포함) |
| 기간 | 1~10년 (출원일 기준) |
| 상세 | 행 클릭 → 초록 모달 표시 |
| CSV | 클라이언트에서 직접 생성 (서버리스 호환) |
| 앱 설치 | PWA — Android/iOS/데스크톱 모두 |
| 오프라인 | UI 캐시 지원 (API는 온라인 필요) |
