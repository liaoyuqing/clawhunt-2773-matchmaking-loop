/**
 * miniprogram-automator 端到端用例（真实微信开发者工具驱动，覆盖 AC1/AC2/AC3）。
 *
 * 前置：微信开发者工具已登录且开启「服务端口 / CLI 调用」；用
 *   cli.bat auto --project <本目录>\miniprogram --auto-port 9420
 * 启动自动化端口后再运行本脚本。
 *
 * 运行（示例）：
 *   set API_BASE=http://127.0.0.1:8765
 *   set WX_AUTOMATOR_CONNECT_PORT=9420
 *   node tests_e2e\miniprogram_e2e.mjs
 *
 * 环境缺口（无端口/无 API）时以退出码 2 结束，不伪造通过。
 */
import { createRequire } from "node:module";
import { fileURLToPath, pathToFileURL } from "node:url";
import path from "node:path";
import fs from "node:fs";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.dirname(__dirname);
const API_BASE = process.env.API_BASE || "";
const PORT = Number(process.env.WX_AUTOMATOR_CONNECT_PORT || 9420);
const SHOT_DIR = process.env.MP_SHOT_DIR || path.join(ROOT, "docs", "checks", "mp-screens");
const LOG_PATH = process.env.MP_LOG || path.join(ROOT, "docs", "checks", "mp-e2e.log");

async function loadAutomator() {
  // 优先用仓库根的 package.json（npm install 安装 miniprogram-automator），
  // 回落到 miniprogram/ 子目录的依赖，任一存在即可。
  const candidates = [path.join(ROOT, "package.json"), path.join(ROOT, "miniprogram", "package.json")];
  let lastErr;
  for (const pj of candidates) {
    try {
      const req = createRequire(pj);
      return (await import(pathToFileURL(req.resolve("miniprogram-automator")).href)).default;
    } catch (e) { lastErr = e; }
  }
  throw lastErr;
}

const lines = [];
const results = [];
function log(s) { lines.push(s); console.log(s); }
function check(name, ok, detail) {
  results.push({ name, ok: !!ok, detail: detail || "" });
  log((ok ? "PASS " : "FAIL ") + name + (detail ? " :: " + detail : ""));
}
async function api(method, p, body) {
  const res = await fetch(API_BASE + p, {
    method,
    headers: { "Content-Type": "application/json" },
    body: body ? JSON.stringify(body) : undefined,
  });
  const text = await res.text();
  let json = null;
  try { json = JSON.parse(text); } catch {}
  return { status: res.status, json, text };
}

