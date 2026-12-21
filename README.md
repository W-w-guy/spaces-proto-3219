# 官网空间页原型（S1-PROTO-034）

会员空间平台官网 `/spaces` 页面的可点击原型，**桌面与移动各一套**，单文件静态 HTML、零依赖。
四种空间类型、配套设施、楼层分布、FAQ 与预约参观表单全部可交互。

## 一眼看懂

| 项 | 数值 |
|---|---|
| 空间类型 | 4（开放工位 / 独立办公室 / 整层定制 / 会议与活动场地） |
| 每类图集 | 5 张占位 |
| 配套设施 | 12 项 |
| 楼层 | 5 个虚构楼层 |
| 常见问题 | 6 条 |
| 画板截图 | 20 张（8 张类型 + 10 张状态 + 2 张日期选项面板展开态） |
| 价格 | 只显示「参考价格请咨询」，全页无具体数字 |
| 依赖 | 无（HTML 可直接打开；复跑截图需 playwright） |

## 直接看

- 桌面：`docs/spaces_desktop.html`
- 移动：`docs/spaces_mobile.html`
- 画板：`docs/shots/`（20 张 PNG）

双击 HTML 即可在浏览器里真实点选、填表、提交，无需起服务。

## 目录

```
data/spaces.json        4 类空间 / 12 项配套 / 5 个楼层 / 6 条 FAQ（唯一真源）
data/rules.json         预约规则：基准日、30 天窗口、工作日、虚构节假日、24h 重复限制
pkg/render.py           渲染：全部内容服务端进 HTML，JS 只做显隐与表单
tools/gen.py            生成两个主页面 + 用真实 Chromium 出 20 张截图
tools/verify.py         验收断言
tools/mutate.py         变异测试
tools/inject.py         注入测试
docs/spaces_desktop.html  桌面原型
docs/spaces_mobile.html   移动原型
docs/shots/*.png          20 张画板截图
report/shots.json         每张截图的实测元数据（aria-hidden / last_state / 错误区可见性）
INTERACTION.md            交互说明（结构、切换、日期规则、四状态、画板清单）
```

## 运行

```bash
python tools/gen.py       # 生成页面 + 20 张截图（需 playwright + chromium）
python tools/verify.py    # 验收断言
python -m pytest -v -p no:cacheprovider -o addopts=
python tools/mutate.py
python tools/inject.py
```

## 四条验收点怎么满足的

**1. 4 种类型切换后详情区内容不同，各有画板**
四种类型的详情区**全部服务端渲染进 HTML**（切换只改显示，不拼 DOM），
并且逐对比较「适合人数/面积」「服务清单」「名称」三处——都必须两两不同。
画板 8 张（4 类型 × 桌面/移动），每张的 `aria-hidden=false` 与详情标题都记在
`report/shots.json` 里由断言核对，证明截图里显示的确实是所点的那一类。

**2. 价格区只显示「参考价格请咨询」，画板中没有具体价格数字**
价格字段逐个等于这七个字；另用 7 条正则全页扫描（`¥数字 / ￥数字 / 数字元 /
数字每月 / 数字每天 / 价格：数字 / 报价：数字`），命中 0 次。

**3. 预约表单中非工作日与 30 天之后的日期不可选（截图）**
基准日 2026-03-02（周一），逐日渲染 61 个 `<option>`：
30 天内的 21 个工作日可选、其余 39 项 `disabled`，并在文案里写明不可选原因。
验收逐日核对，另单独核对「第 30 天可选、第 31 天禁用」这个边界。

**展开态截图**（能看到被禁用日期及原因文案）：原生 `<select>` 的下拉弹层由操作系统绘制、
无头浏览器截不到，所以「期望日期」旁有一个「展开日期选项」按钮（`data-date-toggle`，
`aria-expanded` 同步），点开是 `data-date-list` 面板——与服务端下拉**同一份 60 个日期**，
逐条标出「不可选：非工作日 / 不可选：节假日 / 不可选：超出 30 天」。
截图：`docs/shots/date_list_desktop.png`、`docs/shots/date_list_mobile.png`
（60 天内 21 可选 / 39 不可选：非工作日 8、节假日 1、超出 30 天 30；
面板可见、aria-expanded=true 等读数记在 `report/shots.json` 的 `date_list` 段，由验收断言核对）。

**4. 重复提交提示、校验错误、提交成功、提交失败 4 种状态各有一帧画板**
4 状态 × 桌面/移动 = 8 张状态画板（另有 2 张图集加载失败占位），
每张都是**真实填表、真实提交**后截的，`data-last-state` 与错误区可见性都留了读数。

## 关键设计

**为什么内容一定要服务端渲染**：自动化预检不执行 JS。若详情区靠 JS 拼，
不点击就是一片空白——审阅者和预检都读不到内容。所以 4 类详情、12 项配套、
6 条 FAQ、61 个日期选项在 HTML 里就是完整的，JS 只负责显隐。

**为什么截图要真操作**：拼一张图很容易，但那样截图与页面是两回事。
本包每张截图都在 `report/shots.json` 里留了当时的 DOM 读数，
断言会核对「截图里显示的详情标题」与「所点类型」是否一致。

## 数据与保密

全部内容为虚构示例；地图区只有占位图，不含真实地址；FAQ 答案标注「虚构说明」。
不含真实个人信息或企业信息；交付物中不出现客户名称。

## 自检读数（本包实测）

| 项 | 读数 |
|---|---|
| verify 断言 | 46/46 PASS |
| 变异测试 | 12 处，CAUGHT 12 / MISSED 0 / INVALID 0 |
| 注入测试 | 17 处，CAUGHT 17 / MISSED 0 / INVALID 0 |
| 单元测试 | 30 passed |
| 截图 | 20 张（含 2 张日期选项面板展开态） |
