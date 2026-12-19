# -*- coding: utf-8 -*-
# Copyright (c) 2026 本地题目内容编辑器 作者
# SPDX-License-Identifier: MIT  （详见同目录 LICENSE 文件）
"""
本地题目内容编辑器 - 后端服务
=============================
仅监听 127.0.0.1（本地回环），不对外联网、不含任何防火墙功能。
用途：编辑本地已完成作业的题目文本与音频，修改前自动备份并记住原文。
通用性：自动定位当前用户的 ETS 数据目录，端口自适应，数据目录可写回退。
"""
import os
import sys
import re
import json
import base64
import shutil
import datetime
import webbrowser
import threading
import socket
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

# ---------------- 路径与常量 ----------------
# 兼容源码运行与 PyInstaller 打包：exe 状态用 exe 所在目录
if getattr(sys, "frozen", False):
    APP_DIR = os.path.dirname(sys.executable)
    BUNDLE_DIR = getattr(sys, "_MEIPASS", APP_DIR)
else:
    APP_DIR = os.path.dirname(os.path.abspath(__file__))
    BUNDLE_DIR = APP_DIR
# 优先用 exe/脚本旁的 web（便于用户自定义），找不到再用打包内嵌的
WEB_DIR = os.path.join(APP_DIR, "web")
if not os.path.isfile(os.path.join(WEB_DIR, "index.html")):
    WEB_DIR = os.path.join(BUNDLE_DIR, "web")


def _writable_dir(path):
    try:
        os.makedirs(path, exist_ok=True)
        t = os.path.join(path, ".write_test")
        with open(t, "w") as f:
            f.write("1")
        os.remove(t)
        return True
    except Exception:
        return False


# 数据目录：优先软件目录（便携绿色），不可写时回退到用户目录
if _writable_dir(os.path.join(APP_DIR, "data")):
    DATA_DIR = os.path.join(APP_DIR, "data")
else:
    _base = os.environ.get("APPDATA") or os.path.join(os.path.expanduser("~"), ".config")
    DATA_DIR = os.path.join(_base, "题目编辑器", "data")
    os.makedirs(DATA_DIR, exist_ok=True)

CONFIG_PATH = os.path.join(DATA_DIR, "config.json")
MEMORY_PATH = os.path.join(DATA_DIR, "memory.json")
BACKUP_DIR = os.path.join(DATA_DIR, "backups")
ORIGINAL_DIR = os.path.join(DATA_DIR, "originals")
PREVIEW_PATH = os.path.join(DATA_DIR, "preview.html")

PORT = 8765  # 启动时自适应为可用端口


def ets_candidates():
    """列出当前用户所有可能的 ETS 数据目录（跨平台、按用户自动定位）。"""
    appdata = os.environ.get("APPDATA")
    home = os.path.expanduser("~")
    paths = []
    if appdata:
        paths.append(os.path.join(appdata, "ETS"))
    paths += [
        os.path.join(home, "AppData", "Roaming", "ETS"),
        os.path.join(home, "Library", "Application Support", "ETS"),
        os.path.join(home, ".config", "ETS"),
        os.path.join(home, "ETS"),
    ]
    seen = set()
    out = []
    for p in paths:
        k = os.path.normcase(os.path.abspath(p))
        if k in seen:
            continue
        seen.add(k)
        out.append({"path": p, "exists": os.path.isdir(p)})
    return out


def default_target():
    """优先返回已存在的 ETS 目录，否则返回第一个候选让用户确认。"""
    for c in ets_candidates():
        if c["exists"]:
            return c["path"]
    return ets_candidates()[0]["path"]


DEFAULT_TARGET = default_target()


def choose_port(start=8765, tries=50):
    for p in range(start, start + tries):
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            s.bind(("127.0.0.1", p))
            return p
        except OSError:
            continue
        finally:
            s.close()
    return start


# ---------------- 分类（E听说作业） ----------------
# 大分类：按 setid 归到具体作业（名称可从日志元数据读取，此处给常见内置名）
BUILTIN_SET_NAMES = {
    "275812": "模拟试题1（茂名9年级上 Unit1）",
    "281094": "茂名地区中考模拟题1",
    "469646": "2024精选试题1（2024茂名中考听说A）",
    "718365": "2026考前冲刺1（外研版九上U2）",
}

# 小分类：由 structure_type + 内容特征推断
STRUCT_LABEL = {
    "collector.read": "模仿朗读",
    "collector.picture": "听选信息",
    "collector.role": "信息转述 / 询问信息",
}


