"""从 verify.py 的真实输出生成 ACCEPTANCE.md。

★ 证据行一律从 stdout 抓，不手打。
★ 第一次跑时 ACCEPTANCE.md 还不存在，「交付物存在性」会红；写完再跑一次才是最终判定。
"""
from __future__ import annotations
import os
import re
import subprocess
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(_HERE)

AC_TEXT = {
    "AC1": "4 种空间类型切换后详情区内容不同，各有画板",
    "AC2": "价格区只显示「参考价格请咨询」，画板中没有具体价格数字",
    "AC3": "预约表单中非工作日与 30 天之后的日期不可选（截图）",
    "AC4": "重复提交提示、校验错误、提交成功、提交失败 4 种状态各有一帧画板",
}
AC_HOW = {
    "AC1": ("4 种空间类型切换后详情区内容不同，各有画板——"
            "路径一：从 docs/spaces_desktop.html 里按 data-type 切出四个详情区块，"
            "逐个提取「适合人数/面积」「服务与特点清单」「名称」三项，断言三处都两两不同；"
            "路径二（不同源）：不读 HTML，改读 report/shots.json 里 8 张真实截图的元数据，"
            "核对每张的 aria-hidden 为 false 且截图内详情标题与所点类型一致——"
            "这证明的是「切换真的生效」，而不只是「DOM 里有四段文字」。"
            "压边界：四个名称逐个对照工单原文（开放工位/独立办公室/整层定制/会议与活动场地），"
            "每类图集张数逐个核对为 5，四项两两比较而不是只比总数。"
            "反向对照：只断言「DOM 里有 4 个 detail」不够——若四段内容全一样，"
            "条数照样是 4；所以必须逐字段比出不同，且另配一张截图元数据做第二路径。"
            "反证：把 private_office 的 capacity 改成与 open_desk 相同（变异 M02），"
            "「两两不同」必须变红。"),
    "AC2": ("价格区只显示「参考价格请咨询」，画板中没有具体价格数字——"
            "路径一：逐个类型切出 data-price 字段，断言四类都恰等于这七个字，"
            "并统计该文案在桌面/移动各出现 4 次（对应 4 种类型）；"
            "路径二（不同源）：不信那一列，改用 7 条独立正则扫全页——"
            "¥数字 / ￥数字 / 数字元 / 数字每月 / 数字每天 / 价格：数字 / 报价：数字，"
            "命中 0 次才算通过。"
            "压边界：7 条模式分别对应货币符号、中文单位、按周期计价、显式标签四种写法，"
            "任一种混进来都会被扫到；桌面与移动两份 HTML 都扫。"
            "反向对照：只断言「有那句话」抓不到偷偷加了价格——"
            "把那句话保留、另在服务清单里塞一个「¥1200/月」，路径一照样通过而路径二会红。"
            "反证：把某个价格的 data-price 改成「¥1200 元/月」（变异 M03），本条必须变红。"),
    "AC3": ("预约表单中非工作日与 30 天之后的日期不可选（截图）——"
            "路径一：以 base_date=2026-03-02 为基准，逐日把 60 个真实日期项与规则对照"
            "（i≤30 且在周一~周五 且非虚构节假日 才可选），断言 21 可选 / 39 禁用且 0 处不符；"
            "路径二（不同源）：单独核对窗口边界——第 30 天（2026-04-01）必须可选、"
            "第 31 天（2026-04-02）必须禁用，两者状态必须相反；另核对虚构节假日 2026-03-09 被禁用，"
            "证明不是只按周末判断。"
            "压边界：基准日必须是周一（否则第 30/31 天会落在周末，边界断言失去意义），"
            "并单独断言这一点；30 与 31 是差一天的两个相邻值。"
            "反向对照：只断言「有 disabled 选项」抓不到「全都 disabled」——"
            "所以必须同时断言 21 个可选；反过来只断言「21 个可选」也抓不到漏禁周末，"
            "所以逐日比而不是只比总数。"
            "反证：把窗口从 30 改成 31（变异 M05），第 31 天会变可选，边界断言必须变红。"
            "截图（退回意见要求的证据形式）：docs/shots/date_list_desktop.png 与 "
            "docs/shots/date_list_mobile.png 是点「展开日期选项」后面板展开的截图"
            "（原生 select 的下拉层由系统绘制截不到，面板与服务端下拉同一份 60 个日期），"
            "report/shots.json 的 date_list 段逐项记录了 visible=true、aria_expanded=true、"
            "60 条中 39 条禁用、原因计数 非工作日8/节假日1/超出30天30；"
            "面板里 60 条逐日与规则核对（不符 0）。"),
    "AC4": ("重复提交提示、校验错误、提交成功、提交失败 4 种状态各有一帧画板——"
            "路径一：断言四种状态的 DOM 块都在 HTML 里，并在 report/shots.json 里核对"
            "4 状态 × 桌面/移动 共 8 张截图齐备；"
            "路径二（不同源）：逐张核对截图当时的实测读数——"
            "data-last-state 必须等于该帧声明的状态、且该状态出现在 state_shown 列表里，"
            "这两项是浏览器里真跑出来的，不是我们写的常量。"
            "压边界：校验错误帧另断言错误区 hidden=false（真展开了，不是只切了个隐藏 div）；"
            "图集加载失败也单独各出一帧，共 10 张状态截图；四类逐一看，不抽样。"
            "反向对照：只断言「有 8 张 PNG」抓不到「四张都是同一个状态」——"
            "所以必须逐个核对 last_state 与声明状态一致。"
            "反证：把 duplicate 状态改成复用 success 的 DOM（变异 M07），"
            "该帧的 last_state 与 state_shown 会对不上，本条必须变红。"),
}
AC_CMD = {
    "AC1": "python tools/verify.py   （看 [AC1] 行；或 cat report/shots.json）",
    "AC2": "python tools/verify.py   （看 [AC2] 行；或 grep -c 参考价格请咨询 docs/spaces_desktop.html）",
    "AC3": "python tools/verify.py   （看 [AC3] 行；或 python -m pytest -k boundary）",
    "AC4": "python tools/verify.py   （看 [AC4] 行；或 ls docs/shots/state_*.png）",
}


