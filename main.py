"""
游戏角色美术创作 Agent 工作台（独立零端口桌面 EXE 版）
使用 pywebview + Edge WebView2 内核 + HTML 内存直注 + js_api 原生桥接 -> 0 TCP 端口占用。
"""

import sys
import webview

from core.bridge import GameArtBridge
from core.config import UI_DIR


def load_inline_html() -> str:
    """Inline styles.css and app.js into index.html so pywebview opens ZERO localhost HTTP ports."""
    html_text = (UI_DIR / "index.html").read_text(encoding="utf-8")
    css_text = (UI_DIR / "styles.css").read_text(encoding="utf-8")
    js_text = (UI_DIR / "app.js").read_text(encoding="utf-8")

    html_text = html_text.replace(
        '<link rel="stylesheet" href="styles.css" />',
        f"<style>\n{css_text}\n</style>",
    )
    html_text = html_text.replace(
        '<script src="app.js"></script>',
        f"<script>\n{js_text}\n</script>",
    )
    return html_text


def main():
    bridge = GameArtBridge()
    html_payload = load_inline_html()

    # Passing html= directly without http_server=True uses WebView2 NavigateToString -> 0 TCP ports!
    win = webview.create_window(
        title="游戏角色美术创作 Agent 工作台 · 2.5D 八方位 & 序列帧工坊（零端口版）",
        html=html_payload,
        js_api=bridge,
        width=1500,
        height=930,
        min_size=(1160, 740),
        background_color="#090d16",
        text_select=True,
    )
    bridge.attach_window(win)
    debug_flag = "--debug" in sys.argv
    webview.start(gui="edgechromium", debug=debug_flag)


if __name__ == "__main__":
    main()
