"""官网空间页原型的单元测试：渲染产物 + 日期规则 + 状态机。"""
from __future__ import annotations
import json
import os
import re
import sys
from datetime import date, timedelta

import pytest

_HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(_HERE)
sys.path.insert(0, ROOT)

from pkg.render import (BOOKING_STATES, PRICE_TEXT, load, page)  # noqa: E402


def _html(mode="desktop"):
    return open(os.path.join(ROOT, "docs", "spaces_%s.html" % mode),
                encoding="utf-8").read()


def _detail(html, key):
    m = re.search(r'<section class="detail" data-type="%s".*?</section>' % key,
                  html, re.S)
    assert m, "找不到 %s 的详情区块" % key
    return m.group(0)


# ---------- 结构与内容 ----------
def test_four_types_all_server_rendered():
    """四种类型的详情区必须都在 HTML 里（不依赖 JS 拼装）。"""
    h = _html()
    for k in ("open_desk", "private_office", "whole_floor", "event_space"):
        assert 'data-type="%s"' % k in h, k
        assert _detail(h, k), k


def test_type_details_differ_in_three_fields():
    """四个类型的名称、容量、服务清单必须两两不同。"""
    h = _html()
    caps, names, svcs = [], [], []
    for k in ("open_desk", "private_office", "whole_floor", "event_space"):
        b = _detail(h, k)
        caps.append(re.search(r"data-capacity>([^<]+)<", b).group(1))
        names.append(re.search(r'det-name">([^<]+)<', b).group(1))
        svcs.append(tuple(re.findall(r"<li>([^<]+)</li>", b)))
    assert len(set(caps)) == 4, caps
    assert len(set(names)) == 4, names
    assert len(set(svcs)) == 4, svcs


@pytest.mark.parametrize("key,name", [
    ("open_desk", "开放工位"), ("private_office", "独立办公室"),
    ("whole_floor", "整层定制"), ("event_space", "会议与活动场地"),
], ids=["open", "private", "floor", "event"])
def test_type_name_matches_work_order(key, name):
    assert re.search(r'det-name">([^<]+)<', _detail(_html(), key)).group(1) == name


def test_each_type_has_five_gallery_shots():
    h = _html()
    for k in ("open_desk", "private_office", "whole_floor", "event_space"):
        assert len(re.findall(r'class="shot"', _detail(h, k))) == 5, k


def test_facilities_twelve_unique():
    facs = re.findall(r'data-fac="([^"]+)"', _html())
    assert len(facs) == 12 and len(set(facs)) == 12


def test_faq_six():
    assert len(re.findall(r'data-faq="(\d+)"', _html())) == 6


def test_floors_present():
    floors = re.findall(r'data-floor="([^"]+)"', _html())
    assert len(floors) >= 3


def test_map_is_placeholder_only():
    h = _html()
    assert "data-map-placeholder" in h
    # 不得含真实地址特征
    for pat in (r"\d+\s*号", r"[\u4e00-\u9fa5]{2,}路", r"地铁", r"经度|纬度"):
        assert not re.search(pat, h), (pat, re.findall(pat, h)[:3])


# ---------- 价格 ----------
def test_price_text_present_four_times():
    h = _html()
    assert h.count(PRICE_TEXT) == 4


@pytest.mark.parametrize("pat", [r"¥\s*\d", r"￥\s*\d", r"\d+\s*元",
                                 r"\d+\s*/\s*月", r"\d+\s*/\s*天",
                                 r"价格\s*[:：]\s*\d", r"报价\s*[:：]\s*\d"])
def test_no_concrete_price(pat):
    for m in ("desktop", "mobile"):
        found = re.findall(pat, _html(m))
        assert not found, (m, pat, found[:3])


# ---------- 日期规则 ----------
def test_date_window_and_workday_rules():
    rules = json.load(open(os.path.join(ROOT, "data", "rules.json"), encoding="utf-8"))
    base = date.fromisoformat(rules["base_date"])
    span = rules["booking_window_days"]
    h = _html()
    ok = bad = 0
    for i in range(1, span + 31):
        d = base + timedelta(days=i)
        m = re.search(r'<option value="%s"([^>]*)>' % d.isoformat(), h)
        if not m:
            continue
        disabled = "disabled" in m.group(1)
        should_ok = (i <= span and d.isoweekday() in rules["workdays"]
                     and d.isoformat() not in rules["holidays"])
        if should_ok:
            ok += 1
            assert not disabled, "%s 应可选却被禁用" % d
        else:
            bad += 1
            assert disabled, "%s 应禁用却可选" % d
    # 60 个真实日期项（30 天窗口 + 30 天窗口外各 30 天）：21 可选 + 39 禁用
    # ★ 不用「40」：那是把「请选择日期」占位 option 也数进去了（我第一版就错在这里）
    assert ok == 21 and bad == 39, (ok, bad)


def test_boundary_day30_vs_day31():
    rules = json.load(open(os.path.join(ROOT, "data", "rules.json"), encoding="utf-8"))
    base = date.fromisoformat(rules["base_date"])
    h = _html()
    d30 = base + timedelta(days=30)
    d31 = base + timedelta(days=31)
    m30 = re.search(r'<option value="%s"([^>]*)>' % d30.isoformat(), h)
    m31 = re.search(r'<option value="%s"([^>]*)>' % d31.isoformat(), h)
    assert m30 and m31
    assert "disabled" not in m30.group(1), "第 30 天应可选"
    assert "disabled" in m31.group(1), "第 31 天应禁用"


def test_holiday_disabled():
    rules = json.load(open(os.path.join(ROOT, "data", "rules.json"), encoding="utf-8"))
    hol = rules["holidays"][0]
    m = re.search(r'<option value="%s"([^>]*)>' % hol, _html())
    assert m and "disabled" in m.group(1), hol


def test_base_date_is_monday():
    """基准日必须是周一，否则第 30/31 天边界可能落在周末、断言失去意义。"""
    rules = json.load(open(os.path.join(ROOT, "data", "rules.json"), encoding="utf-8"))
    assert date.fromisoformat(rules["base_date"]).isoweekday() == 1


# ---------- 四状态 ----------
@pytest.mark.parametrize("st", ["validation_error", "duplicate", "success", "failure"])
def test_four_states_in_dom(st):
    assert 'data-state="%s"' % st in _html()


def test_state_list_matches_work_order():
    keys = [k for k, _l, _n in BOOKING_STATES]
    for need in ("validation_error", "duplicate", "success", "failure"):
        assert need in keys


def test_gallery_fail_notice_present():
    h = _html()
    assert "data-gal-fail" in h
    assert "图集加载失败" in h


# ---------- 渲染幂等 ----------
def test_render_is_deterministic():
    data, rules = load()
    a = page(data["spaces"], data["facilities"], data["floors"], data["faq"], rules, "desktop")
    b = page(data["spaces"], data["facilities"], data["floors"], data["faq"], rules, "desktop")
    assert a == b
