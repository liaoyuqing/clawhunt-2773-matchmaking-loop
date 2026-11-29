# clawhunt-2773-matchmaking-loop

会员空间平台 · 闭环三：**对接意向确认与撮合会记录**的端到端用例（虚构数据）。

本仓库覆盖订单三条验收标准（AC），并同时提供**接口层 pytest 用例**与**真实浏览器 Playwright 端到端用例**：
1. 甲、乙两种意向状态（interested / declined）在中台接口与小程序页正确显示；
2. 双方确认前，小程序详情接口/页面**不返回、不展示**对方联系方式字段（并含"确认后返回/展示"的反向断言）；
3. 对接记录类型 `matchmaking_meeting`、状态 `scheduled -> held` 流转与双方企业时间线断言通过。

---

## 1. 依赖与运行环境

- Python 3.11+（实测 3.11.9）
- `requirements.txt`：FastAPI、uvicorn、httpx、pydantic v2、pytest、playwright
- 浏览器：Playwright 自带 Chromium（首次需 `python -m playwright install chromium`）
- 小程序端到端（可选）：Node.js + 微信开发者工具 + `miniprogram-automator`
- 无需数据库、无需外网。数据全为进程内虚构数据（企业甲 org=1001、企业乙 org=1002，电话为虚构号码 13800000001 / 13800000002）。

安装：

```
pip install -r requirements.txt
python -m playwright install chromium
```

一键跑全部用例（接口 + 浏览器）：

```
python -m pytest -v
```

预期输出：`10 passed`（详见 `docs/checks/pytest-verbose.log`；另有从公开仓库匿名下载的干净副本运行结果 `docs/checks/clean-pytest.log`，同样全部通过、退出码 0）。

启动桩服务（可选，手动联调 / 跑小程序端到端时用；**主机与端口只从环境变量读取**）：

```
set APP_PORT=8000
python -m app   # 监听地址可选：需要时再设置 APP_HOST 环境变量
```

重新生成证据：

```
python -m demo.capture_states       # 接口状态 -> docs/checks/states.json 与 ac-states.log
python -m demo.render_screenshots   # 依据 states.json 渲染状态快照
python -m demo.capture_playwright   # 真实浏览器截图 -> docs/screenshots/e2e-*.png
```

## 2. 架构与接口

```
app/
  main.py              FastAPI 路由（中台接口 + 小程序详情接口 + 前端页面）
  webapp.py            前端页面（/mini 会员端、/workbench 员工工作台）
  models.py            枚举与 DTO（IntentionState / RecordType / RecordStatus ...）
  store.py             进程内存储 + 状态机 + 时间线
  services/privacy.py  小程序详情接口的联系方式剥离（AC2）
  stubs/room_booking.py 会议室预订桩（见第 4 节对接点）
  config.py            仅从环境变量读取配置
tests/
  test_ac1_intention.py        AC1（接口层）
  test_ac2_contact_hidden.py   AC2（接口层，含反向断言）
  test_ac3_meeting_timeline.py AC3（接口层）
  test_e2e_playwright.py       真实浏览器端到端（AC1/AC2/AC3 前端展示）
demo/
  capture_states.py     接口层走查落证据
  render_screenshots.py 渲染状态快照
  capture_playwright.py 真实浏览器截图
miniprogram/            微信原生小程序测试夹具（miniprogram-automator 驱动）
tests_e2e/miniprogram_e2e.mjs 小程序端到端脚本
```

中台接口（回流中台）：
- `POST /api/v1/recommendations/{rec_id}/intention` —— 小程序意向 push 到中台
- `GET  /api/v1/recommendations/{rec_id}/intention` —— 中台读取意向状态（AC1）
- `POST /api/v1/meetings` —— 员工创建撮合会（AC3）
- `POST /api/v1/meetings/{id}/hold` —— scheduled -> held
- `POST /api/v1/meetings/{id}/minutes` —— 保存纪要 + 下一步（触发双方时间线各 +1）
- `GET  /api/v1/meetings/{id}` —— 读取对接记录

小程序接口与页面：
- `GET /api/v1/mini/recommendations/{rec_id}?viewer_org_id=...` —— 详情，含联系方式门控（AC2）
- `GET /api/v1/mini/timeline?viewer_org_id=...` —— 会员企业时间线
- `GET /mini` —— 会员端页面（真实浏览器驱动）
- `GET /workbench` —— 员工工作台页面

## 3. 逐条 AC 复现（入口 / 操作 / 预期 / 证据）

