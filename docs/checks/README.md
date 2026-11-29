# 证据目录说明

| 文件 | 内容 |
| --- | --- |
| pytest-verbose.log | 全量 pytest 运行日志（接口用例 + Playwright 浏览器用例），含 `N passed` 与退出码 |
| clean-pytest.log | 从公开仓库匿名下载的干净副本运行结果 |
| ac-states.log | AC 逐条状态证据，固定字段 `AC | item | expected | actual | evidence` |
| states.json | 端到端走查时抓取的真实接口响应原件 |

`docs/screenshots/` 中：

| 文件 | 说明 |
| --- | --- |
| ac1-intention-midplatform.png / ac2-*.png / ac3-status-timeline.png | 依据 states.json 中真实接口响应渲染的状态快照 |
| e2e-ac1-mini-interested.png / e2e-ac1-mini-declined.png | Playwright 真实浏览器截图：小程序会员端意向状态 |
| e2e-ac2-contact-hidden.png / e2e-ac2-contact-shown.png | Playwright 真实浏览器截图：确认前隐藏、确认后展示联系方式 |
| e2e-ac3-workbench-scheduled.png / -held.png / -minutes.png | Playwright 真实浏览器截图：工作台撮合会 scheduled→held→纪要 |
