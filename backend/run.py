"""开发服务器启动脚本。

可直接用绝对路径执行（无需先切换工作目录）：

    .venv\\Scripts\\python.exe run.py

脚本会把自身所在目录加入 sys.path，保证 app 包可导入。
"""
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

import uvicorn  # noqa: E402

if __name__ == "__main__":
    uvicorn.run("app.main:app", host="127.0.0.1", port=8000, reload=True)
