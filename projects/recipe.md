# 한끼픽 (레시피 사이트) — 냉장고 재료 → 만들 수 있는 요리 → 레시피 비교·평점

뚜둥과 별개. 데이터부터 쌓는 중. 지난 기록: projects/history/recipe.md.

- 수집: recipe/collect.py (유튜브 검색 → 설명란 → 제미나이로 재료·순서, 명료체 '~한다.'), recipe.yml 매일 17:20 하루 70개. recipe/data/<요리>.json, recipe/status.md.
- 메뉴 목록 recipe/menus.txt 365개(→1,000까지 늘릴 것). 원문 설명·댓글 저장 안 함. 유튜브 수치는 30일 안에 갱신 필요(나중에).
- 전용 키 RECIPE_YOUTUBE_KEY·RECIPE_GEMINI_KEY(뚜둥 키와 섞지 말 것).
- 시험판 앱: recipe/app/template.html + build.py → 비공개 아티팩트 slug 35f78f26-6922-499d-8b0c-aeda0f3b0eef. 시안 https://claude.ai/artifact/WYQ9CwEgFfJ1Bdn2ZJX2Js
- 이름 후보 한끼픽(hankkipick.com·.kr 비어 있음 12/15, 상표 확인 전). 공개는 데이터 쌓인 뒤.
- 아이디어: 요리 모드(화면 안 꺼짐·단계별 타이머 + 기다리는 동안 뚜둥 카드).
- 12/18 유튜브 한도 점검: 하루 70개(약 7,770점)는 22% 남아 MAX_MENUS 85개(약 9,435점)로 올림. 뚜둥 키(YOUTUBE_KEY)와 레시피 키(RECIPE_YOUTUBE_KEY)는 따로라 서로 안 뺏음.
- 12/18 제미나이 영상 순서 채우기: 고정 40개 → 하루 한도(429)까지(VIDEO_MAX 400, VIDEO_MIN 100분), 503은 20·40·60초 쉬고 다시 + 다른 모델 1번, 작업 시간 제한 200분.