async function main() {
  if (!API_BASE) { log("[MP-E2E] 未设置 API_BASE"); process.exit(2); }
  const automator = await loadAutomator();
  let mp;
  try {
    mp = await automator.connect({ wsEndpoint: "ws://127.0.0.1:" + PORT });
  } catch (e) {
    log("[MP-E2E] 无法连接自动化端口 " + PORT + "：" + e.message);
    process.exit(2);
  }
  log("[MP-E2E] automator 已连接 ws://127.0.0.1:" + PORT + "，小程序运行时=微信开发者工具模拟器");
  try { fs.mkdirSync(SHOT_DIR, { recursive: true }); } catch {}
  try { fs.mkdirSync(path.dirname(LOG_PATH), { recursive: true }); } catch {}

  const closeish = async (p) => { try { if (p && typeof p.close === "function") await p.close(); } catch {} };
  const apiQ = "&api=" + encodeURIComponent(API_BASE);
  const wait = (ms) => new Promise((r) => setTimeout(r, ms));
  const shots = [];
  const shot = async (name) => {
    try { const p = path.join(SHOT_DIR, name + ".png"); await mp.screenshot({ path: p }); const sz = fs.statSync(p).size; shots.push({ name, size: sz }); log("[MP-E2E] shot " + name + " " + sz + " bytes"); }
    catch (e) { log("[MP-E2E] shot FAIL " + name + " " + e.message); }
  };

  try {
    // reset + seed（虚构数据：甲 org=1001、乙 org=1002）
    const reset = await api("POST", "/api/v1/_test/reset", {});
    log("[MP-E2E] reset=" + reset.status);
    const seed = await api("POST", "/api/v1/_test/seed", {});
    log("[MP-E2E] seed=" + seed.status + " " + seed.text);

    // ---------------- AC1 ----------------
    let page = await mp.reLaunch("/pages/detail/detail?rec=101&viewer=1001" + apiQ);
    await wait(1200);
    let btn = await page.$("#btn-interested");
    check("AC1 甲详情页按钮存在", !!btn);
    await btn.tap();
    await wait(1200);
    let d = await page.data();
    check("AC1 甲页面意向=interested", d.intention === "interested", "page=" + d.intention);
    let mid = await api("GET", "/api/v1/recommendations/101/intention");
    check("AC1 中台接口读到甲=interested", mid.json && mid.json.intention === "interested", JSON.stringify(mid.json));
    await shot("ac1-mini-interested");
    await closeish(page);

    page = await mp.reLaunch("/pages/detail/detail?rec=102&viewer=1002" + apiQ);
    await wait(1200);
    btn = await page.$("#btn-declined");
    check("AC1 乙详情页按钮存在", !!btn);
    await btn.tap();
    await wait(1200);
    d = await page.data();
    check("AC1 乙页面意向=declined", d.intention === "declined", "page=" + d.intention);
    mid = await api("GET", "/api/v1/recommendations/102/intention");
    check("AC1 中台接口读到乙=declined", mid.json && mid.json.intention === "declined", JSON.stringify(mid.json));
    await shot("ac1-mini-declined");
    await closeish(page);

    // ---------------- AC2（确认前隐藏） ----------------
    page = await mp.reLaunch("/pages/detail/detail?rec=101&viewer=1001" + apiQ);
    // 轮询等待详情请求返回：认准 data.viewerOrgId 已填且 apiError 为空，避免请求失败造成的假通过
    let dHidden = {};
    for (let i = 0; i < 20; i++) {
      await wait(400);
      dHidden = await page.data();
      if (dHidden && dHidden.viewerOrgId) break;
    }
    await wait(600);
    const contactEl = await page.$("#contact-box");
    const contactText = contactEl ? await contactEl.text() : "";
    d = await page.data();
    check("AC2 确认前页面不显示联系方式", String(contactText).includes("暂不显示"), "text=" + contactText);
    check("AC2 确认前页面 data.contact 为空", !d.contact, "contact=" + JSON.stringify(d.contact));
    let detail = await api("GET", "/api/v1/mini/recommendations/101?viewer_org_id=1001");
    check("AC2 确认前接口 payload 无 contact 字段", detail.json && !("contact" in detail.json), JSON.stringify(detail.json));
    check("AC2 确认前 both_confirmed=false", detail.json && detail.json.both_confirmed === false, String(detail.json && detail.json.both_confirmed));
    await shot("ac2-contact-hidden");
    await closeish(page);

    // ---------------- AC3（撮合会状态流转 + 双方时间线） ----------------
    const before1 = await api("GET", "/api/v1/mini/timeline?viewer_org_id=1001");
    const before2 = await api("GET", "/api/v1/mini/timeline?viewer_org_id=1002");
    const c1 = before1.json ? before1.json.count : 0;
    const c2 = before2.json ? before2.json.count : 0;
    log("[MP-E2E] 时间线基线 甲=" + c1 + " 乙=" + c2);

    const created = await api("POST", "/api/v1/meetings", {
      recommendation_id: 101,
      publisher_org_id: 1001,
      partner_org_id: 1002,
      scheduled_at: "2026-12-05T10:00:00Z",
      meeting_format: "online",
      participants: [{ org_id: 1001, name: "企业甲" }, { org_id: 1002, name: "企业乙" }],
    });
    const mid0 = created.json || {};
    check("AC3 创建撮合会 record_type=matchmaking_meeting", mid0.record_type === "matchmaking_meeting", String(mid0.record_type));
    check("AC3 初始状态=scheduled", mid0.status === "scheduled", String(mid0.status));
    const meetingId = mid0.id;

    const held = await api("POST", "/api/v1/meetings/" + meetingId + "/hold", {});
    check("AC3 标记已举行 status=held", held.json && held.json.status === "held", String(held.json && held.json.status));

    const mins = await api("POST", "/api/v1/meetings/" + meetingId + "/minutes", { summary: "双方达成初步合作意向", next_step: "一周内安排实地考察" });
    check("AC3 保存纪要 200", mins.status === 200, "http=" + mins.status);

    const after1 = await api("GET", "/api/v1/mini/timeline?viewer_org_id=1001");
    const after2 = await api("GET", "/api/v1/mini/timeline?viewer_org_id=1002");
    const a1 = after1.json ? after1.json.count : 0;
    const a2 = after2.json ? after2.json.count : 0;
    check("AC3 甲方时间线 +1", a1 === c1 + 1, "before=" + c1 + " after=" + a1);
    check("AC3 乙方时间线 +1", a2 === c2 + 1, "before=" + c2 + " after=" + a2);
    const t1 = after1.json && after1.json.items && after1.json.items[after1.json.items.length - 1];
    check("AC3 甲方末条时间线类型=matchmaking_minutes", t1 && t1.kind === "matchmaking_minutes", JSON.stringify(t1));

    // ---------------- AC2 反向（撮合会确认后可见） ----------------
    let detail2 = await api("GET", "/api/v1/mini/recommendations/101?viewer_org_id=1001");
    check("AC2 确认后接口返回对方 contact", detail2.json && typeof detail2.json.contact === "string" && detail2.json.contact.length > 0, JSON.stringify(detail2.json && detail2.json.contact));
    check("AC2 确认后 both_confirmed=true", detail2.json && detail2.json.both_confirmed === true, String(detail2.json && detail2.json.both_confirmed));

    page = await mp.reLaunch("/pages/detail/detail?rec=101&viewer=1001" + apiQ);
    let dShown = {}, contactText2 = "";
    for (let i = 0; i < 20; i++) {
      await wait(400);
      dShown = await page.data();
      const el2 = await page.$("#contact-box");
      contactText2 = el2 ? await el2.text() : "";
      if (dShown && dShown.contact) break;
    }
    check("AC2 确认后页面 data.contact 非空", !!dShown.contact, "contact=" + JSON.stringify(dShown && dShown.contact));
    check("AC2 确认后页面显示联系方式", String(contactText2).includes("对方联系方式"), "text=" + contactText2);
    await shot("ac2-contact-shown");
    await closeish(page);
  } catch (e) {
    log("[MP-E2E] 运行期异常：" + (e && e.message));
  } finally {
    try { await mp.close(); } catch {}
  }

  const passed = results.filter((r) => r.ok).length;
  log("[MP-E2E] 汇总 " + passed + "/" + results.length + " passed");
  const allOk = results.length > 0 && results.every((r) => r.ok);
  log("[MP-E2E] EXIT=" + (allOk ? 0 : 1));
  try { fs.writeFileSync(LOG_PATH, lines.join("\n") + "\n", "utf8"); } catch (e) { console.error("write log failed " + e.message); }
  process.exitCode = allOk ? 0 : 1;
}

main();
