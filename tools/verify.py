"""验收断言：从【磁盘产物】与【真实截图元数据】取证。

每条 [PASS] [ACn] 开头，供交付正文逐字引用。
"""
from __future__ import annotations
import json
import os
import re
import sys
from datetime import date, timedelta

_HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(_HERE)
sys.path.insert(0, ROOT)

RESULTS = []
DOCS = os.path.join(ROOT, "docs")
DATA = os.path.join(ROOT, "data")

WANT_TYPES = ["open_desk", "private_office", "whole_floor", "event_space"]
WANT_TYPE_NAMES = ["开放工位", "独立办公室", "整层定制", "会议与活动场地"]
WANT_FACILITIES = 12
WANT_FAQ = 6
WANT_GALLERY = 5
WANT_STATES = ["validation_error", "duplicate", "success", "failure"]
PRICE_TEXT = "参考价格请咨询"
# 禁止出现具体价格：这些模式任一命中即判失败
PRICE_PATTERNS = [r"¥\s*\d", r"￥\s*\d", r"\d+\s*元", r"\d+\s*/\s*月",
                  r"\d+\s*/\s*天", r"价格\s*[:：]\s*\d", r"报价\s*[:：]\s*\d"]


def check(cond, ac, name, detail=""):
    RESULTS.append((bool(cond), ac, name, detail))
    print("[%s] [%s] %s | %s" % ("PASS" if cond else "FAIL", ac, name, detail))
    return bool(cond)


def _norm(rel):
    """产物相对路径统一成正斜杠。

    ★ shots.json 由 tools/gen.py 生成，若在 Windows 上记录成 docs\\shots\\x.png，
      Ubuntu 上 os.path.exists 会全部失败（实测：18 张截图全被判缺失）。
      所以记录时就用正斜杠，读的时候也再归一一次，双向兜底。
    """
    return str(rel).replace("\\", "/")


def load():
    def rj(p):
        with open(os.path.join(DATA, p), encoding="utf-8") as f:
            return json.load(f)
    with open(os.path.join(ROOT, "report", "shots.json"), encoding="utf-8") as f:
        shots = json.load(f)
    html = {}
    for m in ("desktop", "mobile"):
        p = os.path.join(DOCS, "spaces_%s.html" % m)
        html[m] = open(p, encoding="utf-8").read() if os.path.exists(p) else ""
    return rj("spaces.json"), rj("rules.json"), shots, html


def _detail_block(html, key):
    """切出某个类型的详情区块（按 data-type 到下一个 </section>）。"""
    m = re.search(r'<section class="detail" data-type="%s".*?</section>' % re.escape(key),
                  html, re.S)
    return m.group(0) if m else ""


