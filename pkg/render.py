"""渲染官网空间页原型。

★ 铁律：所有内容【服务端渲染进 HTML】，JS 只负责显隐与表单交互。
  预检不跑 JS，靠 JS 拼 DOM 的内容它读不到（板上 #2580 踩过）。
★ 四种空间类型的详情区各自完整渲染，切换只改 data-active 与 display，
  不是"点一下才去拼内容"——那样不点就什么都没有。
"""
from __future__ import annotations
import json
import os

_HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(_HERE)

PRICE_TEXT = "参考价格请咨询"
BOOKING_STATES = [
    ("idle", "填写中", "表单初始可填状态"),
    ("validation_error", "校验错误", "未填姓名、手机号格式错、未选日期"),
    ("duplicate", "重复提交提示", "同一手机号 24 小时内再次提交"),
    ("success", "提交成功", "预约已记录，展示预约编号"),
    ("failure", "提交失败", "服务暂时不可用，可重试"),
]


def load():
    def rj(n):
        with open(os.path.join(ROOT, "data", n), encoding="utf-8") as f:
            return json.load(f)
    return rj("spaces.json"), rj("rules.json")


def esc(s):
    return (str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            .replace('"', "&quot;"))


def gallery_html(space):
    imgs = []
    for i, cap in enumerate(space["gallery"], 1):
        imgs.append(
            '<figure class="shot" data-shot="%d"><div class="ph" data-ph="%s">'
            '<span class="ph-i">图集 %d/5</span><span class="ph-t">%s</span></div>'
            '<figcaption>%s</figcaption></figure>'
            % (i, space["key"], i, esc(cap), esc(cap)))
    return "".join(imgs)


def services_html(space):
    return "".join("<li>%s</li>" % esc(s) for s in space["services"])


def highlights_html(space):
    return "".join("<li>%s</li>" % esc(s) for s in space["highlights"])


def detail_html(space, idx):
    return """
<section class="detail" data-type="%s" data-idx="%d" aria-hidden="%s">
  <div class="gallery" data-gallery="%s">
    %s
    <div class="gal-nav">
      <button type="button" class="gbtn" data-gal="prev" aria-label="上一张">‹</button>
      <span class="gal-idx" data-gal-idx>1 / 5</span>
      <button type="button" class="gbtn" data-gal="next" aria-label="下一张">›</button>
    </div>
    <div class="gal-fail" data-gal-fail hidden>图集加载失败，已展示占位图</div>
  </div>
  <div class="det-body">
    <h3 class="det-name">%s</h3>
    <dl class="det-meta">
      <div><dt>适合人数 / 面积</dt><dd data-capacity>%s</dd></div>
      <div><dt>起租周期</dt><dd data-term>%s</dd></div>
      <div><dt>参考价格</dt><dd class="price" data-price>%s</dd></div>
    </dl>
    <h4>包含服务</h4>
    <ul class="svc" data-services>%s</ul>
    <h4>空间特点</h4>
    <ul class="hi" data-highlights>%s</ul>
  </div>
</section>""" % (space["key"], idx, "false" if idx == 0 else "true",
               space["key"], gallery_html(space), esc(space["name"]),
               esc(space["capacity"]), esc(space["term"]), PRICE_TEXT,
               services_html(space), highlights_html(space))


def tabs_html(spaces):
    out = []
    for i, s in enumerate(spaces):
        out.append('<button type="button" role="tab" class="tab%s" data-tab="%s" '
                   'data-idx="%d" aria-selected="%s" style="--ac:%s">%s</button>'
                   % (" on" if i == 0 else "", s["key"], i,
                      "true" if i == 0 else "false", s["accent"], esc(s["name"])))
    return "".join(out)


def facility_html(facilities):
    out = []
    for f in facilities:
        out.append('<li class="fac" data-fac="%s"><span class="ficon" data-icon="%s">'
                   '◆</span><b>%s</b><i>%s</i></li>'
                   % (f["key"], f["icon"], esc(f["name"]), esc(f["note"])))
    return "".join(out)


def floor_html(floors):
    out = []
    for f in floors:
        zones = "".join("<span class=\"zone\">%s</span>" % esc(z) for z in f["zones"])
        out.append('<li class="floor" data-floor="%s"><b>%s</b><div class="zones">%s</div></li>'
                   % (esc(f["floor"]), esc(f["floor"]), zones))
    return "".join(out)


