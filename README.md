# clawhunt-2773-matchmaking-loop

会员空间平台 · 闭环三：**对接意向确认与撮合会记录**的端到端/接口层用例（虚构数据）。

本仓库可一键运行，覆盖订单三条验收标准（AC）：
1. 甲、乙两种意向状态（interested / declined）在中台接口中正确显示；
2. 双方确认前，小程序详情接口**不返回**对方联系方式字段（并含"确认后返回"的反向断言）；
3. 对接记录类型 `matchmaking_meeting`、状态 `scheduled -> held` 流转与双方企业时间线断言通过。

---

## 1. 依赖与运行环境

- Python 3.11+（实测 3.11.9）
- 依赖见 `requirements.txt`：FastAPI、uvicorn、httpx、pydantic v2、pytest
- 无需数据库、无需外网。所有数据为进程内虚构数据（企业甲 org=1001、企业乙 org=1002，电话为虚构号码 13800000001 / 13800000002）。

安装：

```
pip install -r requirements.txt
```

一键跑测试（仓库根目录）：

```
python -m pytest -v
```

预期输出：`7 passed`（详见 `docs/checks/pytest-verbose.log`；另有一份从公开仓库匿名下载的干净副本运行结果 `docs/checks/clean-pytest.log`，同样 `7 passed`、退出码 0）。

启动桩服务（可选，手动联调用；**主机与端口只从环境变量读取**）：

```
set APP_HOST=localhost
set APP_PORT=8000
python -m app
```

生成证据（接口状态快照 → 机器可读日志 + 截图：

```
python -m demo.capture_states      # 写 docs/checks/states.json 与 docs/checks/ac-states.log
python -m demo.render_screenshots  # 依据 states.json 渲染 docs/screenshots/*.png
```

## 2. 架构与接口

```
app/
  main.py            FastAPI 路由（中台接口 + 小程序详情接口）
  models.py          枚举与 DTO（IntentionState / RecordType / RecordStatus ...）
  store.py           进程内存储 + 状态机 + 时间线
  services/privacy.py 小程序详情接口的联系方式剥离（AC2）
  stubs/room_booking.py 会议室预订桩（见第 4 节对接点）
  config.py          仅从环境变量读取配置
tests/
  test_ac1_intention.py       AC1
  test_ac2_contact_hidden.py  AC2（含反向断言）
  test_ac3_meeting_timeline.py AC3
demo/
  capture_states.py   端到端走一遍并落证据
  render_screenshots.py 依据真实抓取的状态渲染截图
```

中台接口（回到中台）：
- `POST /api/v1/recommendations/{rec_id}/intention` —— 小程序意向 push 到中台
- `GET  /api/v1/recommendations/{rec_id}/intention` —— 中台读取意向状态（AC1）
- `POST /api/v1/meetings` —— 员工创建撮合会（AC3）
- `POST /api/v1/meetings/{id}/hold` —— scheduled -> held
- `POST /api/v1/meetings/{id}/minutes` —— 保存纪要 + 下一步（触发双方时间线各 +1）
- `GET  /api/v1/meetings/{id}` —— 读取对接记录

小程序接口：
- `GET /api/v1/mini/recommendations/{rec_id}?viewer_org_id=...` —— 详情，含联系方式门控（AC2）
- `GET /api/v1/mini/timeline?viewer_org_id=...` —— 会员企业时间线

## 3. 逐条 AC 复现（入口 / 操作 / 预期 / 证据）

| AC | 入口 | 操作 | 预期 | 证据文件 |
| --- | --- | --- | --- | --- |
| AC1 | `GET /api/v1/recommendations/{id}/intention` | 甲 push `interested`、乙 push `declined` | 甲=interested、乙=declined，乙 is_closed=true、close_reason=会员暂不考虑，工作台收到甲的意向通知 | `tests/test_ac1_intention.py`；`docs/checks/ac-states.log`（AC1 行）；`docs/screenshots/ac1-intention-midplatform.png` |
| AC2 | `GET /api/v1/mini/recommendations/{id}?viewer_org_id=...` | 确认前分别以甲、乙视角读取；建立撮合会后再读 | 确认前双方 payload 均无 `contact/contact_phone/contact_wechat/contact_email`；确认后各自可见对方 contact（反向断言） | `tests/test_ac2_contact_hidden.py`；`docs/checks/ac-states.log`（AC2 行）；`docs/screenshots/ac2-contact-hidden-before.png`、`ac2-contact-revealed-after.png` |
| AC3 | `POST /api/v1/meetings` → `/hold` → `/minutes` | 创建撮合会、置 held、保存纪要 | record_type=matchmaking_meeting；状态 scheduled -> held；纪要保存后甲乙时间线各 +1 | `tests/test_ac3_meeting_timeline.py`；`docs/checks/ac-states.log`（AC3 行）；`docs/screenshots/ac3-status-timeline.png` |

机器可读日志 `docs/checks/ac-states.log` 固定字段为 `AC | item | expected | actual | evidence`，由 `demo/capture_states.py` 用真实接口响应现算生成。

## 4. 会议室预订对接点（S3-RES 未就绪时用接口桩）

会议形式 `meeting_format=room` 时会调用会议室预订：

- 若设置环境变量 `ROOM_BOOKING_BASE_URL`，客户端向 `POST {ROOM_BOOKING_BASE_URL}/rooms/bookings` 发送 `{"room_id","scheduled_at"}`，读取返回的 `booking_ref`（超时由 `ROOM_BOOKING_TIMEOUT_SECONDS` 控制）。
- 若未配置上游（或上游异常），自动降级到本地桩 `app/stubs/room_booking.py`，返回形如 `STUB-ROOM-XXXXXXXX` 的确定性引用。
- `ROOM_BOOKING_MODE=stub` 可强制走桩。

对接点即 `app/stubs/room_booking.py` 的 `book_room(room_id, scheduled_at_iso)`：正式联调时替换 `ROOM_BOOKING_BASE_URL`，无需改调用方。

## 5. 关于 UI 自动化框架（如实说明边界）

订单建议框架为 `miniprogram-automator + Playwright + pytest`。本交付环境为无图形界面的沙箱，未安装微信开发者工具，也没有可用的浏览器运行时，因此：

- **已交付并实测通过的是 pytest + FastAPI `TestClient` 的接口层端到端用例**——这也是三条 AC 的确定性核心：意向枚举回流、联系方式门控、状态机与时间线，均在真实 HTTP 接口层断言。
- `miniprogram-automator` / Playwright 的接线点已就位：它们调用的正是上面的 `/api/v1/mini/*` 与 `/api/v1/recommendations/*` / `/api/v1/meetings/*` 接口；接入真实小程序或工作台前端后，同一套断言可直接复用。
- 截图 `docs/screenshots/*.png` 是**依据真实接口响应 `states.json` 渲染**的状态快照，不是手绘；相同数值另有 `docs/checks/ac-states.log` 文本证据。**未提供视频/真机录屏**，如实说明。

## 6. 数据与保密

- 全部为虚构测试数据；不含任何真实个人信息或企业信息；交付物中不出现客户名称。
- 配置与密钥仅从环境变量读取（`app/config.py`）；仓库不含账号/口令/内网地址。
