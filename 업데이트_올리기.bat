@echo off
chcp 65001 >nul
cd /d "%~dp0"
if not exist .github\workflows mkdir .github\workflows
copy /y workflow\lawyer.yml .github\workflows\lawyer.yml >nul
git pull -q --rebase
git add -A
git commit -q -m "업데이트" 2>nul
git push -q && echo 올렸어요. || echo 올리지 못했어요.
pause