def task_type_of(content_json_path, value=""):
    d = load_json(content_json_path, {})
    st = d.get("structure_type", "") if isinstance(d, dict) else ""
    label = STRUCT_LABEL.get(st, "听说题")
    # collector.role 再细分：中文提问提示/空文本 → 询问信息；其余（对话或短文）→ 信息转述
    if st == "collector.role":
        plain = re.sub(r"<[^>]+>", "", value or "").strip()
        if (not plain or "提两个问题" in plain or "提问" in plain
                or "请根据以下提示" in plain or re.search(r"[\u4e00-\u9fff]", plain)):
            label = "询问信息"
        else:
            label = "信息转述"
    return label


def set_name_of(setid, root):
    """优先从日志缓存读取作业名称，读不到用内置名。"""
    # 尝试从 set 目录下的 info.json 读
    p = os.path.join(root, setid, "info.json")
    d = load_json(p, {})
    if isinstance(d, dict):
        for k in ("set_name", "name", "title"):
            if d.get(k):
                return str(d[k])
    return BUILTIN_SET_NAMES.get(setid, "作业 " + setid)


# ---------------- 工具函数 ----------------
def ensure_dirs():
    for d in (WEB_DIR, DATA_DIR, BACKUP_DIR, ORIGINAL_DIR):
        os.makedirs(d, exist_ok=True)


def load_json(path, default):
    if not os.path.exists(path):
        return default
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


def save_json(path, data):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def now_str():
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def file_stamp():
    # 含微秒，避免同一秒内多次备份目录重名
    return datetime.datetime.now().strftime("%Y%m%d_%H%M%S_%f")


def scan_targets(root):
    items = []
    if not root or not os.path.isdir(root):
        return items
    for setid in sorted(os.listdir(root)):
        setdir = os.path.join(root, setid)
        if not os.path.isdir(setdir) or not setid.isdigit():
            continue
        for name in sorted(os.listdir(setdir)):
            if not name.startswith("content_"):
                continue
            cdir = os.path.join(setdir, name)
            cjson = os.path.join(cdir, "content.json")
            if not os.path.isfile(cjson):
                continue
            data = load_json(cjson, {})
            info = data.get("info", {}) if isinstance(data, dict) else {}
            value = info.get("value", "") if isinstance(info, dict) else ""
            plain = re.sub(r"<[^>]+>", "", value).strip().replace("\n", " ")[:40]
            items.append({
                "key": setid + "/" + name,
                "setid": setid,
                "name": name,
                "dir": cdir,
                "value": value,
                "preview": plain,
                "has_audio": bool(get_audio_path(cdir)),
                "set_name": set_name_of(setid, root),
                "task_type": task_type_of(cjson, value),
            })
    return items


def get_audio_path(cdir):
    mat = os.path.join(cdir, "material")
    if not os.path.isdir(mat):
        return None
    for fn in ("content.mp3", "content.wav"):
        p = os.path.join(mat, fn)
        if os.path.isfile(p):
            return p
    return None


def find_item(key):
    cfg = load_json(CONFIG_PATH, {"target": DEFAULT_TARGET})
    for it in scan_targets(cfg.get("target", DEFAULT_TARGET)):
        if it["key"] == key:
            return it
    return None


# ---------------- 记忆 / 备份逻辑 ----------------
def remember_original(item):
    memory = load_json(MEMORY_PATH, {"items": {}})
    key = item["key"]
    if key in memory["items"]:
        return
    orig = {"files": {}, "audio": None, "audio_name": None}
    for rel in ("content.json", "content2.json", "info.json"):
        p = os.path.join(item["dir"], rel)
        if os.path.isfile(p):
            with open(p, "r", encoding="utf-8") as f:
                orig["files"][rel] = f.read()
    audio = get_audio_path(item["dir"])
    if audio:
        dest = os.path.join(ORIGINAL_DIR, key.replace("/", "_") + os.path.splitext(audio)[1])
        shutil.copy2(audio, dest)
        orig["audio"] = dest
        orig["audio_name"] = os.path.basename(audio)
    memory["items"][key] = {
        "remembered_at": now_str(),
        "original": orig,
        "history": [{"time": now_str(), "action": "记住原文", "note": "首次加载，自动保存原文快照"}],
    }
    save_json(MEMORY_PATH, memory)


def add_history(key, action, note=""):
    memory = load_json(MEMORY_PATH, {"items": {}})
    rec = memory["items"].get(key)
    if rec is not None:
        rec.setdefault("history", []).append({"time": now_str(), "action": action, "note": note})
        save_json(MEMORY_PATH, memory)


def backup_now(item, note=""):
    key = item["key"]
    base = key.replace("/", "_") + "_" + file_stamp()
    dest = os.path.join(BACKUP_DIR, base)
    n = 1
    while os.path.exists(dest):  # 极端情况下的兜底去重
        dest = os.path.join(BACKUP_DIR, base + "_%d" % n)
        n += 1
    shutil.copytree(item["dir"], dest)
    add_history(key, "创建备份", note or os.path.basename(dest))
    return dest