| AC | 入口 | 操作 | 预期 | 证据文件 |
| --- | --- | --- | --- | --- |
| AC1 | 中台接口 `GET /recommendations/{id}/intention`；小程序页 `/mini` | 甲点「感兴趣」、乙点「暂不考虑」 | 甲=interested、乙=declined；乙 is_closed=true、close_reason=会员暂不考虑；工作台收到甲的通知 | `tests/test_ac1_intention.py`、`tests/test_e2e_playwright.py::test_e2e_ac1_intention_shown_in_ui`；`docs/checks/ac-states.log`；`docs/screenshots/e2e-ac1-mini-interested.png`、`e2e-ac1-mini-declined.png` |
| AC2 | 接口 `GET /mini/recommendations/{id}`；页面 `/mini` | 确认前甲/乙视角读取；工作台建立撮合会后再次读取 | 确认前 payload 与页面均无/不显示对方 contact 等字段；确认后各自可见对方 contact（反向断言） | `tests/test_ac2_contact_hidden.py`、`tests/test_e2e_playwright.py::test_e2e_ac2_contact_hidden_then_shown_in_ui`；`docs/screenshots/e2e-ac2-contact-hidden.png`、`e2e-ac2-contact-shown.png` |
| AC3 | `/workbench`；接口 `POST /meetings`→`/hold`→`/minutes` | 创建撮合会、标记已举行、保存纪要 | record_type=matchmaking_meeting；scheduled→held；纪要保存后甲乙时间线各 +1 | `tests/test_ac3_meeting_timeline.py`、`tests/test_e2e_playwright.py::test_e2e_ac3_status_flow_and_timeline_in_ui`；`docs/screenshots/e2e-ac3-workbench-scheduled.png`、`-held.png`、`-minutes.png`；`docs/screenshots/ac3-status-timeline.png` |

机器可读日志 `docs/checks/ac-states.log` 固定字段 `AC | item | expected | actual | evidence`，由 `demo/capture_states.py` 用真实接口响应现算生成。截图为 Playwright 真实浏览器渲染（`demo/capture_playwright.py`）与依据真实接口响应渲染的状态快照（`demo/render_screenshots.py`）。

## 4. 会议室预订对接点（S3-RES 未就绪时用接口桩）

会议形式 `meeting_format=room` 时会调用会议室预订：

- 若设置环境变量 `ROOM_BOOKING_BASE_URL`，客户端向 `POST {ROOM_BOOKING_BASE_URL}/rooms/bookings` 发送 `{"room_id","scheduled_at"}`，读取返回的 `booking_ref`（超时由 `ROOM_BOOKING_TIMEOUT_SECONDS` 控制）。
- 若未配置上游（或上游异常），自动降级到本地桩 `app/stubs/room_booking.py`，返回形如 `STUB-ROOM-XXXXXXXX` 的确定性引用。
- `ROOM_BOOKING_MODE=stub` 可强制走桩。

对接点即 `app/stubs/room_booking.py` 的 `book_room(room_id, scheduled_at_iso)`：正式联调时替换 `ROOM_BOOKING_BASE_URL`，无需改调用方。

## 5. 测试框架与边界（如实说明）

订单建议框架为 `miniprogram-automator + Playwright + pytest`。本仓库三者都有真实落地产物：

- **pytest（接口层，已实测通过）**：`tests/test_ac1..ac3`，用 FastAPI `TestClient` 在真实 HTTP 接口层断言三条 AC 的确定性核心。
- **Playwright（真实浏览器，已实测通过）**：`tests/test_e2e_playwright.py`，headless Chromium 启动本地 uvicorn 服务，真实驱动 `/mini` 与 `/workbench` 页面完成点击、状态流转与截图。
- **miniprogram-automator（小程序夹具，需本机微信开发者工具）**：`miniprogram/` 为微信原生小程序夹具，`tests_e2e/miniprogram_e2e.mjs` 用 `miniprogram-automator` 驱动。**本交付沙箱未安装微信开发者工具、无法启动小程序运行时**，因此该脚本在本沙箱未实际执行；未设置 `WX_DEVTOOLS_CLI` 时脚本以退出码 2 明确报出环境缺口（不伪造通过）。接入装有开发者工具的环境后按第 1 节命令即可运行。

综上：三条 AC 均有**可一键复现且已实测全绿的 pytest 断言 + Playwright 真实浏览器用例**作为证据；小程序自动化脚本已就绪但受沙箱缺少微信开发者工具限制，未在本环境执行，已如实标注。

## 6. 数据与保密

- 全部为虚构测试数据；不含任何真实个人信息或企业信息；交付物中不出现客户名称。
- 配置与密钥仅从环境变量读取（`app/config.py`、`miniprogram/pages/detail/detail.js` 由启动参数注入）；仓库不含账号/口令/内网地址。
