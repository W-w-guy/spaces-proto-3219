"""变异测试：改坏权限判定，验收必须变红。

三种结局：CAUGHT / MISSED / INVALID（变异没生效，既不记抓也不记漏）。
★ 只改临时副本，跑完比对交付树 sha256 前后相同。
★ 变异必须「行为漂移但语法合法」，写入 .py 后先 ast.parse。
★ 清单外置在 data/_mutations.json：多行锚点写在 Python 字面量里极易转义出错
  （第一版就把 \n 写成真换行导致整个 mutate.py 语法错误），外置后无此问题。
"""
from __future__ import annotations
import ast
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

MUT_PATH = os.path.join(ROOT, "data", "_mutations.json")


def load_mutations():
    with open(MUT_PATH, encoding="utf-8") as f:
        return json.load(f)


def tree_hash(root):
    h = hashlib.sha256()
    for base, dirs, files in os.walk(root):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
        for fn in sorted(files):
            if fn.startswith("_") and fn not in ("__init__.py", "__main__.py"):
                continue
            if fn in ("verify_mutate.log", "verify_inject.log"):
                continue
            p = os.path.join(base, fn)
            h.update(os.path.relpath(p, root).replace("\\", "/").encode())
            h.update(open(p, "rb").read())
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
    muts = load_mutations()
    before = tree_hash(ROOT)
    os.makedirs(os.path.join(ROOT, "docs"), exist_ok=True)
    logp = os.path.join(ROOT, "docs", "verify_mutate.log")
    f = open(logp, "w", encoding="utf-8", newline="\n")

    def w(line):
        print(line)
        f.write(line + "\n")
        f.flush()

    w("# 变异测试运行记录（由 tools/mutate.py 直接写出，纯 LF）")
    w("# 每条 CAUGHT = 故意改坏后验收正确地变红了，这是它应该有的样子；")
    w("# 要看的是 MISSED（该红没红）与 INVALID（变异没生效）。")
    w("#")
    results = []
    tmp = tempfile.mkdtemp(prefix="mut3004_")
    try:
        for m in muts:
            mid, desc, rel = m["id"], m["desc"], m["rel"]
            work = os.path.join(tmp, mid)
            shutil.copytree(ROOT, work, ignore=shutil.ignore_patterns(*sorted(SKIP_DIRS)))
            p = os.path.join(work, rel)
            src = open(p, encoding="utf-8").read()
            if m["old"] not in src:
                results.append((mid, "INVALID", desc, "锚点未命中"))
                w("[INVALID] %s %s（锚点未命中）" % (mid, desc))
                continue
            mut = src.replace(m["old"], m["new"], 1)
            if rel.endswith(".py"):
                try:
                    ast.parse(mut)
                except SyntaxError as e:
                    results.append((mid, "INVALID", desc, "改完语法不合法 %s" % e))
                    w("[INVALID] %s 改完语法不合法" % mid)
                    continue
            open(p, "w", encoding="utf-8", newline="\n").write(mut)
            # ★ 必须先重跑生成再断言：verify 读的是 docs/*.html，
            #   而 html 由 data/*.json 与 pkg/render.py 渲染而来。
            #   只改源不重新生成，verify 读到的还是旧产物，变异会安静通过（假绿）。
            #   PROTO 单的截图渲染很慢，变异阶段用 AGENT_SKIP_SHOTS=1 跳过截图。
            env = dict(os.environ)
            env["AGENT_SKIP_SHOTS"] = "1"
            subprocess.run([sys.executable, "tools/gen.py"], cwd=work,
                           capture_output=True, text=True, encoding="utf-8",
                           errors="ignore", timeout=900, env=env)
            v = subprocess.run([sys.executable, "tools/verify.py"], cwd=work,
                               capture_output=True, text=True, encoding="utf-8",
                               errors="ignore", timeout=900)
            fails = [l for l in (v.stdout + v.stderr).splitlines()
                     if l.startswith("[FAIL]")]
            if v.returncode != 0 and fails:
                results.append((mid, "CAUGHT", desc, fails[0][:130]))
            else:
                results.append((mid, "MISSED", desc, "仍全绿"))
            w("[%s] %s %s" % (results[-1][1], mid, desc))
    finally:
        _rm(tmp)

    after = tree_hash(ROOT)
    caught = len([r for r in results if r[1] == "CAUGHT"])
    missed = len([r for r in results if r[1] == "MISSED"])
    invalid = len([r for r in results if r[1] == "INVALID"])
    w("")
    w("CAUGHT %d / MISSED %d / INVALID %d / TOTAL %d"
      % (caught, missed, invalid, len(muts)))
    w("MUTATION 抓到 %d / 漏检 %d / 失效 %d / 共 %d"
      % (caught, missed, invalid, len(muts)))
    w("交付树只读校验：%s" % ("通过（前后 sha256 相同 %s）" % before[:16]
                             if before == after else "失败"))
    for mid, st, desc, note in results:
        if st != "CAUGHT":
            w("  %s %s %s | %s" % (st, mid, desc, note))
    f.close()
    return 0 if (missed == 0 and invalid == 0 and before == after) else 1


if __name__ == "__main__":
    sys.exit(main())
