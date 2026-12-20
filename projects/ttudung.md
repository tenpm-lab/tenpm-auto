# 뚜둥 (ttudung.com) — 무료 실검·요즘 말 사이트

지금 가장 힘주는 프로젝트. 첫 화면은 유튜브 쇼츠처럼 넘기는 영상. 돈은 사람 모인 뒤 애드센스·제휴.
지난 결정·버그 이야기 전부: projects/history/ttudung.md (필요할 때만 grep).

## 구조
- 파일: tenpm-auto/docs/trend/ (index.html 한 파일 + data.json 말 사전 + live.json 실검 + rel.json 말별 영상 + feed.json 쇼츠용 + w/·s/·log/·year/ 페이지)
- 배포: 공개 저장소 tenpm-lab/ttudung 의 deploy.yml 이 4분마다 이어달리기로 tenpm-auto/docs/trend 를 Pages 에 올림. 이 세션은 ttudung 에 push 못 함(고칠 땐 크롬 깃허브 웹 편집).
- 고친 뒤 '반영됐다'고 말하기 전에 `gh run list -R tenpm-lab/ttudung` 성공 확인. 폰은 ttudung.com/?v=숫자 로 열면 새로 받음.
- 로봇(Claude 토큰 0): trend_live.yml 15분마다(post.yml 이 깨움) = trend_live.py 실검 + 제미나이 설명(Secrets GEMINI_KEYS) + trend_yt.py live 영상 + 07·19시 trend_words.py 새 말 찾기 + 매시 tools/gc_stats.py 방문자.
- 유튜브 하루 한도 장부 docs/trend/ytq.json (CAP 9,000, 한국 17시 초기화). 키는 Secrets YOUTUBE_KEY 하나만.
- 방문자: GoatCounter(ttudung) → stats/ttudung/report.md (못 찾은 검색어 칸도). 애드센스 ca-pub-2551767470418669 가입·연결 완료, 지급 정보 입력 → 승인 대기.
- 의견·제보·반응·아는말: Apps Script "뚜둥 사이트 연결 (사용 중)" → 구글 시트 + 디스코드 알림. 고칠 땐 배포 관리 → 연필 → 새 버전(새 배포 금지). 코드 tools/trend_sheet.gs.
- 도메인 ttudung.com 가비아(2027-12 연장).

