# 자동화 기반 (글 게시·토큰·통계·알림)

지난 기록: projects/history/auto.md.

- post.yml 15분마다: post_queue.py(본계정·부계정 글), autoreply.py, follower_log.py, office/status.py, 뚜둥 trend_live 깨우기, 뚜둥 SNS(ON 일 때). 마지막 단계가 다음 칸까지 자고 자기를 다시 부르는 이어달리기. 끊기면 Actions 에서 post.yml Run workflow 한 번.
- concurrency: post-queue 그룹엔 post.yml 만. 다른 작업(insights·market·token·weekly 등)은 각자 그룹(같이 넣으면 서로 취소됨, 12/16 사고).
- 자동 게시 파일 고치면 다음 실행 성공 꼭 확인(12/11 같은 글 15분마다 반복 게시 사고).
- push 는 pull --rebase -X theirs 재시도.
- 글이 안 올라가면 ntfy 폰 알림(3시간에 한 번). ntfy 주소 비공개.
- 3시간 넘게 밀린 글은 건너뜀 → 날짜 다시 잡기.
- 토큰 연장 token.yml. 비번 바꾸면 쓰레드 토큰 무효 → 새로 받아 Secrets.

## 어디에 뭐가 있나
- 글 예약: posts/queue/YYYYMMDD-HHMM_종류_이름.txt
  - 첫 줄 `사진:` `주제:` 는 설정. `---` 아래는 이어 쓰기.
  - `{링크:이름}` 을 쓰면 이미 올린 글(파일 이름에 _이름)의 주소로 바뀐다.
  - 사진·영상 여러 장(캐러셀)이면 쓰레드가 가로 긴 이미지 옆을 잘라버림(12/1 사무실 글). 가로 사진은 tools/pad45.py 로 4:5 판에 얹어서 쓰고, 영상도 세로·정사각으로.
  - 올린 글은 posts/done, 기록은 posts/posted_log.txt. 보류는 posts/hold.
- 15분마다 도는 것(.github/workflows/post.yml): post_queue.py, autoreply.py, kit_reply.py, follower_log.py, office/status.py
- 통계: stats/ (followers.csv, posts.csv 등)
- AI 사무실 페이지: docs/office/ (11/29 아이소메트릭으로 새로 그림: 평면 좌표는 그대로, iso()로 기울여 그림. buildWorld()가 방·가구, drawDesks()가 책상. 방별 색·캐릭터 외곽선·알약 이름표. 같은 날 추가: 위쪽 미션 현황판·팔로워 그래프·늘면 박수, 직원 레벨·이달의 직원(office/status.py가 일한 기록 개수로 계산), 밤 10시 모드. 미리보기 주소 뒤에 ?night ?clap ?lvup)
- AI 사무실 키트: kit/template, 공개 템플릿 저장소 tenpm-lab/ai-office-kit
- 키트 신청 자동 답글: kit_reply.py. kit/open_post.txt(신청 글 주소), kit/beta_link.txt(1차 링크), kit/beta2_link.txt(2차 링크)를 채우면 링크를 나눠준다.
- 노션: 허브 "tenpm.lab 가이드북" 4257e8b54dba80fe8208d10dc2c42b55, 가이드 "나만의 AI 사무실 만들기" 4257e8b54dba816a98ccc7d7399dc896
- 가이드 이미지: guide-img/office/v2/ (노션은 raw.githubusercontent.com 주소로 불러옴)
- 캡처 꾸미기·영상 녹화 스크립트: tools/
- 전자책·가이드 PDF 서식: tools/ebook (12/7 사장님 "포맷을 하나 따놓으면"). `# 03 · 제목`으로 장 번호 지정, `numbering: title`, `img_h:` 옵션. 원고는 마크다운, 쓰는 법은 tools/ebook/README.md. 유료 원고는 저장소 밖(크몽 키트 가이드 원고는 작업 폴더 kitpdf/guide.md).
- 예약 작업: 평일 16:47 작업, 일요일 작업이 따로 돈다 (지시문은 예약 작업 설정에 있음)