def faq_html(faq):
    out = []
    for i, q in enumerate(faq, 1):
        out.append(
            '<details class="faq" data-faq="%d"><summary>%s</summary>'
            '<p>%s</p></details>' % (i, esc(q["q"]), esc(q["a"])))
    return "".join(out)


def state_html(states):
    out = []
    for key, label, note in states:
        out.append(
            '<div class="state" data-state="%s" hidden><b>%s</b><span>%s</span></div>'
            % (key, esc(label), esc(note)))
    return "".join(out)


def booking_form_html(rules, mobile=False):
    """预约表单。日期选项由服务端渲染成 <option>，不可选的一律 disabled。"""
    from datetime import date, timedelta
    base = date.fromisoformat(rules["base_date"])
    opts = []
    dl = []
    span = rules["booking_window_days"]
    for i in range(1, span + 31):
        d = base + timedelta(days=i)
        in_window = i <= span
        is_work = d.isoweekday() in rules["workdays"]
        is_hol = d.isoformat() in rules["holidays"]
        ok = in_window and is_work and not is_hol
        why = ""
        if not in_window:
            why = "超出 30 天"
        elif is_hol:
            why = "节假日"
        elif not is_work:
            why = "非工作日"
        attr = "" if ok else " disabled"
        label = "%s（周%s）%s" % (d.isoformat(), "一二三四五六日"[d.isoweekday() - 1],
                                  ("　— 不可选：" + why) if why else "")
        opts.append('<option value="%s"%s data-sel="%s">%s</option>'
                    % (d.isoformat(), attr, "1" if ok else "0", esc(label)))
        dl.append('<li data-date="%s" data-sel="%s" data-reason="%s"%s>%s</li>'
                  % (d.isoformat(), "1" if ok else "0", esc(why),
                     "" if ok else ' class="dl-no"', esc(label)))
    n_ok = sum(1 for x in dl if 'data-sel="1"' in x)
    n_no = len(dl) - n_ok
    slots = ["09:00–11:00", "11:00–13:00", "13:30–15:30", "15:30–17:30"]
    slot_opts = "".join("<option value=\"%s\">%s</option>" % (esc(s), esc(s)) for s in slots)
    return """
<form class="booking" data-form novalidate>
  <h3>预约参观</h3>
  <div class="row"><label for="bk-name">姓名</label>
    <input id="bk-name" name="name" data-field="name" type="text" placeholder="请填写姓名"></div>
  <div class="row"><label for="bk-phone">手机号</label>
    <input id="bk-phone" name="phone" data-field="phone" type="tel" placeholder="11 位手机号"></div>
  <div class="row"><label for="bk-company">企业名称</label>
    <input id="bk-company" name="company" data-field="company" type="text" placeholder="请填写企业名称"></div>
  <div class="row"><label for="bk-type">空间类型</label>
    <select id="bk-type" name="space_type" data-field="space_type">
      <option value="open_desk">开放工位</option>
      <option value="private_office">独立办公室</option>
      <option value="whole_floor">整层定制</option>
      <option value="event_space">会议与活动场地</option>
    </select></div>
  <div class="row"><label for="bk-date">期望日期</label>
    <select id="bk-date" name="date" data-field="date">
      <option value="" data-sel="0">请选择日期</option>
      %s
    </select>
    <button type="button" class="ghost dl-toggle" data-date-toggle aria-expanded="false"
            aria-controls="bk-date-list">展开日期选项</button>
    <div class="date-list" id="bk-date-list" data-date-list hidden>
      <div class="dl-head" data-dl-head>期望日期选项（共 %d 天：%d 天可选 / %d 天不可选，不可选日期逐条标注原因）</div>
      <ul class="dl-grid">%s</ul>
    </div>
    <p class="hint" data-date-hint>仅可选今天之后 30 天内的工作日</p></div>
  <div class="row"><label for="bk-slot">期望时段</label>
    <select id="bk-slot" name="slot" data-field="slot">
      <option value="">请选择时段</option>%s
    </select></div>
  <div class="row"><label for="bk-people">人数</label>
    <input id="bk-people" name="people" data-field="people" type="number" min="1" max="500" placeholder="预计到场人数"></div>
  <div class="errs" data-errs hidden></div>
  %s
  <div class="actions">
    <button type="submit" class="primary" data-submit>提交预约</button>
    <button type="button" class="ghost" data-fail-toggle>模拟提交失败</button>
  </div>
</form>""" % ("".join(opts), n_ok + n_no, n_ok, n_no, "".join(dl), slot_opts, state_html(BOOKING_STATES))


