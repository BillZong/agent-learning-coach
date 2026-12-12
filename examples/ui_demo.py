"""界面:起一个服务,自己先走一遍。

跑法::

    uv run python examples/ui_demo.py            # 起服务,自检一遍,跑 5 秒后停
    uv run python examples/ui_demo.py --forever  # 一直跑,浏览器打开就能用
    uv run python examples/ui_demo.py --seconds 60

**为什么要自己会停** ✓✓——**示例脚本会被 CI 逐个跑一遍** ✓✓，
**一个停不下来的脚本会把 CI 挂住** ✗✗ ✓✓。**默认跑一小会儿** ✓✓，
**想一直用就加 ``--forever``** ✓✓ ✓✓。

**它演示什么** ✓✓：**界面是 API 的第一个真客户端** ✓✓——**它一用就露馅**
✗✗。**下面这五个端点原本都不存在** ✗✗，**就是被界面逼出来的** ✓✓：

- ``GET /learners/{id}/goals`` ✓✓——**不然界面只能一个一个猜目标 id** ✗✗；
- ``GET /goals/{id}/diagnoses`` ✓✓——**诊断是活动，不止一份** ✓✓；
- ``GET /goals/{id}/exercises`` ✓✓——**不然界面不知道有哪些题** ✗✗；
- ``GET /progress?learner_id=&course_id=`` ✓✓——**不然进度页没数据** ✗✗；
- ``POST /goals/{id}/exercises`` ✓✓——**没有地方登记诊断题** ✗✗。

**脚本不联网** ✓✓——**它只在本机起一个服务** ✓✓ ✓✓。
"""

from __future__ import annotations

import argparse
import threading
import time

import httpx
import uvicorn

from agent_learning_coach.api.app import create_app

HOST = "127.0.0.1"
"""**只听本机** ✓✓——**不对外开** ✓✓ ✓✓。"""

PORT = 8123
"""**端口** ✓✓——**跟 Day 59 的验证用的是同一个** ✓✓ ✓✓。"""

PAGES = (
    "index.html",
    "diagnosis.html",
    "plan.html",
    "progress.html",
    "session.html",
    "dashboard.html",
)
"""**六个页面** ✓✓——**首页学习台 + 诊断 + 计划 + 进度 + 会话 + 看板** ✓✓ ✓✓。"""

DEFAULT_SECONDS = 5.0
"""**默认跑多久** ✓✓——**短到不占 CI 的时间** ✓✓，**长到够服务起来** ✓✓ ✓✓。"""


def _parse_args() -> argparse.Namespace:
    """**读命令行** ✓✓。

    Returns:
        参数 ✓✓。
    """
    parser = argparse.ArgumentParser(description="起一个界面服务并自检一遍")
    parser.add_argument(
        "--seconds",
        type=float,
        default=DEFAULT_SECONDS,
        help="跑多少秒后停（默认 5）",
    )
    parser.add_argument(
        "--forever",
        action="store_true",
        help="一直跑到 Ctrl-C",
    )
    return parser.parse_args()


def main() -> None:
    """**起服务、自检、然后按命令停下** ✓✓。"""
    args = _parse_args()
    seconds = 0.0 if args.forever else args.seconds

    app = create_app()
    config = uvicorn.Config(app, host=HOST, port=PORT, log_level="warning")
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()

    for _ in range(100):
        if server.started:
            break
        time.sleep(0.1)

    base = f"http://{HOST}:{PORT}"
    print(f"界面在 {base}/ui/index.html")
    print("六个页面：")
    for page in PAGES:
        print(f"  {page}")

    # 自己先走一遍——**页面发不出来就没法用** ✓✓。
    with httpx.Client(base_url=base, timeout=10.0) as client:
        for path in ("/health", *(f"/ui/{page}" for page in PAGES)):
            response = client.get(path)
            print(f"  {path} -> {response.status_code}")
            assert response.status_code == 200, path

    if seconds:
        print(f"\n服务还跑 {seconds:.0f} 秒——浏览器打开就能用。")
        time.sleep(seconds)
        print("停了。再看就重新跑一次。")
    else:
        print("\n按 Ctrl-C 停掉。")
        try:
            while thread.is_alive():
                thread.join(0.5)
        except KeyboardInterrupt:
            print("\n停掉。")
            server.should_exit = True


if __name__ == "__main__":
    main()
