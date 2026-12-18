# 나의 법률 대리인 (yscomlaw)

질문하면 GitHub Actions가 판례를 찾아 답을 달아 주는 개인 법률 대시보드예요.

## 구조
1. 대시보드(index.html, GitHub Pages)나 GitHub 앱에서 **이슈**로 질문을 올려요.
2. `.github/workflows/lawyer.yml`(원본은 `workflow/lawyer.yml`, 설정 bat이 복사) 이 실행돼요. 저장소 주인이 쓴 글에만 반응해요.
3. `lawyer_bot/answer.py` 가 국가법령정보센터에서 판례를 찾고(LAW_OC 비밀값이 있을 때), GitHub Models(기본 `openai/gpt-4.1`)로 답을 써요.
4. 답은 이슈 댓글로 달리고(GitHub 앱 알림), `data/qa.json` 에 쌓여 대시보드의 상담 기록에 보여요.
5. 같은 이슈에 댓글을 달면 앞 대화를 이어서 답해요. 제목에 `[내 사건]` 을 넣으면 `lawyer_bot/my_case.md` 를 함께 참고해요.

## 처음 한 번
- `처음_설정.bat` 실행 (gh 로그인 필요) → yunsub2002/yscomlaw 저장소에 올라가요
- 대시보드: https://yunsub2002.github.io/yscomlaw/
- (선택) 국가법령정보센터 OPEN API(open.law.go.kr) 신청 후 OC 값 입력
- (선택) 저장소 Settings → Secrets and variables → Actions → Variables 에 `LAW_MODEL` 로 다른 모델 지정

## 주의
- 공개 저장소라 질문과 답은 누구나 볼 수 있어요. 실명·동호수·연락처는 쓰지 마세요.
- GitHub Models 무료 사용량에는 하루 한도가 있어요.
- 법률 정보이며 변호사 자문이 아니에요. 소송·고소·합의 전에는 변호사 또는 대한법률구조공단(132)에 확인하세요.