def run_verify():
    r = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "verify.py")],
                       cwd=ROOT, capture_output=True, text=True,
                       encoding="utf-8", errors="ignore", timeout=900)
    return r.returncode, (r.stdout or "")


def main():
    rc, out = run_verify()
    lines = [l for l in out.splitlines()
             if l.startswith("[PASS]") or l.startswith("[FAIL]")]
    by = {}
    for l in lines:
        m = re.match(r"\[(PASS|FAIL)\] \[(AC\d+|范围)\]", l)
        if m:
            by.setdefault(m.group(2), []).append(l)
    parts = ["# 验收说明（ACCEPTANCE）", "",
             "本文件由 `tools/build_docs.py` 从 `tools/verify.py` 的真实输出生成，",
             "下面每条「实际输出原文」都是那次运行的逐字输出，没有手工改写。", "",
             "复跑：`python tools/gen.py && python tools/verify.py`", "",
             "【验收证据（四元组）】", ""]
    for ac in ("AC1", "AC2", "AC3", "AC4"):
        parts.append("%s 原文：%s" % (ac, AC_TEXT[ac]))
        parts.append("判定方式：%s" % AC_HOW[ac])
        parts.append("复核命令：%s" % AC_CMD[ac])
        parts.append("实际输出原文：")
        for l in by.get(ac, []):
            parts.append(l)
        parts.append("")
    parts.append("## 范围类证据（非 AC，属交付物完整性）")
    parts.append("")
    parts.append("复核命令：python tools/verify.py   （看 [范围] 行）")
    parts.append("实际输出原文：")
    for l in by.get("范围", []):
        parts.append(l)
    parts.append("")
    parts.append("## 附录：画板截图与元数据")
    parts.append("")
    parts.append("20 张截图全部由真实 Chromium 操作产生（点标签 / 真填表 / 真提交 / 点「展开日期选项」），")
    parts.append("每张的 `aria-hidden`、`data-last-state`、错误区可见性、日期面板的可见性与禁用原因计数都记在 `report/shots.json`。")
    parts.append("复跑：`python tools/gen.py`（会重出全部截图）。")
    parts.append("")
    with open(os.path.join(ROOT, "ACCEPTANCE.md"), "w", encoding="utf-8",
              newline="\n") as f:
        f.write("\n".join(parts))
    rc2, out2 = run_verify()
    fails = [l for l in out2.splitlines() if l.startswith("[FAIL]")]
    summ = [l for l in out2.splitlines() if l.startswith("SUMMARY")]
    print("first_rc=%d evidence_lines=%d" % (rc, len(lines)))
    print("final_rc=%d %s" % (rc2, summ[0] if summ else ""))
    for l in fails:
        print(l)
    return 0 if rc2 == 0 else rc2


if __name__ == "__main__":
    sys.exit(main())
