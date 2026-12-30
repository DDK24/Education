- 地址：`git@github.com:DDK24/Education.git`
- 分支：`main`
- 已配置`.gitignore` ，以下内容不会提交：
  - `server/.env` （密钥）
  - `server/data/` （数据库、上传文件、录音、日志、缓存）
  - `web/node_modules/` 、`server/static/` 、`__pycache__/` 等
以后一键提交并推送

在终端执行：
cd /home/ubuntu/data/education
./scripts/push.sh "你的提交说明"

不写说明也可以：
./scripts/push.sh
脚本会自动执行`git add -A` 、提交（无改动时跳过）并推送到`origin main` ，脚本位置：push.sh。

手动 Git 命令（备用）
cd /home/ubuntu/data/education
git add -A
git commit -m "修改说明"
git push origin main