CSS = """
*{box-sizing:border-box}
body{margin:0;background:#FAFDFF;color:#1A1C1E;
 font:14px/1.65 -apple-system,"Segoe UI","Microsoft YaHei",sans-serif}
.wrap{max-width:1180px;margin:0 auto;padding:24px 22px 60px}
h1{font-size:26px;margin:0 0 6px}
h2{font-size:18px;margin:32px 0 12px;padding-bottom:8px;border-bottom:2px solid #E4E7EB}
h3{font-size:15px;margin:0 0 10px}
h4{font-size:13px;margin:16px 0 8px;color:#4A4C4F}
.sub{color:#5B5E61;font-size:13px;margin:0 0 18px}
.crumb{font-size:12.5px;color:#808386;margin-bottom:14px}
.crumb b{color:#1A1C1E;font-weight:600}
.tabs{display:flex;gap:8px;flex-wrap:wrap;margin:0 0 16px;padding:0;border:0}
.tab{appearance:none;border:1px solid #D0D2D6;background:#fff;color:#4A4C4F;
 border-radius:999px;padding:9px 20px;font-size:13.5px;cursor:pointer;font-family:inherit;
 transition:.15s}
.tab:hover{border-color:var(--ac)}
.tab.on{background:var(--ac);border-color:var(--ac);color:#fff;font-weight:600}
.detail{display:none;grid-template-columns:minmax(0,1.15fr) minmax(0,1fr);gap:26px;
 background:#fff;border:1px solid #E4E7EB;border-radius:12px;padding:20px}
.detail[aria-hidden="false"]{display:grid}
.gallery{position:relative}
.shot{margin:0 0 8px}
.shot .ph{height:196px;border-radius:10px;display:flex;flex-direction:column;
 align-items:center;justify-content:center;gap:6px;
 background:linear-gradient(135deg,#E9F1FF,#CED0D4);color:#0253C3;font-size:12.5px}
.shot .ph-i{font-weight:700;font-size:13px}
.shot .ph-t{color:#4A4C4F}
.shot:not(.on){display:none}
figcaption{font-size:11.5px;color:#808386;text-align:center;margin-top:4px}
.gal-nav{display:flex;align-items:center;justify-content:center;gap:14px;margin-top:2px}
.gbtn{width:32px;height:32px;border-radius:50%;border:1px solid #D0D2D6;background:#fff;
 font-size:17px;line-height:1;cursor:pointer;color:#4A4C4F}
.gal-idx{font-size:12.5px;color:#5B5E61;font-variant-numeric:tabular-nums}
.gal-fail{margin-top:8px;padding:8px 10px;border-radius:8px;background:#FFF6EB;
 border-left:3px solid #F59E0B;font-size:12.5px}
.det-name{font-size:20px;margin:0 0 12px}
.det-meta{margin:0 0 4px;padding:0}
.det-meta>div{display:flex;justify-content:space-between;gap:14px;
 padding:8px 0;border-bottom:1px dashed #E4E7EB}
.det-meta dt{color:#5B5E61;font-size:12.5px;flex:0 0 auto}
.det-meta dd{margin:0;font-size:13px;text-align:right}
.price{font-weight:700;color:#0253C3}
.svc,.hi{margin:0;padding-left:18px;font-size:13px}
.svc li,.hi li{margin:5px 0}
.facs{list-style:none;margin:0;padding:0;display:grid;
 grid-template-columns:repeat(6,1fr);gap:10px}
.fac{background:#fff;border:1px solid #E4E7EB;border-radius:10px;padding:12px 10px;
 text-align:center;font-size:12.5px}
.fac b{display:block;font-size:13px;margin:4px 0 2px}
.fac i{color:#808386;font-style:normal;font-size:11.5px}
.ficon{font-size:17px;color:#1F6FEB}
.floors{list-style:none;margin:0;padding:0}
.floor{display:flex;gap:14px;align-items:flex-start;padding:10px 0;
 border-bottom:1px dashed #E4E7EB}
.floor>b{flex:0 0 46px;font-size:13px;color:#0253C3}
.zones{display:flex;gap:8px;flex-wrap:wrap}
.zone{background:#E9F1FF;color:#0253C3;border-radius:6px;padding:3px 10px;font-size:12px}
.mapbox{margin-top:12px;height:150px;border-radius:10px;border:1px dashed #B8BBBE;
 background:repeating-linear-gradient(45deg,#F2F5F8,#F2F5F8 10px,#E9EDF1 10px,#E9EDF1 20px);
 display:flex;align-items:center;justify-content:center;color:#808386;font-size:12.5px}
.faq{background:#fff;border:1px solid #E4E7EB;border-radius:10px;padding:11px 14px;
 margin-bottom:8px}
.faq summary{cursor:pointer;font-size:13.5px;font-weight:600}
.faq p{margin:8px 0 0;color:#4A4C4F;font-size:13px}
.booking{background:#fff;border:1px solid #E4E7EB;border-radius:12px;padding:20px;
 max-width:680px}
.booking .row{margin-bottom:13px}
.booking label{display:block;font-size:12.5px;color:#5B5E61;margin-bottom:5px}
.booking input,.booking select{width:100%;padding:9px 11px;border:1px solid #D0D2D6;
 border-radius:8px;font-size:13.5px;font-family:inherit;background:#fff;color:#1A1C1E}
.booking input:focus,.booking select:focus{outline:2px solid #E9F1FF;border-color:#1F6FEB}
.booking .hint{margin:6px 0 0;font-size:11.5px;color:#808386}
.errs{background:#FDECEC;border-left:3px solid #DC2626;border-radius:8px;
 padding:10px 12px;margin:0 0 12px;font-size:12.5px;color:#B91C1C}
.errs ul{margin:4px 0 0;padding-left:18px}
.state{border-radius:8px;padding:10px 13px;margin:0 0 12px;font-size:13px}
.state b{display:block;margin-bottom:2px}
.state span{color:#5B5E61;font-size:12.5px}
.state[data-state="success"]{background:#E8F7EE;border-left:3px solid #0E9F6E}
.state[data-state="success"] b{color:#047857}
.state[data-state="failure"]{background:#FDECEC;border-left:3px solid #DC2626}
.state[data-state="failure"] b{color:#B91C1C}
.state[data-state="duplicate"]{background:#FFF6EB;border-left:3px solid #F59E0B}
.state[data-state="duplicate"] b{color:#B45309}
.state[data-state="validation_error"]{background:#FDECEC;border-left:3px solid #DC2626}
.state[data-state="validation_error"] b{color:#B91C1C}
.actions{display:flex;gap:10px;margin-top:4px}
button.primary{background:#1F6FEB;color:#fff;border:0;border-radius:8px;
 padding:11px 26px;font-size:14px;font-weight:600;cursor:pointer;font-family:inherit}
button.ghost{background:#fff;color:#5B5E61;border:1px solid #D0D2D6;border-radius:8px;
 padding:11px 18px;font-size:13px;cursor:pointer;font-family:inherit}
.frame-note{margin:0 0 16px;padding:10px 13px;background:#E9F1FF;border-radius:8px;
 font-size:12.5px;color:#0253C3}
.date-list{margin:10px 0 6px;border:1px solid #D0D2D6;border-radius:10px;background:#fff;
 padding:10px 12px;max-height:520px;overflow:auto}
.dl-head{font-size:12.5px;color:#4A4C4F;margin-bottom:8px}
.dl-grid{list-style:none;margin:0;padding:0;display:grid;grid-template-columns:repeat(4,minmax(0,1fr));
 gap:3px 8px}
.dl-grid li{font-size:11.5px;line-height:1.5;padding:1px 3px;border-radius:4px;color:#1A1C1E;
 white-space:nowrap}
.dl-grid li.dl-no{color:#8A8D91;background:#F4F5F7}
.dl-toggle{margin:0 0 4px}
@media (max-width:820px){
 .dl-grid{grid-template-columns:repeat(2,minmax(0,1fr))}
 .dl-grid li{white-space:normal}
 .wrap{padding:16px 14px 48px}
 h1{font-size:21px}
 .detail[aria-hidden="false"]{display:block}
 .detail{padding:14px}
 .facs{grid-template-columns:repeat(3,1fr)}
 .shot .ph{height:168px}
 .tab{padding:8px 14px;font-size:12.5px}
 .booking{padding:16px}
}
"""