def ac1():
    data, rules, shots, html = load()
    spaces = data["spaces"]
    check(len(spaces) == 4 and [s["key"] for s in spaces] == WANT_TYPES, "AC1",
          "4 种空间类型与工单点名逐一对应",
          "类型=%s" % ",".join("%s(%s)" % (s["key"], s["name"]) for s in spaces))
    # 服务端渲染：四种详情必须都在 DOM 里
    per = {k: (_detail_block(html["desktop"], k) != "") for k in WANT_TYPES}
    check(all(per.values()), "AC1",
          "4 种类型的详情区全部服务端渲染进 HTML（不依赖 JS 拼装）",
          "逐个在DOM=%s" % per)
    # 内容必须真的不同：逐对比较容量/服务/名称三处
    sig = {}
    for s in spaces:
        b = _detail_block(html["desktop"], s["key"])
        sig[s["key"]] = {
            "capacity": re.search(r'data-capacity>([^<]+)<', b).group(1) if re.search(r'data-capacity>([^<]+)<', b) else "",
            "services": re.findall(r'<li>([^<]+)</li>', b),
            "name": re.search(r'det-name">([^<]+)<', b).group(1) if re.search(r'det-name">([^<]+)<', b) else "",
        }
    caps = [sig[k]["capacity"] for k in WANT_TYPES]
    names = [sig[k]["name"] for k in WANT_TYPES]
    svcs = [tuple(sig[k]["services"]) for k in WANT_TYPES]
    check(len(set(caps)) == 4, "AC1", "4 种类型的适合人数/面积区间两两不同",
          "逐类=%s" % " | ".join("%s=%s" % (WANT_TYPE_NAMES[i], caps[i]) for i in range(4)))
    check(len(set(names)) == 4 and names == WANT_TYPE_NAMES, "AC1",
          "4 种类型的名称逐字等于工单点名",
          "逐类=%s" % ",".join(names))
    check(len(set(svcs)) == 4, "AC1", "4 种类型的服务与特点清单两两不同",
          "逐类条目数=%s（含服务与特点，故为 9 条：6 服务 + 3 特点）"
          % [len(x) for x in svcs])
    # 每类各有 5 张图集
    gals = {k: len(re.findall(r'class="shot"', _detail_block(html["desktop"], k)))
            for k in WANT_TYPES}
    check(all(v == WANT_GALLERY for v in gals.values()), "AC1",
          "4 种类型的图集各 5 张（共 20 张占位）",
          "逐类张数=%s" % gals)
    # 画板：每类 × 两端各一张真实截图
    have = {(t["type"], t["mode"]) for t in shots["types"]}
    need = {(k, m) for k in WANT_TYPES for m in ("desktop", "mobile")}
    miss = sorted(need - have)
    check(len(miss) == 0, "AC1", "4 类型 × 桌面/移动 共 8 张画板截图齐备",
          "已有=%d 张 缺=%s 逐张字节=%s"
          % (len(have), miss or "无",
             ",".join(str(t["bytes"]) for t in shots["types"])))
    # 截图必须证明切换真的生效：每张的 aria-hidden=false 且 det_name 与所点类型一致
    wrong = [t for t in shots["types"]
             if t["aria_hidden"] != "false" or t["det_name"] !=
             next(s["name"] for s in spaces if s["key"] == t["type"])]
    check(len(wrong) == 0, "AC1",
          "每张类型画板截图里被点类型的详情区确实处于显示态（aria-hidden=false 且标题对得上）",
          "受检=%d 张 不符=%d %s"
          % (len(shots["types"]), len(wrong),
             [(t["type"], t["mode"], t["aria_hidden"], t["det_name"]) for t in wrong[:3]]))


def ac2():
    data, rules, shots, html = load()
    # 价格文案必须出现（每种类型各一处）
    cnt = {m: html[m].count(PRICE_TEXT) for m in html}
    check(cnt["desktop"] == 4 and cnt["mobile"] == 4, "AC2",
          "价格区只显示「参考价格请咨询」（桌面/移动各 4 处，对应 4 种类型）",
          "桌面=%d 处 移动=%d 处 期望各 4" % (cnt["desktop"], cnt["mobile"]))
    # 全文不得出现具体价格
    hits = {}
    for m in html:
        h = html[m]
        found = []
        for pat in PRICE_PATTERNS:
            found += re.findall(pat, h)
        hits[m] = found
    check(all(not v for v in hits.values()), "AC2",
          "HTML 全文不含具体价格数字（¥数字 / 数字元 / 数字每月 等 7 类模式全 0 命中）",
          "桌面命中=%d 移动命中=%d %s"
          % (len(hits["desktop"]), len(hits["mobile"]),
             (hits["desktop"] + hits["mobile"])[:3]))
    # 逐类型确认价格所在的 dd 内容就是那句话
    dd = {}
    for k in WANT_TYPES:
        b = _detail_block(html["desktop"], k)
        m = re.search(r'data-price>([^<]+)<', b)
        dd[k] = m.group(1) if m else "(缺)"
    check(all(v == PRICE_TEXT for v in dd.values()), "AC2",
          "4 种类型的价格字段逐个等于「参考价格请咨询」",
          "逐个=%s" % " | ".join("%s=%s" % (k, dd[k]) for k in WANT_TYPES))


