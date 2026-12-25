# 끼니픽 (레시피 사이트, 임시 이름 · 옛 한끼픽) — 냉장고 재료 → 만들 수 있는 요리 → 레시피 랭킹·평점

뚜둥과 별개. 지난 기록: projects/history/recipe.md.

## 지금 상태 (12/23)
- 주소: https://tenpm-lab.github.io/tenpm-auto/kkinipick/ (검색 제외 noindex). 사장님이 써보면서 하나씩 고치는 방식 — 고친 뒤 바로 main 에 반영.
- 화면: docs/kkinipick/index.html(스타일)·app.js(동작) 를 직접 고친다. app.js 를 고치면 index.html 의 app.js?v= 값도 같이 바꾼다(안 바꾸면 브라우저가 옛 파일을 씀, 12/23). data.json 은 recipe/site_build.py 가 recipe/data 로 만들고 recipe.yml 이 수집 뒤 매일 갱신.
- 되는 것: 냉장고 담기(직접·구매내역 글자 붙여넣기), 지금 되는 요리/1~2개만 사면 되는 요리, 요리별 랭킹(조회수·좋아요·셰프)+영상 화면 안 재생, 저장·평가(이 기기에만), 요리 모드 타이머.
- 12/23 저녁: 폰 뒤로 가기 동작, 끼니픽 로고 누르면 홈, 요리 목록에 사진(조회수 1위 영상 썸네일), 대표이미지(icon.png·touch.png·og.jpg, 그리는 코드 recipe/brand/make_art.py). 대표이미지는 사장님 반응 보고 수정.
- 비공개 시험판(Claude 아티팩트 1408d03f-43df-4d64-bdb5-97d49c4b2a0c): 캡처·영수증 사진 읽기(Claude) 있음, 영상 재생 안 됨. 웹주소 버전은 반대(사진 읽기 없음). 아티팩트는 사장님이 볼 때만 맞춰 올리면 됨.

## 홈 화면 (12/24 저녁)
- 냉장고 칩 × 로 바로 삭제(되돌리기), "✎ 추가·수정" 버튼. 음식 종류 탭(app.js CUISINE: 이름 규칙, 안 걸리면 한식). 룰렛(반찬 제외 SIDE, 지금 되는 것/1~2개/인기 전체 + 종류). 12/24 밤 사장님 요청: 주사위를 직접 누르면 메뉴가 돌다가 감속해 멈추고 축하 연출(roll/drawSpin). 폰 확인 대기.
- 12/24 밤 AI 사진(사장님 "ai로 자연스럽게 뽑아서 넣자, 일회성"): 설명은 Claude가 직접(recipe/ai_prompts.json = 남은 요리) → recipe_ai_photo.yml 수동 실행 → photo-check 브랜치에서 눈 검수 → docs/kkinipick/ai/ + ai.json. 영상 사진이 생기면 그게 우선. 76개 넣음, 25개 남음(Cloudflare 하루 한도 소진, 12/25 09시 뒤 다시). 영상 로봇이 새로 "못 고름" 판정한 요리도 그때 같이.
- 12/24 23:46 사장님: AI 그림 표시(AI 배지) 빼기(반영함), 빈 요리는 로봇 기다리지 말고 전부 AI로 채우기(하루 약 170장, 12/25 09시부터). (아래 자동화로 대체)
- 12/25 새벽 자동화(사장님 "자동으로 채워주면 좋을거 같은데"): recipe_ai_photo.yml 매일 17:05 — 제미나이 설명 → Cloudflare 그림 → 제미나이 검사 → 통과만 반영(3번까지 재시도, ai_tries.json). 눈 검수는 안 하니 이상한 사진 제보가 오면 docs/kkinipick/ai/ 파일과 ai.json 에서 빼기. 첫 실행 확인 필요.
- 12/25 오전 사장님 "구글 어쩌구 아무도 안 궁금해, 보고 누르게": 홈 룰렛 배너 문구 + 냉장고 채우기 타일 3개(영수증·붙여넣기·직접). Google AI 안내는 화면 맨 아래 작은 글씨로 옮김(지우지는 않음). 디자인 손질은 index.html 끝의 "12/24 디자인 손질" 블록(Pretendard). 사장님 반응 보고 수정.

