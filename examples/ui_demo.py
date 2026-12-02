"""界面:起一个服务,用浏览器看它。

跑法::

    uv run python examples/ui_demo.py

脚本**起一个真的服务** ✓✓——**用 ``uvicorn`` 起在 127.0.0.1:8123** ✓✓——
**然后把地址打出来** ✓✓。**浏览器打开就能用** ✓✓。

**它演示什么** ✓✓：**界面是 API 的第一个真客户端** ✓✓——**它一用就露馅**
✗✗。**下面这四个端点原本都不存在** ✗✗，**就是被界面逼出来的** ✓✓：

- ``GET /learners/{id}/goals`` ✓✓——**不然界面只能一个一个猜目标 id** ✗✗；
- ``GET /goals/{id}/diagnoses`` ✓✓——**诊断是活动，不止一份** ✓✓；
- ``GET /goals/{id}/exercises`` ✓✓——**不然界面不知道有哪些题** ✗✗；
- ``GET /progress?learner_id=&course_id=`` ✓✓——**不然进度页没数据** ✗✗。

**脚本不联网** ✓✓——**它只在本机起一个服务** ✓✓ ✓✓。
"""

from __future__ import annotations

import contextlib
import threading
import time
import webbrowser

import uvicorn

from agent_learning_coach.api.app import create_app

HOST = "127.0.0.1"
"""**只听本机** ✓✓——**不对外开** ✓✓ ✓✓。"""

PORT = 8123
"""**端口** ✓✓——**跟 Day 59 的验证用的是同一个** ✓✓ ✓✓。"""


def main() -> None:
    """起服务并打开浏览器 ✓✓。"""
    app = create_app()
    config = uvicorn.Config(app, host=HOST, port=PORT, log_level="warning")
    server = uvicorn.Server(config)

    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()

    # 等服务起来再开浏览器。
    for _ in range(50):
        if server.started:
            break
        time.sleep(0.1)

    url = f"http://{HOST}:{PORT}/ui/index.html"
    print(f"界面在 {url}")
    print("四个页面：")
    print("  学习目标  /ui/index.html")
    print("  诊断      /ui/diagnosis.html")
    print("  学习计划  /ui/plan.html")
    print("  学习进度  /ui/progress.html")
    print("接口文档在 /docs，OpenAPI 在 /openapi.json")
    print("按 Ctrl-C 停掉。")

    # 打不开浏览器不影响服务——**这台机器上可能没有浏览器** ✓✓。
    with contextlib.suppress(Exception):
        webbrowser.open(url)

    try:
        while thread.is_alive():
            thread.join(0.5)
    except KeyboardInterrupt:
        print("\n停掉。")
        server.should_exit = True


if __name__ == "__main__":
    main()