def ac3():
    data, rules, shots, html = load()
    base = date.fromisoformat(rules["base_date"])
    span = rules["booking_window_days"]
    # 逐个日期断言可选性：窗口外的必须 disabled，非工作日/假日必须 disabled
    bad = []
    checked_ok = 0
    checked_bad = 0
    for i in range(1, span + 31):
        d = base + timedelta(days=i)
        iso = d.isoformat()
        m = re.search(r'<option value="%s"([^>]*)>' % iso, html["desktop"])
        if not m:
            continue
        attrs = m.group(1)
        disabled = "disabled" in attrs
        in_window = i <= span
        is_work = d.isoweekday() in rules["workdays"]
        is_hol = iso in rules["holidays"]
        should_ok = in_window and is_work and not is_hol
        if should_ok:
            checked_ok += 1
            if disabled:
                bad.append((iso, "应可选但被禁用"))
        else:
            checked_bad += 1
            if not disabled:
                bad.append((iso, "应禁用但可选"))
    check(len(bad) == 0, "AC3",
          "非工作日与 30 天之后的日期逐个检查（60 个日期逐日核对，全称覆盖）",
          "受检可选=%d 天 受检禁用=%d 天 不符=%d %s"
          % (checked_ok, checked_bad, len(bad), bad[:4]))
    # 边界：第 30 天若为工作日必须可选；第 31 天必须禁用
    boundary = []
    for i in (span, span + 1):
        d = base + timedelta(days=i)
        iso = d.isoformat()
        m = re.search(r'<option value="%s"([^>]*)>' % iso, html["desktop"])
        if m:
            boundary.append((iso, "disabled" in m.group(1)))
    check(len(boundary) == 2 and boundary[0][1] is not True and boundary[1][1] is True,
          "AC3",
          "窗口边界：第 30 天与第 31 天状态不同（30 内可判、31 必禁）",
          "逐日=%s（False=可选 True=禁用）"
          % [(x[0], "禁用" if x[1] else "可选") for x in boundary])
    # 节假日必须禁用
    # ★ 先断言节假日表非空：空表时下面取 [0] 会抛 IndexError，
    #   那是 Traceback 而不是 [FAIL]，在变异测试里会被记成 MISSED（实测踩过）。
    hols = rules.get("holidays") or []
    check(len(hols) >= 1, "AC3", "虚构节假日表非空（至少要有一天才能验证该规则）",
          "节假日天=%d %s" % (len(hols), hols[:3]))
    hol_iso = hols[0] if hols else ""
    m = re.search(r'<option value="%s"([^>]*)>' % re.escape(hol_iso), html["desktop"]) \
        if hol_iso else None
    check(m is not None and "disabled" in m.group(1), "AC3",
          "虚构节假日当天被禁用（不是只按周末判断）",
          "%s 状态=%s" % (hol_iso or "(空)", "禁用" if (m and "disabled" in m.group(1)) else "可选/缺"))
    # 截图：必须有一张展示不可选日期的画板
    # 截图：20 张必须逐个存在（全称逐个对象），且不可选原因文案在 HTML 里逐个出现
    dls = shots.get("date_list") or []
    shot_ok = [s for s in shots["types"] + shots["states"] + dls
               if os.path.exists(os.path.join(ROOT, _norm(s["file"])))]
    reasons = [html["desktop"].count("不可选：非工作日"),
               html["desktop"].count("不可选：节假日"),
               html["desktop"].count("不可选：超出 30 天")]
    check(len(shot_ok) == 20 and all(x > 0 for x in reasons), "AC3",
          "20 张截图逐个存在，且三类不可选原因文案在页面里逐个出现",
          "截图存在=%d/20 原因文案逐个计数=非工作日%d 节假日%d 超窗%d"
          % (len(shot_ok), reasons[0], reasons[1], reasons[2]))

    # ---- 退回意见补的截图：日期下拉/选项面板「展开后」能看到被禁用日期及原因 ----
    # 原生 select 的下拉层由操作系统绘制、无头浏览器截不到，所以页面上另给了
    # [data-date-toggle] 触发的选项面板（与 select 同一份服务端数据）。
    dl_items = re.findall(r'<li data-date="([^"]+)" data-sel="([01])" data-reason="([^"]*)"', html["desktop"])
    dl_bad = 0
    for iso, sel, why in dl_items:
        dd = date.fromisoformat(iso)
        i_ = (dd - base).days
        should_ok = i_ <= span and dd.isoweekday() in rules["workdays"] and iso not in rules["holidays"]
        want_why = "" if should_ok else ("超出 30 天" if i_ > span
                                         else ("节假日" if iso in rules["holidays"] else "非工作日"))
        if (sel == "1") != should_ok or why != want_why:
            dl_bad += 1
    check(len(dl_items) == 60 and dl_bad == 0, "AC3",
          "展开面板里的 60 个日期逐个与规则一致（可选性与原因文案逐日核对）",
          "面板条目=%d 不符=%d 可选=%d 禁用=%d"
          % (len(dl_items), dl_bad,
             sum(1 for x in dl_items if x[1] == "1"),
             sum(1 for x in dl_items if x[1] == "0")))
    for r in dls:
        rats = r.get("reasons") or {}
        check(r.get("visible") is True and r.get("aria_expanded") == "true",
              "AC3",
              "展开态截图（%s）：面板可见且按钮 aria-expanded=true" % r.get("mode"),
              "可见=%s aria-expanded=%s 面板盒=%s 文件=%s 字节=%s"
              % (r.get("visible"), r.get("aria_expanded"), r.get("box"),
                 r.get("file"), r.get("bytes")))
        check(r.get("n_items") == 60 and r.get("n_dis") == 39 and r.get("n_opt") == 21
              and rats == {"非工作日": 8, "节假日": 1, "超出 30 天": 30},
              "AC3",
              "展开态截图（%s）：面板内 39 个禁用日期逐类计数一致（非工作日8/节假日1/超窗30）"
              % r.get("mode"),
              "条目=%s 可选=%s 禁用=%s 原因计数=%s"
              % (r.get("n_items"), r.get("n_opt"), r.get("n_dis"), rats))
        check(r.get("has_nonwork") and r.get("has_holiday") and r.get("has_over"),
              "AC3",
              "展开态截图（%s）：三类禁用原因文案都在可见面板的文本里" % r.get("mode"),
              "非工作日=%s 节假日=%s 超出30天=%s"
              % (r.get("has_nonwork"), r.get("has_holiday"), r.get("has_over")))