## 요리 사진·묶음 (12/23)
- recipe/pick_photo.py(recipe_photo.yml, 매일 21:40): 짤린 사진은 코드로 거르고, 제미나이가 고른 뒤 한 장씩 재검사(글자·합성·띠). docs/kkinipick/photos.json. 통과한 사진만 화면에 쓰고 나머지는 음식 그림(app.js ICON). 다시 고르려면 그 요리 줄을 지운다.
- 확인용 모음 사진은 photo-check 브랜치(sheet.jpg, names.txt). `git fetch origin photo-check` 로 보고, 다 끝나면 브랜치를 지우고 pick_photo.py 의 sheet() 호출도 뺀다.
- 비슷한 요리는 화면에서만 묶음(app.js groupDishes: 이름 끝이 같으면 대표 요리 아래로, 예외 APART). 509 → 391개.
- 다음(12/24): 식품안전나라 접속 불가로 식약처 DB는 접고 AI 음식 사진(Cloudflare Workers AI flux-1-schnell, 무료 하루 1만 Neurons). 사장님이 Secrets `CF_ACCOUNT_ID`·`CF_AI_TOKEN` 넣으면 시험 10장 → 눈으로 확인 → 빈 요리 채우기. 화면에 AI 생성 사진 표시. 남의 사진 긁어오기는 안 함.
- 12/24 `CF_ACCOUNT_ID` 저장 완료. `CF_AI_TOKEN`은 사장님이 직접 붙여넣는 중(부탁해 둠). 넣으면 Actions "끼니픽 AI 사진 시험"(recipe_ai_photo.yml) 실행 → photo-check 브랜치 sheet.jpg 확인. 시험만 하며 사이트 반영은 아직.
- 12/24 12:35 토큰 저장 확인, AI 사진 시험 성공(3장: 된장찌개·간짜장·간장계란밥). 제미나이 한도 때문에 3장만 → 본작업은 요리 여러 개를 한 번에 설명받게 바꿀 것. 사장님 확인 뒤 사이트 반영.
- 12/24 12:40 사장님 제안: 영상이 여러 개니 그중 쓸 만한 게 있지 않겠나 → AI 사진은 보류. 로봇이 요리당 영상 12개·24장까지 보고, 사진 없던 102개도 다시 봄(recipe/photo_wide.json). 그래도 없는 것만 AI 사진 검토.

## 다음
1. 사장님이 폰에서 영상 재생 확인 → 피드백 반영. (12/23 배포 확인: 화면·랭킹·썸네일·재생기 뜸. Claude 확인용 브라우저에선 뚜둥 영상·설정까지 "Video unavailable"이 나와 재생 여부는 판정 못 함. 첫 접속은 data.json 3MB 때문에 몇 초 걸림 → 나눠 받기 검토.)
2. 웹 버전 캡처·영수증 읽기: **12/24 켜짐** — recipe/scan/worker.js(Cloudflare Workers, https://kkinipick-scan.kkinipick.workers.dev), 올리기 recipe_scan.yml(수동), 키는 Secrets `SCAN_GEMINI_KEY`(별도 프로젝트)·`CF_DEPLOY_TOKEN`. 가짜 영수증으로 확인(식재료 4개만 읽고 키친타월 제외). 남은 것: 사장님이 실제 영수증으로 폰 시험.
   - 12/24 16:47 사장님 PC에서 예시 영수증 인식 성공(폰·실제 영수증은 아직).
3. 1/14 전에 유튜브 수치 30일 갱신 기능. 우리 개인정보처리방침 페이지도 필요.
4. 수집 고치기: 주재료가 빠진 레시피(라면에 면 없음 등), collect.py 의 '처음 점수'는 화면에서 안 씀(유튜브 정책) → 수집에서도 정리.
5. 메뉴 목록 늘리기(하루 45개).

## 수집
- recipe/collect.py (유튜브 검색 → 설명란 → 제미나이 재료·순서, '~한다.'), recipe.yml 매일 17:20. recipe/data/<요리>.json, recipe/status.md, 메뉴 recipe/menus.txt. 원문 설명·댓글 저장 안 함.
- 전용 키 RECIPE_YOUTUBE_KEY·RECIPE_GEMINI_KEY (뚜둥 키와 섞지 말 것). 제미나이 영상 보기는 하루 한도까지(VIDEO_MIN 100분).
- 유명인 검색 추가(12/20)로 요리당 약 216점, MAX_MENUS 45. 옛 364개 요리엔 유명인 레시피 없음. 화면의 '셰프' 표시는 본인 채널 이름일 때만(site_build.py CHEF).

## 정한 것
- 점수를 만들어 매기지 않는다(유튜브 API 정책). 랭킹은 유튜브 수치 그대로.
- 이름: 끼니픽은 임시(KIPRIS 같은 이름 없음 12/23, '한끼픽'과 비슷 여부는 미확인). 한끼픽은 식품회사 상표 출원(4020260191810), 레시픽은 소프트웨어 분류 출원 있음(4020250055959) → 둘 다 안 씀. 도메인·로고·출원은 이름 확정 뒤.
- 아이디어: 요리 모드 기다리는 동안 뚜둥 카드(지금은 링크만).
