@echo off
chcp 65001 >nul
setlocal EnableExtensions
title 법률 대리인 - yscomlaw 에 자동 답변 올리기
cd /d "%~dp0"
set REPO=yunsub2002/yscomlaw
gh auth status >nul 2>&1
if errorlevel 1 (
  echo gh 로그인이 필요해요. gh auth login 을 먼저 실행해 주세요.
  pause
  exit /b 1
)
gh auth setup-git >nul 2>&1
if not exist .github\workflows mkdir .github\workflows
copy /y workflow\lawyer.yml .github\workflows\lawyer.yml >nul
if not exist .git git init -q -b main
git remote remove origin >nul 2>&1
git remote add origin https://github.com/%REPO%.git
git fetch -q origin main
git reset -q --soft origin/main
git add -A
git commit -q -m "법률 대리인: GitHub Actions 자동 답변 추가"
git push -u origin main
if errorlevel 1 (
  echo 올리지 못했어요. 이 창을 캡처해서 Claude 에게 보내 주세요.
  pause
  exit /b 1
)
echo.
echo [선택] 국가법령정보센터 OPEN API 의 OC 값(가입 이메일 @ 앞부분)이 있으면 입력하세요.
echo 넣으면 실제 판례 원문을 찾아서 답해요. 없으면 그냥 엔터.
set /p OC=OC: 
if not "%OC%"=="" gh secret set LAW_OC --repo %REPO% --body "%OC%"
echo.
echo 완료! 1~2분 뒤 대시보드: https://yunsub2002.github.io/yscomlaw/
echo 첫 질문을 올리고 https://github.com/%REPO%/actions 에서 실행되는지 확인하세요.
start "" "https://yunsub2002.github.io/yscomlaw/"
pause