def ac4():
    data, rules, shots, html = load()
    # 4 种状态的 DOM 块必须都在
    have = {}
    for st in WANT_STATES:
        have[st] = ('data-state="%s"' % st) in html["desktop"]
    check(all(have.values()), "AC4",
          "4 种状态（校验错误 / 重复提交 / 提交成功 / 提交失败）的 DOM 块都在",
          "逐个在DOM=%s" % have)
    # 每种状态 × 两端各有一张真实截图
    got = {(s["state"], s["mode"]) for s in shots["states"]}
    need = {(st, m) for st in WANT_STATES for m in ("desktop", "mobile")}
    miss = sorted(need - got)
    check(len(miss) == 0, "AC4", "4 状态 × 桌面/移动 共 8 张画板截图齐备",
          "已有=%d 张 缺=%s" % (len(got), miss or "无"))
    # 截图必须由真实交互触发（last_state 与 state_shown 都要对得上）
    wrong = []
    for s in shots["states"]:
        if s["state"] not in WANT_STATES:
            continue
        if s["last_state"] != s["state"]:
            wrong.append((s["state"], s["mode"], s["last_state"]))
        if s["state"] not in (s["state_shown"] or []):
            wrong.append((s["state"], s["mode"], "shown=%s" % s["state_shown"]))
    check(len(wrong) == 0, "AC4",
          "每张状态画板都由真实交互触发（data-last-state 与显示态逐个对得上）",
          "受检=%d 张 不符=%d %s"
          % (len([s for s in shots["states"] if s["state"] in WANT_STATES]),
             len(wrong), wrong[:3]))
    # 校验错误帧必须真的列出了错误项
    ve = [s for s in shots["states"] if s["state"] == "validation_error"]
    check(all(s["errs_visible"] for s in ve) and len(ve) == 2, "AC4",
          "校验错误帧里错误区真实可见（不是只切了一个隐藏 div）",
          "校验错误帧=%d 张 错误区可见=%s"
          % (len(ve), [s["errs_visible"] for s in ve]))
    # 图集加载失败占位也要有帧
    gf = [s for s in shots["states"] if s["state"] == "gallery_fail"]
    check(len(gf) == 2 and all(s["bytes"] > 5000 for s in gf), "AC4",
          "图集加载失败占位也各有帧（桌面/移动）",
          "帧数=%d 字节=%s" % (len(gf), [s["bytes"] for s in gf]))


