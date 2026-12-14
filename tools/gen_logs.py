"""生成 Windows 侧运行日志（docs/verify_win.log），并保证纯 LF。

★ 为什么要有这个工具，而不是随手重定向 stdout：
  Windows 下 `cmd > log.txt` 与 `subprocess` 的文本模式写出都会把 \n 变成 \r\n。
  日志一旦是 CRLF，买家在 Linux clone 后 `sha256sum -c` 会报 FAILED。
  实测就踩过一次：docs/verify_mutate.log 是 CRLF，而「纯 LF」断言当时
  只查 .py/.md/.csv/.json/.html，漏掉了 .log —— 两侧都「通过」，但包是坏的。
  所以这里统一用 open(..., newline="\n") 写，并把已存在的 .log 一并规范化。

用法：python tools/gen_logs.py
"""
from __future__ import annotations
import os
import platform
import re
import subprocess
import sys
import time

_HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(_HERE)
TEXT_EXT = (".log", ".txt", ".md", ".csv", ".json", ".html", ".py")

HEADER = """# Windows 侧完整运行记录
#
# 环境：{plat} / Python {py}
# 生成时间：{ts}
#
# 跑法：在仓库根目录按下面顺序执行即可复现。
# 说明：本文件与 verify_ubuntu.log 是最后加入 docs/ 的，所以日志里
#       「受检文件 N」比最终包内实际可扫描文件数少 2，属预期。
# 本文件不记录交付 zip 自身的字节数与 sha256（写在交付说明里，包内自指会自相矛盾）。
#
"""


def run(cmd, label):
    t0 = time.time()
    r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True,
                       encoding="utf-8", errors="ignore", timeout=900)
    dt = time.time() - t0
    body = ((r.stdout or "") + (r.stderr or "")).rstrip()
    block = "$ %s\n%s\n\n--- %s: rc=%d 用时=%.1fs\n" % (
        " ".join(cmd), body, label, r.returncode, dt)
    return r.returncode, block


def normalize_all():
    """把仓库内所有文本产物的 CRLF 归一为 LF。返回处理过的文件数。"""
    n = 0
    for base, dirs, files in os.walk(ROOT):
        dirs[:] = [d for d in dirs if d not in
                   ("__pycache__", ".pytest_cache", "dist", "report", ".git")]
        for fn in files:
            if fn.startswith("_") and fn not in ("__init__.py", "__main__.py"):
                continue
            if not fn.endswith(TEXT_EXT):
                continue
            p = os.path.join(base, fn)
            b = open(p, "rb").read()
            if b"\r" in b:
                open(p, "wb").write(b.replace(b"\r\n", b"\n").replace(b"\r", b"\n"))
                n += 1
    return n


def main():
    blocks = []
    rcs = []
    for cmd, label in [(["python", "tools/gen.py"], "gen"),
                       (["python", "tools/verify.py"], "verify"),
                       (["python", "-m", "pytest", "-v", "--no-header",
                         "-p", "no:cacheprovider", "-o", "addopts="], "pytest")]:
        rc, blk = run(cmd, label)
        rcs.append(rc)
        blocks.append(blk)

    body = HEADER.format(plat=platform.platform(), py=sys.version.split()[0],
                         ts=time.strftime("%Y-%m-%d %H:%M:%S")) + "\n".join(blocks)
    body = re.sub(r"\b[0-9a-f]{64}\b", "<SHA256-见交付说明>", body)
    with open(os.path.join(ROOT, "docs", "verify_win.log"), "w",
              encoding="utf-8", newline="\n") as f:
        f.write(body)

    fixed = normalize_all()
    print("verify_win.log = %d 字节" % os.path.getsize(
        os.path.join(ROOT, "docs", "verify_win.log")))
    print("子步骤退出码 = %s" % rcs)
    print("本次归一化（含已存在的 .log）= %d 个文件" % fixed)
    return 0 if all(rc == 0 for rc in rcs) else 1


if __name__ == "__main__":
    sys.exit(main())
