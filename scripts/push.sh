#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."

MSG="${1:-更新代码 $(date '+%Y-%m-%d %H:%M:%S')}"

git add -A
if git diff --cached --quiet; then
  echo "没有需要提交的改动"
else
  echo "准备提交：$MSG"
  git commit -m "$MSG"
fi

echo "正在同步远端 main..."
git pull --rebase origin main

echo "正在推送到 GitHub main..."
git push origin main
echo "完成：$(git log --oneline -1)"
