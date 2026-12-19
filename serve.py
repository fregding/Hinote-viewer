"""本地预览服务：让浏览器能同时读到查看器和任意位置的 .hinote 文件。

浏览器禁止 file:// 页面读取本地文件，所以双击 .hinote 直接预览需要一个小型本地 HTTP 服务。

用法：
    python serve.py                  只打开查看器（之后把 .hinote 拖进页面）
    python serve.py 笔记.hinote       启动后直接显示该笔记
"""

import http.server
import os
import socket
import sys
import urllib.parse
import webbrowser

ROOT = os.path.dirname(os.path.abspath(__file__))
BASE_PORT = 8731


class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=ROOT, **kwargs)

    def do_GET(self):
        split = urllib.parse.urlsplit(self.path)
        if split.path == "/__file":
            path = urllib.parse.parse_qs(split.query).get("path", [""])[0]
            if not path or not os.path.isfile(path):
                self.send_error(404, "note not found")
                return
            with open(path, "rb") as fp:
                data = fp.read()
            self.send_response(200)
            self.send_header("Content-Type", "application/octet-stream")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return
        super().do_GET()

    def end_headers(self):
        # 调试期间必须禁用缓存：否则浏览器会一直用旧的 hinoter.js，看不到任何修复。
        self.send_header("Cache-Control", "no-store, max-age=0")
        super().end_headers()

    def log_message(self, *args):
        pass


def bind(host):
    for port in range(BASE_PORT, BASE_PORT + 20):
        try:
            return http.server.ThreadingHTTPServer((host, port), Handler), port
        except OSError:
            continue
    raise SystemExit("找不到可用端口")


def main():
    note = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else ""
    httpd, port = bind("127.0.0.1")
    url = "http://127.0.0.1:%d/index.html" % port
    if note:
        url += "?file=%s&name=%s" % (
            urllib.parse.quote("/__file?path=" + note, safe=""),
            urllib.parse.quote(os.path.basename(note), safe=""),
        )
    print("预览地址：%s" % url)
    print("关闭本窗口即停止服务。")
    if not os.environ.get("HINOTE_NO_BROWSER"):
        try:
            webbrowser.open(url)
        except Exception:
            pass
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
