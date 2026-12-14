"""注入测试：往【产物】里注入缺陷，验收必须变红。

与 mutate.py 的分工：
  mutate.py  改【引擎】，验「口径被改坏时断言会不会红」
  inject.py  改【产物】，**不能重跑任何生成步骤**（否则注入被覆盖），验「产物坏了会不会被发现」

★ 为什么必须有字节级注入（I10）：
  「纯 LF / 无 CR」这条断言，用文本层注入验不动——Python 的 universal newlines
  会把 \r\n 归一成 \n，读进来再写回去就变 LF，断言永远看不到 CR，等于没验。
  所以 I10 用 open(...,"wb") 直接写 b"\r\n"。

★ 三种结局：CAUGHT / MISSED / INVALID（一个字节都没改到，既不记抓也不记漏）。
★ 只改临时副本，跑完比对交付树 sha256 前后相同。
"""
from __future__ import annotations
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile

_HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(_HERE)
sys.path.insert(0, ROOT)

from pkg.paths import SKIP_DIRS  # noqa: E402

INJ_PATH = os.path.join(ROOT, "data", "_injections.json")


def load_injections():
    with open(INJ_PATH, encoding="utf-8") as f:
        return json.load(f)


def apply_one(work, spec):
    """按 kind 施加注入；返回 True 表示真的改了字节。"""
    p = os.path.join(work, spec["rel"])
    kind = spec["kind"]
    if kind == "drop":
        if not os.path.exists(p):
            return False
        os.remove(p)
        return True
    if not os.path.exists(p):
        return False
    b = open(p, "rb").read()
    if kind == "truncate":
        keep = int(spec.get("keep", 40))
        if len(b) <= keep:
            return False
        open(p, "wb").write(b[:keep])
        return True
    if kind == "crlf":
        nb = b.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
        if nb == b:
            return False
        open(p, "wb").write(nb)
        return True
    if kind == "text":
        old, new = spec["old"].encode("utf-8"), spec["new"].encode("utf-8")
        if old not in b:
            return False
        open(p, "wb").write(b.replace(old, new, 1))
        return True
    return False


def tree_hash(root):
    h = hashlib.sha256()
    for base, dirs, files in os.walk(root):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
        for fn in sorted(files):
            if fn.startswith("_") and fn not in ("__init__.py", "__main__.py"):
                continue
            if fn in ("verify_mutate.log", "verify_inject.log"):
                continue
            pr = os.path.join(base, fn)
            h.update(os.path.relpath(pr, root).replace("\\", "/").encode())
            h.update(open(pr, "rb").read())
    return h.hexdigest()


def _rm(path):
    if not os.path.isdir(path):
        return
    for base, dirs, files in os.walk(path, topdown=False):
        for fn in files:
            try:
                os.chmod(os.path.join(base, fn), 0o666)
                os.remove(os.path.join(base, fn))
            except OSError:
                pass
        for dn in dirs:
            try:
                os.rmdir(os.path.join(base, dn))
            except OSError:
                pass
    try:
        os.rmdir(path)
    except OSError:
        pass


def main():
    specs = load_injections()
    before = tree_hash(ROOT)
    os.makedirs(os.path.join(ROOT, "docs"), exist_ok=True)
    logp = os.path.join(ROOT, "docs", "verify_inject.log")
    f = open(logp, "w", encoding="utf-8", newline="\n")

    def w(line):
        print(line)
        f.write(line + "\n")
        f.flush()

    w("# 注入测试运行记录（由 tools/inject.py 直接写出，纯 LF）")
    w("# 每条 CAUGHT = 产物被改坏后验收正确地变红了，这是它应该有的样子；")
    w("# 要看的是 MISSED（该红没红）与 INVALID（注入没生效）。")
    w("#")
    results = []
    tmp = tempfile.mkdtemp(prefix="inj3004_")
    try:
        for spec in specs:
            iid, desc = spec["id"], spec["desc"]
            work = os.path.join(tmp, iid)
            shutil.copytree(ROOT, work, ignore=shutil.ignore_patterns(*sorted(SKIP_DIRS)))
            changed = False
            try:
                changed = apply_one(work, spec)
            except Exception as e:
                results.append((iid, "INVALID", desc, "注入抛错 %r" % e))
                w("[INVALID] %s %s（注入抛错）" % (iid, desc))
                continue
            if not changed:
                results.append((iid, "INVALID", desc, "一个字节都没改到"))
                w("[INVALID] %s %s（注入未生效）" % (iid, desc))
                continue
            # ★ 不跑任何生成步骤：注入改的就是产物，重跑会把注入覆盖掉
            v = subprocess.run([sys.executable, "tools/verify.py"], cwd=work,
                               capture_output=True, text=True, encoding="utf-8",
                               errors="ignore", timeout=900)
            fails = [l for l in (v.stdout + v.stderr).splitlines()
                     if l.startswith("[FAIL]")]
            if v.returncode != 0 and fails:
                results.append((iid, "CAUGHT", desc, fails[0][:130]))
            else:
                results.append((iid, "MISSED", desc, "仍全绿"))
            w("[%s] %s %s" % (results[-1][1], iid, desc))
    finally:
        _rm(tmp)

    after = tree_hash(ROOT)
    caught = len([r for r in results if r[1] == "CAUGHT"])
    missed = len([r for r in results if r[1] == "MISSED"])
    invalid = len([r for r in results if r[1] == "INVALID"])
    w("")
    w("INJECT SUMMARY  抓到 %d/%d，未抓 %d，失效 %d"
      % (caught, len(specs), missed, invalid))
    w("CAUGHT %d / MISSED %d / INVALID %d / TOTAL %d"
      % (caught, missed, invalid, len(specs)))
    w("INJECT 抓到 %d / 漏检 %d / 失效 %d / 共 %d"
      % (caught, missed, invalid, len(specs)))
    w("交付树只读校验：%s" % ("通过（前后 sha256 相同 %s）" % before[:16]
                             if before == after else "失败"))
    for iid, st, desc, note in results:
        if st != "CAUGHT":
            w("  %s %s %s | %s" % (st, iid, desc, note))
    f.close()
    return 0 if (missed == 0 and invalid == 0 and before == after) else 1


if __name__ == "__main__":
    sys.exit(main())
