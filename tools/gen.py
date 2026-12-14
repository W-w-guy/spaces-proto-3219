"""生成产物：主页面 HTML + 8 张类型画板 + 5 张状态画板（真实浏览器截图）。

★ 截图必须用真实 Chromium 操作出来，不是拼图：
  类型画板要点 tab 后截，状态画板要真填表/真提交后截。
  这样截图里的数据来源与主页面完全一致，不会出现"截图是手画的、页面不是那个样"。
"""
from __future__ import annotations
import json
import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(_HERE)
sys.path.insert(0, ROOT)

from pkg.render import load, render_all      # noqa: E402

SHOTS = os.path.join(ROOT, "docs", "shots")

# 类型画板：4 类型 × 2 端
TYPE_FRAMES = [
    ("open_desk", "desktop"), ("private_office", "desktop"),
    ("whole_floor", "desktop"), ("event_space", "desktop"),
    ("open_desk", "mobile"), ("private_office", "mobile"),
    ("whole_floor", "mobile"), ("event_space", "mobile"),
]
# 状态画板：4 状态 + 图集失败 × 2 端
STATE_FRAMES = [
    ("validation_error", "desktop"), ("duplicate", "desktop"),
    ("success", "desktop"), ("failure", "desktop"),
    ("gallery_fail", "desktop"),
    ("validation_error", "mobile"), ("duplicate", "mobile"),
    ("success", "mobile"), ("failure", "mobile"),
    ("gallery_fail", "mobile"),
]


def _page_path(mode):
    return os.path.join(ROOT, "docs",
                        "spaces_%s.html" % ("desktop" if mode == "desktop" else "mobile"))


def shoot_types(pw):
    out = []
    for tkey, mode in TYPE_FRAMES:
        b = pw.chromium.launch()
        pg = b.new_page(viewport={"width": 1280, "height": 900} if mode == "desktop"
                        else {"width": 390, "height": 844})
        pg.goto("file:///" + _page_path(mode).replace("\\", "/"))
        pg.click('[data-tab="%s"]' % tkey)
        pg.wait_for_timeout(120)
        shown = pg.get_attribute('[data-type="%s"]' % tkey, "aria-hidden")
        name = pg.inner_text('[data-type="%s"] .det-name' % tkey)
        p = os.path.join(SHOTS, "type_%s_%s.png" % (tkey, mode))
        pg.screenshot(path=p, full_page=False)
        b.close()
        out.append({"file": os.path.relpath(p, ROOT).replace("\\", "/"),
                    "type": tkey, "mode": mode,
                    "aria_hidden": shown, "det_name": name,
                    "bytes": os.path.getsize(p)})
    return out


def _fill_valid(pg):
    pg.fill('[data-field="name"]', "张示例")
    pg.fill('[data-field="phone"]', "13900000002")
    pg.fill('[data-field="company"]', "虚构科技有限公司")
    opts = pg.query_selector_all('[data-field="date"] option[data-sel="1"]')
    if opts:
        val = opts[0].get_attribute("value")
        pg.select_option('[data-field="date"]', val)
        return val
    return None


def shoot_states(pw):
    out = []
    for st, mode in STATE_FRAMES:
        b = pw.chromium.launch()
        pg = b.new_page(viewport={"width": 1280, "height": 1000} if mode == "desktop"
                        else {"width": 390, "height": 900})
        pg.goto("file:///" + _page_path(mode).replace("\\", "/"))
        if st == "gallery_fail":
            pg.evaluate("() => { const g=document.querySelector('[data-gal-fail]');"
                        " if(g) g.hidden=false; }")
        elif st == "validation_error":
            pg.click("[data-submit]")          # 什么都不填直接提交
        elif st == "duplicate":
            # 用预置过的手机号（13800000001）提交
            _fill_valid(pg)
            pg.fill('[data-field="phone"]', "13800000001")
            pg.select_option('[data-field="slot"]', index=1)
            pg.fill('[data-field="people"]', "6")
            pg.click("[data-submit]")
        elif st == "success":
            _fill_valid(pg)
            pg.select_option('[data-field="slot"]', index=1)
            pg.fill('[data-field="people"]', "6")
            pg.click("[data-submit]")
        elif st == "failure":
            _fill_valid(pg)
            pg.select_option('[data-field="slot"]', index=1)
            pg.fill('[data-field="people"]', "6")
            pg.click("[data-fail-toggle]")
            pg.click("[data-submit]")
        pg.wait_for_timeout(150)
        last = pg.get_attribute("[data-form]", "data-last-state")
        errs_visible = pg.eval_on_selector("[data-errs]", "e => !e.hidden")
        state_shown = pg.evaluate("() => Array.from(document.querySelectorAll('[data-state]'))"
                                  ".filter(s => !s.hidden).map(s => s.getAttribute('data-state'))")
        p = os.path.join(SHOTS, "state_%s_%s.png" % (st, mode))
        pg.screenshot(path=p, full_page=False)
        b.close()
        out.append({"file": os.path.relpath(p, ROOT).replace("\\", "/"),
                    "state": st, "mode": mode,
                    "last_state": last, "errs_visible": errs_visible,
                    "state_shown": state_shown, "bytes": os.path.getsize(p)})
    return out


def main():
    os.makedirs(SHOTS, exist_ok=True)
    pages = render_all()
    # 变异/注入阶段只需要页面，不需要重出 18 张截图（每轮要几十秒）
    if os.environ.get("AGENT_SKIP_SHOTS") == "1":
        print("pages=%d shots=SKIPPED" % len(pages))
        return 0
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        t = shoot_types(pw)
        s = shoot_states(pw)
    rec = {"pages": [os.path.relpath(p, ROOT).replace("\\", "/") for p in pages],
           "types": t, "states": s}
    with open(os.path.join(ROOT, "report", "shots.json"), "w",
              encoding="utf-8", newline="\n") as f:
        json.dump(rec, f, ensure_ascii=False, indent=1)
        f.write("\n")
    print("pages=%d type_shots=%d state_shots=%d" % (len(pages), len(t), len(s)))
    for r in t:
        print("  TYPE %-18s %-8s aria_hidden=%s bytes=%d det=%s"
              % (r["type"], r["mode"], r["aria_hidden"], r["bytes"], r["det_name"]))
    for r in s:
        print("  STATE %-16s %-8s last=%s errs=%s shown=%s bytes=%d"
              % (r["state"], r["mode"], r["last_state"], r["errs_visible"],
                 r["state_shown"], r["bytes"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