def apply_html(item, html):
    cdir = item["dir"]
    for rel in ("content.json", "content2.json"):
        p = os.path.join(cdir, rel)
        if not os.path.isfile(p):
            continue
        d = load_json(p, {})
        if isinstance(d, dict) and isinstance(d.get("info"), dict):
            d["info"]["value"] = html
            save_json(p, d)
    p = os.path.join(cdir, "info.json")
    if os.path.isfile(p):
        d = load_json(p, [])
        if isinstance(d, list):
            for obj in d:
                if isinstance(obj, dict) and obj.get("code_id") == "value":
                    obj["code_value"] = html
            save_json(p, d)


# ---------------- HTTP 处理 ----------------
class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass  # 静默日志

    # ---- 响应辅助 ----
    def _send(self, code, body, ctype="application/json; charset=utf-8"):
        if isinstance(body, (dict, list)):
            body = json.dumps(body, ensure_ascii=False).encode("utf-8")
        elif isinstance(body, str):
            body = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _json_body(self):
        try:
            length = int(self.headers.get("Content-Length", 0))
            raw = self.rfile.read(length).decode("utf-8")
            return json.loads(raw) if raw else {}
        except Exception:
            return {}

    def _file(self, rel):
        p = os.path.join(WEB_DIR, rel)
        if not os.path.isfile(p):
            self._send(404, "Not Found", "text/plain; charset=utf-8")
            return
        ext = os.path.splitext(p)[1].lower()
        ctype = {".html": "text/html; charset=utf-8", ".js": "application/javascript; charset=utf-8",
                 ".css": "text/css; charset=utf-8"}.get(ext, "application/octet-stream")
        with open(p, "rb") as f:
            data = f.read()
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    # ---- GET ----
    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path
        qs = parse_qs(parsed.query)

        if path in ("/", "/index.html"):
            return self._file("index.html")
        if path.startswith("/static/"):
            return self._file(path[len("/static/"):])

        if path == "/api/detect":
            return self._send(200, {"ok": True, "default": DEFAULT_TARGET,
                                    "candidates": ets_candidates()})

        if path == "/api/config":
            cfg = load_json(CONFIG_PATH, {"target": DEFAULT_TARGET})
            return self._send(200, {"target": cfg.get("target", DEFAULT_TARGET), "port": PORT})

        if path == "/api/scan":
            target = qs.get("target", [None])[0]
            if target is None:
                target = load_json(CONFIG_PATH, {"target": DEFAULT_TARGET}).get("target", DEFAULT_TARGET)
            items = scan_targets(target)
            return self._send(200, {"ok": True, "count": len(items),
                                    "items": [{k: v for k, v in it.items() if k != "dir"} for it in items],
                                    "dirs": {it["key"]: it["dir"] for it in items}})

        if path == "/api/question":
            key = qs.get("key", [""])[0]
            it = find_item(key)
            if not it:
                return self._send(200, {"ok": False, "msg": "未找到题目"})
            remember_original(it)
            audio = get_audio_path(it["dir"])
            return self._send(200, {"ok": True, "key": key, "value": it["value"],
                                    "audio": audio, "audio_name": os.path.basename(audio) if audio else None})

        if path == "/api/audio/stream":
            key = qs.get("key", [""])[0]
            it = find_item(key)
            if not it:
                return self._send(404, "题目不存在", "text/plain; charset=utf-8")
            audio = get_audio_path(it["dir"])
            if not audio:
                return self._send(404, "无音频", "text/plain; charset=utf-8")
            ext = os.path.splitext(audio)[1].lower()
            ctype = "audio/mpeg" if ext == ".mp3" else "audio/wav"
            size = os.path.getsize(audio)
            # 支持 Range 请求，浏览器可拖动进度条
            rng = self.headers.get("Range", "")
            start, end = 0, size - 1
            status = 200
            if rng.startswith("bytes="):
                m = re.match(r"bytes=(\d+)-(\d*)", rng)
                if m:
                    start = int(m.group(1))
                    end = int(m.group(2)) if m.group(2) else size - 1
                    start = min(start, size - 1)
                    end = min(end, size - 1)
                    status = 206
            length = end - start + 1
            with open(audio, "rb") as f:
                f.seek(start)
                data = f.read(length)
            self.send_response(status)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Accept-Ranges", "bytes")
            if status == 206:
                self.send_header("Content-Range", "bytes %d-%d/%d" % (start, end, size))
            self.end_headers()
            self.wfile.write(data)
            return

        if path == "/api/history":
            key = qs.get("key", [""])[0]
            memory = load_json(MEMORY_PATH, {"items": {}})
            rec = memory["items"].get(key)
            return self._send(200, {"ok": True, "rec": rec})

        if path == "/api/backups":
            key = qs.get("key", [""])[0]
            prefix = key.replace("/", "_") + "_"
            backups = [d for d in os.listdir(BACKUP_DIR)
                       if d.startswith(prefix) and os.path.isdir(os.path.join(BACKUP_DIR, d))]
            backups.sort(reverse=True)
            return self._send(200, {"ok": True, "backups": backups})

        return self._send(404, {"ok": False, "msg": "未知接口"})

    # ---- POST ----
    def do_POST(self):
        parsed = urlparse(self.path)
        path = parsed.path
        body = self._json_body()

        if path == "/api/config":
            target = body.get("target", "").strip()
            if not target or not os.path.isdir(target):
                return self._send(200, {"ok": False, "msg": "目录不存在"})
            cfg = {"target": target}
            save_json(CONFIG_PATH, cfg)
            return self._send(200, {"ok": True})

        if path == "/api/save":
            key = body.get("key", "")
            html = body.get("html", "").strip()
            it = find_item(key)
            if not it:
                return self._send(200, {"ok": False, "msg": "未找到题目"})
            if not html:
                return self._send(200, {"ok": False, "msg": "内容为空"})
            backup = backup_now(it, "保存修改前自动备份")
            apply_html(it, html)
            add_history(key, "修改文本", "备份于 " + os.path.basename(backup))
            return self._send(200, {"ok": True, "msg": "已保存，原文与备份均已记录"})

        if path == "/api/audio":
            key = body.get("key", "")
            data_url = body.get("data", "")
            name = body.get("name", "audio.mp3")
            it = find_item(key)
            if not it:
                return self._send(200, {"ok": False, "msg": "未找到题目"})
            audio = get_audio_path(it["dir"])
            if not audio:
                return self._send(200, {"ok": False, "msg": "该题目无音频文件"})
            try:
                b64 = data_url.split(",", 1)[-1]
                raw = base64.b64decode(b64)
            except Exception as e:
                return self._send(200, {"ok": False, "msg": "音频解析失败: %s" % e})
            backup_now(it, "替换音频前自动备份")
            with open(audio, "wb") as f:
                f.write(raw)
            add_history(key, "替换音频", name)
            return self._send(200, {"ok": True, "msg": "音频已替换，原文音频已备份可还原"})

        if path == "/api/restore":
            key = body.get("key", "")
            it = find_item(key)
            if not it:
                return self._send(200, {"ok": False, "msg": "未找到题目"})
            memory = load_json(MEMORY_PATH, {"items": {}})
            rec = memory["items"].get(key)
            if not rec or "original" not in rec:
                return self._send(200, {"ok": False, "msg": "未找到原文记录"})
            backup_now(it, "还原原文前自动备份")
            orig = rec["original"]
            for rel, content in orig.get("files", {}).items():
                with open(os.path.join(it["dir"], rel), "w", encoding="utf-8") as f:
                    f.write(content)
            audio = get_audio_path(it["dir"])
            if audio and orig.get("audio") and os.path.isfile(orig["audio"]):
                shutil.copy2(orig["audio"], audio)
            add_history(key, "还原原文", "已还原到最早快照")
            return self._send(200, {"ok": True, "msg": "已还原到原文状态"})

        if path == "/api/restore-backup":
            key = body.get("key", "")
            chosen = body.get("backup", "")
            it = find_item(key)
            src_dir = os.path.join(BACKUP_DIR, chosen) if chosen else ""
            if not it or not os.path.isdir(src_dir):
                return self._send(200, {"ok": False, "msg": "备份不存在"})
            backup_now(it, "从备份还原前自动备份")
            for fn in os.listdir(it["dir"]):
                p = os.path.join(it["dir"], fn)
                if os.path.isdir(p):
                    shutil.rmtree(p)
                else:
                    os.remove(p)
            for fn in os.listdir(src_dir):
                sp, dp = os.path.join(src_dir, fn), os.path.join(it["dir"], fn)
                if os.path.isdir(sp):
                    shutil.copytree(sp, dp)
                else:
                    shutil.copy2(sp, dp)
            add_history(key, "从备份还原", chosen)
            return self._send(200, {"ok": True, "msg": "已从备份还原"})

        return self._send(404, {"ok": False, "msg": "未知接口"})


def main():
    global PORT
    ensure_dirs()
    html = os.path.join(WEB_DIR, "index.html")
    if not os.path.isfile(html):
        print("缺少 web/index.html")
        return
    PORT = choose_port()
    server = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    url = "http://127.0.0.1:%d/" % PORT
    print("本地题目编辑器已启动：", url)
    print("题目数据目录：", load_json(CONFIG_PATH, {"target": DEFAULT_TARGET}).get("target", DEFAULT_TARGET))
    print("备份与记忆数据：", DATA_DIR)
    print("仅监听本地回环，不对外联网。关闭此窗口即停止服务。")
    threading.Timer(1.0, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