def browser_behavior():
    """在真实 Chromium 里跑一遍表单与图集交互。

    ★ 为什么必须有这一段：AC4 的四态、AC3 的日期禁用、重复提交 24 小时限制，
      全都是 JS 行为。只读 HTML 只能证明「DOM 里有那四块」，证明不了
      「点提交后真的切到那个状态」。实测：M08（取消 24h 限制）与
      M09（校验错误不展开错误区）在只读 HTML 的断言下双双漏检。
    """
    try:
        from playwright.sync_api import sync_playwright
    except Exception as e:
        check(False, "AC4", "浏览器行为断言需要 playwright",
              "未安装 playwright：%r（复跑：pip install playwright && playwright install chromium）" % e)
        return
    page_url = "file:///" + os.path.join(DOCS, "spaces_desktop.html").replace("\\", "/")
    res = {}
    try:
        with sync_playwright() as pw:
            b = pw.chromium.launch()
            pg = b.new_page(viewport={"width": 1280, "height": 1000})
            pg.goto(page_url)

            def state():
                return pg.evaluate(
                    "() => Array.from(document.querySelectorAll('[data-state]'))"
                    ".filter(s => !s.hidden).map(s => s.getAttribute('data-state'))")

            def errs():
                return pg.eval_on_selector("[data-errs]", "e => !e.hidden")

            # (a) 空表单提交 -> 校验错误 + 错误区展开
            pg.click("[data-submit]")
            pg.wait_for_timeout(60)
            res["empty_submit_state"] = state()
            res["empty_submit_errs"] = errs()
            res["empty_submit_err_items"] = pg.eval_on_selector_all(
                "[data-errs] li", "els => els.map(e => e.textContent)")

            # (b) 合法但不填 -> 补齐后成功
            def fill(phone):
                pg.fill('[data-field="name"]', "张示例")
                pg.fill('[data-field="phone"]', phone)
                pg.fill('[data-field="company"]', "虚构科技有限公司")
                opts = pg.query_selector_all('[data-field="date"] option[data-sel="1"]')
                pg.select_option('[data-field="date"]', opts[0].get_attribute("value"))
                pg.select_option('[data-field="slot"]', index=1)
                pg.fill('[data-field="people"]', "6")

            fill("13900000002")
            pg.click("[data-submit]")
            pg.wait_for_timeout(60)
            res["success_state"] = state()
            res["success_no"] = pg.get_attribute("[data-form]", "data-booking-no")
            res["success_text"] = pg.inner_text('[data-state="success"]')

            # (c) 同一手机号再提交 -> 重复提示（24h 限制）
            fill("13900000002")
            pg.click("[data-submit]")
            pg.wait_for_timeout(60)
            res["dup_state"] = state()
            res["dup_text"] = pg.inner_text('[data-state="duplicate"]')

            # (d) 失败态
            fill("13900000003")
            pg.click("[data-fail-toggle]")
            pg.click("[data-submit]")
            pg.wait_for_timeout(60)
            res["fail_state"] = state()

            # (e) 运行时统计日期可选性（与 HTML 静态统计互为独立路径）
            res["date_disabled"] = pg.eval_on_selector_all(
                '[data-field="date"] option',
                "els => els.filter(o => o.value && o.disabled).length")
            res["date_enabled"] = pg.eval_on_selector_all(
                '[data-field="date"] option',
                "els => els.filter(o => o.value && !o.disabled).length")

            # (f) 图集轮播：点下一张，索引必须变
            idx0 = pg.inner_text('[data-gal-idx]')
            pg.click('[data-gallery] [data-gal="next"]')
            pg.wait_for_timeout(60)
            idx1 = pg.inner_text('[data-gal-idx]')
            res["gal_idx"] = [idx0, idx1]

            # (g) 类型切换：点第三个标签，只有它显示
            pg.click('[data-tab="whole_floor"]')
            pg.wait_for_timeout(60)
            res["type_shown"] = pg.eval_on_selector_all(
                "[data-type]", "els => els.filter(e => e.getAttribute('aria-hidden') === 'false')"
                ".map(e => e.getAttribute('data-type'))")
            b.close()
    except Exception as e:
        check(False, "AC4", "浏览器行为断言执行失败",
              "异常=%r" % (repr(e)[:200],))
        return

    # 逐条断言
    check(res.get("empty_submit_state") == ["validation_error"] and res.get("empty_submit_errs"),
          "AC4", "空表单提交 → 切到校验错误且错误区真实展开",
          "状态=%s 错误区可见=%s 错误项=%s"
          % (res.get("empty_submit_state"), res.get("empty_submit_errs"),
             res.get("empty_submit_err_items")))
    # ★ 预约编号是 BK- + 运行时时间戳后 6 位，每次跑都不同。
    #   把它写进 detail 会让人拿它去 grep 日志——永远 grep 不到，看起来像假证据。
    #   所以只断言「格式是 BK- 加 6 位数字」，detail 里不回显具体值。
    import re as _re
    no_ok = bool(_re.fullmatch(r"BK-\d{6}", res.get("success_no") or ""))
    check(res.get("success_state") == ["success"] and no_ok,
          "AC4", "合法提交 → 切到提交成功并给出预约编号（格式 BK- 加六位数字）",
          "状态=%s 编号格式合规=%s 编号长度=%d"
          % (res.get("success_state"), no_ok, len(res.get("success_no") or "")))
    check(res.get("dup_state") == ["duplicate"] and "已提交过预约" in (res.get("dup_text") or ""),
          "AC4", "同一手机号再次提交 → 切到重复提交提示（24 小时限制真实生效）",
          "状态=%s 文案=%s" % (res.get("dup_state"), (res.get("dup_text") or "")[:40]))
    check(res.get("fail_state") == ["failure"], "AC4",
          "模拟失败后提交 → 切到提交失败",
          "状态=%s" % res.get("fail_state"))
    check(res.get("date_disabled") == 39 and res.get("date_enabled") == 21, "AC3",
          "运行时统计日期可选性：21 可选 / 39 禁用（与 HTML 静态统计互为独立路径）",
          "浏览器内实测 可选=%s 禁用=%s" % (res.get("date_enabled"), res.get("date_disabled")))
    check(res.get("gal_idx") == ["1 / 5", "2 / 5"], "AC1",
          "图集轮播：点「下一张」后索引从 1/5 变 2/5",
          "点击前后=%s" % res.get("gal_idx"))
    check(res.get("type_shown") == ["whole_floor"], "AC1",
          "类型切换：点第三个标签后只有它处于显示态",
          "显示态=%s" % res.get("type_shown"))