## 화면 (index.html)
- 탭(12/17 바꿈): 최신(sf, 첫 화면, 옛 쇼츠) · 실검(#t=live) · 랭킹(#t=rank, 옛 이게 뭔 말+이게 뭔데 합침, SET='rank') · 결산. 옛 #t=word·#t=dict 주소도 열리고 탭은 랭킹에 불 들어옴. 기본은 순위 쇼츠(buildRank, TOP 50), '📋 목록'으로 글자 목록.
- 분류(12/17, 최신·랭킹 같이 씀, LBL·CATSET.rank): 전체·유행어·밈·키워드(옛 트렌드 용어)·챌린지(옛 SNS·챌린지)·먹거리·핫플(옛 장소)·볼거리·템(옛 물건). data.json cat 값은 그대로(말·키워드·온라인·먹거리·장소·볼거리·물건), 화면 이름만 바꿈.
- 디자인(12/17 D 시안 https://claude.ai/artifact/7W8cyiJYZGWNRBJoGb9iph): 위 칸 로고 '뚜'+노란 점, '뚜둥'+슬로건, 폰에선 글자 탭+분홍 밑줄(모든 탭), 회색 알약 분류, 오른쪽 버튼 흰 선 SVG(IC.on/off/share/no)+반투명 원, '요즘 대세' 분홍 테두리, '이게 뭔 뜻?' 분홍(#D92B57). 이모지 버튼 다시 넣지 말 것.
- 기준: 입으로 따라 말하면 '이게 뭔 말', 먹고·가고·사고·보고·따라 하면 '이게 뭔데'.
- 쇼츠 플레이어: 유튜브 iframe 하나(SFP)를 계속 쓰고 loadVideoById 로 바꿈(그래야 소리가 이어짐). sfWatch 가 멈춤 감지(사파리 3초·그 외 1.5초) → 재생 다시. 소리 문(sfGate)은 아이폰에서 스크롤이 막혀서 꺼둠 — 다시 켜지 말 것.
- 12/18 오후: 폰 탭 줄 오른쪽 .lsb 한 자리 토글 — 쇼츠 화면 '목록' / 랭킹 목록 화면 '쇼츠로 보기'(노란 알약, #toSf는 폰에서 숨김, goTab 감싸서 갱신). 요즘력 테스트 카드 랭킹 쇼츠에도.
- 12/18 목록 버튼은 폰에선 탭 줄 오른쪽 .lsb(최신·랭킹에서만, 분류 줄 .ls는 폰에서 숨김, PC는 왼쪽 목록 그대로). 홈 화면 추가 안내에 아이폰 구글 앱(GSA) 따로 — 브라우저 이름은 제목 대신 위 작은 글씨.
- 12/18: 최신에도 '목록'(sfList2 시트, sfGo로 이동, 분류 줄 오른쪽 끝 고정 LSB), 최신 쇼츠 6개째 뒤·14개마다 노란 요즘력 테스트 카드(SFQZ, dailyQuiz/quiz), '한 번 누르면 소리 나요' 1.6초 뒤 사라짐(.mu.gone).
- 글씨 잘 보이게(12/17, 피드백 "글자가 눈에 안들어온대"): 쇼츠 제목 칸(.sv .hd)에 어두운 반투명 띠+흐림, 채널 글씨 13.5px, 노란 줄 17px, 버튼·칩 글씨 키움. 다른 탭(실검·랭킹·결산) 글씨는 아직 그대로.
- 홈 화면 추가(12/17): 폰 위 칸 오른쪽 #appb '홈 화면 추가' 버튼(사장님 "앱이 아니니까 앱설치 표현은 틀려" → '앱' 말 쓰지 않기) + 영상 6개째 한 번 #appnag 안내(localStorage ttd_appnag). addHome(from): 안드로이드 크롬은 설치 창, 그 외 브라우저별 안내 — 아이폰 사파리 iOS 26(Version/26+)은 주소창 왼쪽 ≡ → 공유 → 홈 화면에 추가 → 웹 앱으로 열기 켜고 추가, 옛 사파리는 아래 공유, 아이폰 크롬은 주소창 오른쪽 공유, 삼성·안드 크롬·인앱 따로. **사장님 아이폰 실제 확인 부탁함(결과 아직)**. 셈 app-install/top|nag|quiz.
- 옆으로 밀기(12/17): 쇼츠(#feed)를 왼쪽으로 밀면 다음 분류, 오른쪽으로 밀면 이전 분류(#sfc 버튼을 대신 눌러줌, 최신·랭킹 둘 다). 가운데 #sfsw 표시. 뜻 패널 열렸을 땐 안 함.
- 카톡 안 브라우저면 kakaotalk://web/openExternal 로 바깥 브라우저로 넘김.
- 폰(560px 이하): 영상 칸 가로 꽉, 위 칸 납작(회색 알약 탭·분홍 밑줄 분류).
- 영상 기준 = 세로 영상(is_tall: embed 비율 o=v). 2초 넘게 본 영상은 ddeum_sfseen 에 남겨 뒤로 미룸.
- 슬로건 "요즘 뭐 뜸? 넘겨보면 앎" (title·og·manifest·trend_build TAG). og 그림 og/site2.jpg.
- 지켜야 할 것: 목록은 map(it=>rowHTML(it)) (map(rowHTML) 금지), .th·.ex·.lv·.more 이름 겹침 주의, 숫자 강조·꼬리표 꾸밈 다시 넣지 말 것, 같은 모양 색 상자 줄줄이 금지, 노란 칸 이름 '요즘력 테스트' 유지.

## 데이터 규칙 (data.json)
- 필드: id·name·cat·status(hot/rising/steady/fading)·since·one·body·why·org·example·src·seen·added·word/hot/ch·until·aka·amb.
- 출처 1곳 이상(가능하면 2곳), 내 말로, 지어낸 숫자 금지. 지난 유행은 지우지 말고 fading. 다시 화제면 seen 만 오늘로.
- 저절로 식음: until 지남·seen 60일 넘음 → 지난 유행, hot 인데 seen 21일 넘음 → 떠오르는 중.
- 흔한 낱말과 겹치는 말(산사·푸른길 등)은 amb:1 → 영상 고를 때 설명 낱말도 같이 있어야 맞음.
- 사건·참사·사망·정치 갈등 말은 넣지 않음. 별거 아닌 일회성 언급(우영우 등)도 안 넣음.
- 제보: 로봇 trend_words.py 가 하루 2번 직접 읽어 뉴스·유튜브 근거 있으면 바로 넣음(처리한 말 candidates.json tips_done). Claude 작업 공간에선 제보 주소가 안 열림(막힘) — 열려고 하지 말 것. 사람 이름도 밈·화제 영상이면 '이름 (무슨 밈)' 꼴로.
- 정기 작업 '뚜둥 트렌드 업데이트'(월·목)가 candidates.json·auto:1·못 찾은 검색어 확인 + 새 말 검색.

## 뚜둥 SNS (예열)
- 쓰레드 @ttudung.official·인스타 — 토큰 THREADS_TOKEN_TTUDUNG·INSTAGRAM_TOKEN_TTUDUNG. 자동 글(ttudung_gen.py·ig_post.py)은 posts/ttudung/ON 있을 때만 — 기획 문(손글 3개+댓글 달린 글 1개) 통과 전엔 켜지 말 것. 기획 문서 https://claude.ai/artifact/VXATUweJPF8W5aaQffnWxD
- 팔로우는 Claude가 자동으로 하지 말 것(12/14 18곳 연달아 팔로우 → 24시간 잠김). 뚜둥 쓰레드는 SMS 과다로 잠긴 적 있음.

## 남은 것·아이디어
- PC 화면(12/17 반영): 1024px 이상 최신 탭만 3단 — 왼쪽 세로 분류+요즘력 테스트(#sfq), 가운데 쇼츠 그림자 카드+위아래 버튼(#sfnav), 오른쪽 '이게 뭔 뜻?' 펼침+지금 실검 TOP5(#sfside, sfPlay 감싸서 영상 바뀔 때 다시 그림), 위 칸에 검색창. PC는 유튜브 영상 1.2배로 키워 가장자리(유튜브 제목·좋아요) 잘라냄. 시안: D 시안 캔버스 'PC · 3단'. 실검·랭킹·결산 탭의 PC 모양은 아직 옛날 그대로(820px) — 다음에 맞출 것. 사장님 "좀더 이쁘게 꾸미면" → 더 다듬기 남음.
- 12/17 쇼츠 디자인 다듬기 ②③ 반영 끝. 남은 것: ① 파비콘·홈 화면 아이콘·og 그림도 새 '뚜' 로고로 교체 → 서치콘솔 색인 요청.
- 순위 TOP 50 세로 영상 채우기(trend_yt related 가 TOP 안 빈 말 먼저, 진행 중).
- 로고 시안 → 아이콘 교체 → 서치콘솔 색인 요청(급하지 않음). 네이버 서치어드바이저 RSS 제출됨.
- 아이디어: 하루 판(아침판·저녁판), '끝물' 단계, 말의 뿌리(어원 이야기, 나중에), 오답 노트.

## 뚜둥 예열 링크 ("뭐할까?" 때)
  - 뚜둥 예열 링크도 같이 (12/14 사장님 "앞으로 뭐할까 할때 저거도 너가 링크 줘. 좋아요 댓글 할.."): 크롬(뚜둥 계정)으로 밈·신조어·트렌드 글 중 하루 안팎·반응 많은 것 3개 링크 + 짧은 댓글 초안(그 글 말투). 좋아요·댓글은 사장님 손으로. 뚜둥 홍보 댓글(12/14 사장님 "신조어 글에 댓글로 뚜둥 홍보해도 거부감 없을거 같은데"): 신조어·밈 글이면 3개 중 1개 정도만, 글이 묻는 것에 답이 될 때만 '프로필에 있어' + 필요하면 사이트 캡처 사진. 링크 직접은 상대가 되물을 때만(첫 글 12/17 뒤엔 조금 늘려도 됨). 뚜둥이 팔로우한 곳: 쓰레드 11(mim_mim_kr·for_you_tip·writer_aoi·bupilkim·mimi_zip58·alkong._.i·sikhu.zzal·dyno.kr·goojeon.insight·j_eunchoi·oldphotokorea), 인스타 7(mim_mim_kr·for_you_tip·dyno.kr·goojeon.insight·sikhu.zzal·oldphotokorea·writer_aoi). 새 계정이라 하루 10곳 안팎만 더 팔로우 — 단, 12/14 Claude가 크롬으로 18곳 연달아 팔로우한 직후 쓰레드가 '로봇 아님'·폰 인증을 걸었고 문자가 안 와 24시간 잠김 → 팔로우는 Claude가 자동으로 하지 말고 사장님 손으로만.
- 12/19 뚜둥 쓰레드 ttudung.official 영구 비활성화(12/17자, 재검토 불가). 새로 만들지 않기로 제안 — 메타 규정상 막힌 뒤 새 계정은 또 막히기 쉽고 같은 폰·번호면 본계정 위험. 인스타 @ttudung.official 상태 확인 필요.
- 12/19 본계정 쓰레드·뚜둥 인스타 둘 다 정상 확인. 뚜둥 홍보 = 인스타 @ttudung.official + 본계정 댓글. 뚜둥 인스타로 쓰레드 다시 열지 않기.

- 12/20 홈 화면 추가 안내: 쓰레드 앱 안(UA Barcelona)에서 누르면 사파리 안내가 떠서 헷갈림 → 앱 안 브라우저는 앱 이름별로(쓰레드·인스타·페이스북·네이버·카카오톡·다음·라인) '··· → 외부 브라우저에서 열기 → Safari/크롬에서 홈 화면 추가 다시' 3단계로 나눔.
- 12/20 사장님 "좀 불친절해.. 사파리 넘어가진다음 어떻게 할지가 스킵됐잖아" → 앱 안 안내를 5단계로: ··· → 외부 브라우저에서 열기 → (Safari에서) 공유 → 홈 화면에 추가 → 추가. iOS 26(UA 'OS 26_')은 주소창 왼쪽 메뉴 버튼 방식, 안드로이드는 크롬 ⋮ 메뉴.
