/**
 * miniprogram-automator 端到端用例（真实微信开发者工具驱动）。
 *
 * 前置：
 *   1) 本机安装并登录微信开发者工具，设置 -> 安全设置 打开「服务端口」与「CLI/HTTP 调用」；
 *   2) 设置环境变量 WX_DEVTOOLS_CLI 指向 cli.bat（例如 <安装目录>\cli.bat），仅从环境变量读取；
 *   3) 先启动桩服务（README 第 1 节），得到 API_BASE 环境变量（形如 http://<host>:<port>）；
 *   4) cd miniprogram && npm install
 *
 * 运行：WX_DEVTOOLS_CLI=... API_BASE=... npm run test:mp
 *
 * 若未检测到微信开发者工具（无 WX_DEVTOOLS_CLI 或无法连接），本脚本会明确报出
 * 环境缺口并以退出码 2 结束——不伪造通过。此时请以 tests/test_e2e_playwright.py 的
 * 真实浏览器用例 + pytest 接口用例作为可复现证据（见 README 第 5 节）。
 */
import automator from "miniprogram-automator";

const CLI = process.env.WX_DEVTOOLS_CLI || "";
const API_BASE = process.env.API_BASE || "";

function fail(msg, code = 1) {
  console.error("[MP-E2E] " + msg);
  process.exit(code);
}

async function main() {
  if (!CLI) fail("未设置 WX_DEVTOOLS_CLI，无法定位微信开发者工具 CLI。", 2);
  if (!API_BASE) fail("未设置 API_BASE（桩服务地址，仅从环境变量读取）。", 2);

  const projectPath = new URL("../", import.meta.url).pathname.replace(/^\/([A-Za-z]:)/, "$1");
  let miniProgram;
  try {
    miniProgram = await automator.connect({ wsEndpoint: undefined, cliPath: CLI }).catch(async () => {
      return await automator.launch({ cliPath: CLI, projectPath });
    });
  } catch (e) {
    fail("无法连接微信开发者工具（服务端口未开启或未登录）：" + e.message, 2);
  }

  const results = [];
  const check = (name, cond, detail) => {
    results.push({ name, ok: !!cond, detail });
    console.log((cond ? "PASS " : "FAIL ") + name + (detail ? " :: " + detail : ""));
  };

  try {
    const api = encodeURIComponent(API_BASE);
    // AC1: 甲 interested
    let page = await miniProgram.reLaunch("/pages/detail/detail?rec=101&viewer=1001&api=" + api);
    await page.waitFor(500);
    await (await page.$("#btn-interested")).tap();
    await page.waitFor(600);
    let intention = await (await page.$("#intention")).text();
    check("AC1 甲 intention=interested", intention === "interested", "got " + intention);
    await page.close();

    // AC1: 乙 declined
    page = await miniProgram.reLaunch("/pages/detail/detail?rec=102&viewer=1002&api=" + api);
    await page.waitFor(500);
    await (await page.$("#btn-declined")).tap();
    await page.waitFor(600);
    intention = await (await page.$("#intention")).text();
    check("AC1 乙 intention=declined", intention === "declined", "got " + intention);
    await page.close();

    // AC2: before confirmation, contact hidden
    page = await miniProgram.reLaunch("/pages/detail/detail?rec=101&viewer=1001&api=" + api);
    await page.waitFor(500);
    let contactText = await (await page.$("#contact-box")).text();
    check("AC2 确认前联系方式隐藏", contactText.includes("暂不显示"), "got " + contactText);
    await page.close();

    // (中间步骤：由 API/工作台创建撮合会 = 双方确认，见 Python 用例或工作台页面)
    console.log("[MP-E2E] 提示：撮合会创建与状态流转由 tests/test_e2e_playwright.py 的工作台用例与 pytest 接口用例覆盖。");

    console.log("[MP-E2E] " + results.filter(r => r.ok).length + "/" + results.length + " passed");
    const allOk = results.every(r => r.ok);
    process.exit(allOk ? 0 : 1);
  } catch (e) {
    fail("运行期异常：" + e.message, 1);
  } finally {
    try { await miniProgram.close(); } catch {}
  }
}

main();