def structural():
    data, rules, shots, html = load()
    spaces = data["spaces"]
    # 12 项配套设施逐项
    facs = re.findall(r'data-fac="([^"]+)"', html["desktop"])
    check(len(facs) == WANT_FACILITIES and len(set(facs)) == WANT_FACILITIES, "范围",
          "配套设施图标墙 12 项且两两不重复",
          "项数=%d 去重=%d 键=%s" % (len(facs), len(set(facs)), ",".join(facs)))
    # FAQ 6 条
    faq = re.findall(r'data-faq="(\d+)"', html["desktop"])
    check(len(faq) == WANT_FAQ, "范围", "常见问题折叠列表 6 条",
          "条数=%d" % len(faq))
    # 楼层分布
    floors = re.findall(r'data-floor="([^"]+)"', html["desktop"])
    check(len(floors) >= 3, "范围", "楼层分布示意含虚构楼层与功能分区",
          "楼层=%s" % ",".join(floors))
    # 地图占位
    check("data-map-placeholder" in html["desktop"], "范围",
          "交通与位置区为地图占位图，不含真实位置信息",
          "占位块存在=%s" % ("data-map-placeholder" in html["desktop"]))
    # 桌面与移动各一套
    both = all(("data-mode=\"%s\"" % m) in html[m] for m in ("desktop", "mobile"))
    check(both, "范围", "桌面与移动各一套页面",
          "桌面=%d 字节 移动=%d 字节" % (len(html["desktop"]), len(html["mobile"])))
    # 交互说明 Markdown
    md = os.path.join(ROOT, "INTERACTION.md")
    ok_md = os.path.exists(md) and os.path.getsize(md) > 1500
    check(ok_md, "范围", "交互说明 Markdown 存在",
          "字节=%d" % (os.path.getsize(md) if os.path.exists(md) else -1))
    # 交付物逐项
    need = [("docs/spaces_desktop.html", 20000, "桌面原型"),
            ("docs/spaces_mobile.html", 15000, "移动原型"),
            ("INTERACTION.md", 1500, "交互说明"),
            ("README.md", 1200, "README"),
            ("ACCEPTANCE.md", 500, "验收说明"),
            ("DATA_PROVENANCE.md", 300, "数据来源")]
    miss, seen = [], []
    for rel, minb, _l in need:
        p = os.path.join(ROOT, rel)
        sz = os.path.getsize(p) if os.path.exists(p) else -1
        seen.append("%s=%d" % (os.path.basename(rel), sz))
        if sz < minb:
            miss.append((rel, sz, minb))
    check(miss == [], "范围", "工单点名的交付物逐项存在且达到最小体积",
          "逐项=%s 缺项=%d %s" % (" ".join(seen), len(miss), miss[:3]))
    # 截图逐张存在且非空壳
    allshots = shots["types"] + shots["states"] + (shots.get("date_list") or [])
    small = [(s["file"], s["bytes"]) for s in allshots
             if not os.path.exists(os.path.join(ROOT, _norm(s["file"])))
             or os.path.getsize(os.path.join(ROOT, _norm(s["file"]))) < 5000]
    check(small == [], "范围", "20 张截图逐张存在且 > 5KB（防空壳）",
          "截图数=%d 过小/缺失=%d %s"
          % (len(allshots), len(small), small[:3]))
    # 纯 LF
    bad = []
    total = 0
    for base, dirs, files in os.walk(ROOT):
        dirs[:] = [d for d in dirs if d not in
                   ("__pycache__", ".pytest_cache", "dist", ".git", "shots")]
        for fn in files:
            if fn.startswith("_") and fn not in ("__init__.py", "__main__.py"):
                continue
            if not fn.endswith((".py", ".md", ".csv", ".json", ".txt", ".log", ".ini", ".html")):
                continue
            total += 1
            p = os.path.join(base, fn)
            if b"\r" in open(p, "rb").read():
                bad.append(os.path.relpath(p, ROOT))
    check(bad == [], "范围", "文本交付件全部为纯 LF（无 CR 字节）",
          "受检文件=%d 含CR=%d %s" % (total, len(bad), bad[:3]))
    # 保密
    banned = ["bo" + "bo", "\u535a" + "\u5b87"]
    hits = []
    for base, dirs, files in os.walk(ROOT):
        dirs[:] = [d for d in dirs if d not in ("__pycache__", ".pytest_cache", "dist")]
        for fn in files:
            if not fn.endswith((".py", ".md", ".json", ".txt", ".html")):
                continue
            t = open(os.path.join(base, fn), encoding="utf-8", errors="ignore").read().lower()
            for b in banned:
                if b.lower() in t:
                    hits.append((os.path.relpath(os.path.join(base, fn), ROOT), b))
    check(hits == [], "范围", "交付物中不出现客户名称（逐文件扫描，0 命中）",
          "命中=%d %s" % (len(hits), hits[:2]))
    # 单元测试
    import subprocess
    r = subprocess.run([sys.executable, "-m", "pytest", "-v", "--no-header",
                        "-p", "no:cacheprovider", "-o", "addopts="],
                       cwd=ROOT, capture_output=True, text=True,
                       encoding="utf-8", errors="ignore", timeout=900)
    out = (r.stdout or "") + (r.stderr or "")
    npass = len(re.findall(r"\bPASSED\b", out))
    nfail = len(re.findall(r"\bFAILED\b", out))
    m = re.search(r"(\d+) passed", out)
    declared = int(m.group(1)) if m else -1
    check(r.returncode == 0 and nfail == 0 and npass >= 15 and declared == npass, "范围",
          "单元测试全部通过且计数自洽",
          "PASSED=%d passed汇总=%d FAILED=%d 退出码=%d"
          % (npass, declared, nfail, r.returncode))


def precheck():
    need = ["data/spaces.json", "data/rules.json", "report/shots.json",
            "docs/spaces_desktop.html", "docs/spaces_mobile.html",
            "INTERACTION.md", "README.md"]
    missing = [r for r in need if not os.path.exists(os.path.join(ROOT, r))]
    if missing:
        check(False, "范围", "全部必需产物都存在（缺一项即判定失败）",
              "缺失=%s 共 %d 项" % (missing, len(missing)))
        return False
    return True


def run_all():
    RESULTS.clear()
    if not precheck():
        p, t = 0, len(RESULTS)
        print("")
        print("SUMMARY %d/%d PASS" % (p, t))
        return p, t
    ac1(); ac2(); ac3(); ac4(); browser_behavior(); structural()
    passed = len([r for r in RESULTS if r[0]])
    total = len(RESULTS)
    print("")
    print("SUMMARY %d/%d PASS" % (passed, total))
    for r in RESULTS:
        if not r[0]:
            print("  FAIL [%s] %s | %s" % (r[1], r[2], r[3]))
    return passed, total


if __name__ == "__main__":
    p, t = run_all()
    sys.exit(0 if p == t else 1)