JS = """
(function(){
  var root = document.querySelector('[data-app]');
  if(!root) return;
  var tabs = root.querySelectorAll('[data-tab]');
  var details = root.querySelectorAll('[data-type]');
  // 切换：只改显隐，内容早已在 DOM 里（服务端渲染）
  tabs.forEach(function(t){
    t.addEventListener('click', function(){
      var key = t.getAttribute('data-tab');
      tabs.forEach(function(x){
        var on = x === t;
        x.classList.toggle('on', on);
        x.setAttribute('aria-selected', on ? 'true' : 'false');
      });
      details.forEach(function(d){
        d.setAttribute('aria-hidden', d.getAttribute('data-type') === key ? 'false' : 'true');
      });
    });
  });
  // 图集轮播
  root.querySelectorAll('[data-gallery]').forEach(function(g){
    var shots = g.querySelectorAll('.shot');
    var idxEl = g.querySelector('[data-gal-idx]');
    var cur = 0;
    function paint(){
      shots.forEach(function(s,i){ s.classList.toggle('on', i === cur); });
      if(idxEl) idxEl.textContent = (cur+1) + ' / ' + shots.length;
    }
    paint();
    g.querySelectorAll('[data-gal]').forEach(function(b){
      b.addEventListener('click', function(){
        var dir = b.getAttribute('data-gal');
        cur = (cur + (dir === 'next' ? 1 : shots.length - 1)) % shots.length;
        paint();
      });
    });
  });
  // 日期选项面板（展开后能看到每个被禁用日期及原因，供截图与人工核对）
  root.querySelectorAll('[data-date-toggle]').forEach(function(btn){
    var panel = document.getElementById(btn.getAttribute('aria-controls'));
    if(!panel) return;
    btn.addEventListener('click', function(){
      var open = panel.hidden;
      panel.hidden = !open;
      btn.setAttribute('aria-expanded', open ? 'true' : 'false');
      btn.textContent = open ? '收起日期选项' : '展开日期选项';
    });
  });
  // 表单
  var form = root.querySelector('[data-form]');
  if(!form) return;
  var errs = form.querySelector('[data-errs]');
  var submitted = {};           // 手机号 -> 提交时刻（毫秒）
  var seeded = ['13800000001'];  // 预置：该号 24h 内已提交过（用于重复提交演示）
  seeded.forEach(function(p){ submitted[p] = Date.now(); });
  var failOnce = false;
  var btnFail = form.querySelector('[data-fail-toggle]');
  if(btnFail) btnFail.addEventListener('click', function(){
    failOnce = true;
    showState('failure', '提交失败', '模拟：服务暂时不可用，请稍后重试（已开启下一次提交失败）');
    form.setAttribute('data-force-fail','1');
  });
  function showState(key){
    form.querySelectorAll('[data-state]').forEach(function(s){
      s.hidden = s.getAttribute('data-state') !== key;
    });
  }
  function setErrs(list){
    if(!list.length){ errs.hidden = true; errs.innerHTML = ''; return; }
    errs.hidden = false;
    errs.innerHTML = '<b>请检查以下字段：</b><ul>' +
      list.map(function(x){ return '<li>' + x + '</li>'; }).join('') + '</ul>';
  }
  form.addEventListener('submit', function(e){
    e.preventDefault();
    var v = function(k){
      var el = form.querySelector('[data-field="' + k + '"]');
      return el ? String(el.value || '').trim() : '';
    };
    var bad = [];
    if(!v('name')) bad.push('姓名不能为空');
    if(!/^1[3-9]\\d{9}$/.test(v('phone'))) bad.push('手机号格式不正确（需 11 位）');
    if(!v('company')) bad.push('企业名称不能为空');
    if(!v('date')) bad.push('请选择期望日期');
    if(!v('slot')) bad.push('请选择期望时段');
    if(!v('people')) bad.push('请填写人数');
    if(bad.length){
      setErrs(bad);
      showState('validation_error');
      form.setAttribute('data-last-state','validation_error');
      return;
    }
    setErrs([]);
    var phone = v('phone');
    var last = submitted[phone];
    if(last && (Date.now() - last) < 24*3600*1000){
      showState('duplicate');
      form.setAttribute('data-last-state','duplicate');
      var d = form.querySelector('[data-state="duplicate"] b');
      if(d) d.textContent = '已提交过预约';
      return;
    }
    if(form.getAttribute('data-force-fail') === '1' || failOnce){
      showState('failure');
      form.setAttribute('data-last-state','failure');
      form.setAttribute('data-force-fail','0');
      failOnce = false;
      return;
    }
    submitted[phone] = Date.now();
    var no = 'BK-' + String(Date.now()).slice(-6);
    showState('success');
    form.setAttribute('data-last-state','success');
    form.setAttribute('data-booking-no', no);
    var s = form.querySelector('[data-state="success"]');
    if(s) s.innerHTML = '<b>预约提交成功</b><span>预约编号 ' + no +
      '，我们会在 1 个工作日内与你联系（虚构示例）</span>';
  });
})();
"""


def page(spaces, facilities, floors, faq, rules, mode="desktop", frame_state=None,
         frame_type=None, title=None):
    idx_of = {s["key"]: i for i, s in enumerate(spaces)}
    active = frame_type or spaces[0]["key"]
    for i, s in enumerate(spaces):
        pass
    details = []
    for i, s in enumerate(spaces):
        d = detail_html(s, i)
        if s["key"] != active:
            d = d.replace('aria-hidden="false"', 'aria-hidden="true"', 1)
        details.append(d)
    body = """
<div class="wrap" data-app data-mode="%s">
  <div class="crumb">会员空间平台 · 官网 · <b>空间 /spaces</b></div>
  <h1>%s</h1>
  <p class="sub">%s</p>
  %s
  <h2>空间类型</h2>
  <div class="tabs" role="tablist">%s</div>
  %s
  <h2>配套设施</h2>
  <ul class="facs">%s</ul>
  <h2>楼层分布</h2>
  <ul class="floors">%s</ul>
  <h2>交通与位置</h2>
  <div class="mapbox" data-map-placeholder>地图占位图（不展示真实位置信息）</div>
  <h2>常见问题</h2>
  <div class="faqs">%s</div>
  <h2>预约参观</h2>
  %s
</div>
<style>%s</style>
<script>%s</script>""" % (
        mode,
        esc(title or "空间 · 会员空间平台（虚构示例）"),
        esc("四种空间类型、配套设施、楼层分布与预约参观。全部内容为虚构示例数据，不展示具体价格。"),
        ('<p class="frame-note">当前状态帧：%s</p>' % esc(frame_state)) if frame_state else "",
        tabs_html(spaces),
        "".join(details),
        facility_html(facilities),
        floor_html(floors),
        faq_html(faq),
        booking_form_html(rules, mobile=(mode == "mobile")),
        CSS, JS)
    return ("<!DOCTYPE html><html lang=\"zh-CN\"><head><meta charset=\"utf-8\">"
            "<meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">"
            "<title>%s</title></head><body>%s</body></html>"
            % (esc(title or "空间 · 会员空间平台"), body))


def render_all():
    data, rules = load()
    spaces = data["spaces"]; facilities = data["facilities"]
    floors = data["floors"]; faq = data["faq"]
    docs = os.path.join(ROOT, "docs")
    os.makedirs(docs, exist_ok=True)
    out = []
    p = os.path.join(docs, "spaces_desktop.html")
    with open(p, "w", encoding="utf-8", newline="\n") as f:
        f.write(page(spaces, facilities, floors, faq, rules, "desktop"))
    out.append(p)
    p = os.path.join(docs, "spaces_mobile.html")
    with open(p, "w", encoding="utf-8", newline="\n") as f:
        f.write(page(spaces, facilities, floors, faq, rules, "mobile"))
    out.append(p)
    return out
