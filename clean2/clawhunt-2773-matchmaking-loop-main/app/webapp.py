"""Minimal front-end pages for the closed loop (served by the stub service).

Two pages are rendered as plain HTML+JS so a real browser automation (Playwright)
can drive them end to end:
  /mini      会员小程序会员端（推荐卡片 / 意向按钮 / 联系方式门控）
  /workbench 员工工作台（意向通知 / 创建撮合会 / 标记已举行 / 填写纪要）

The pages only call the same HTTP interface the real mini-program and workbench
would call; no business logic lives in the browser.
"""
from __future__ import annotations

MINI_HTML = """<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>会员小程序 - 推荐详情</title>
<style>
 body{font-family:-apple-system,Segoe UI,Microsoft YaHei,sans-serif;background:#f2f3f5;margin:0;padding:16px}
 .card{background:#fff;border-radius:12px;padding:16px;max-width:430px;margin:0 auto 12px;box-shadow:0 1px 4px rgba(0,0,0,.08)}
 h3{margin:0 0 8px}
 .row{margin:6px 0;color:#333}
 .muted{color:#888}
 button{border:0;border-radius:8px;padding:10px 16px;font-size:15px;margin-right:8px;cursor:pointer}
 .yes{background:#07c160;color:#fff}
 .no{background:#eee;color:#333}
 .contact{font-weight:bold;color:#0a7d33}
 .hidden{color:#c0392b}
 .tag{display:inline-block;padding:2px 8px;border-radius:10px;background:#eef4ff;color:#1d4ed8;font-size:13px}
</style></head><body>
<div class="card">
  <h3>推荐详情</h3>
  <div class="row">推荐编号：<span id="rec" data-testid="rec-id"></span></div>
  <div class="row">我的企业：<span id="viewer" data-testid="viewer"></span></div>
  <div class="row">当前意向：<span id="intention" class="tag" data-testid="intention"></span></div>
  <div class="row" id="closed-row" style="display:none">关闭原因：<span id="close-reason" data-testid="close-reason"></span></div>
  <div class="row" style="margin-top:12px">
    <button class="yes" data-testid="btn-interested" onclick="setIntention('interested')">感兴趣</button>
    <button class="no" data-testid="btn-declined" onclick="setIntention('declined')">暂不考虑</button>
  </div>
</div>
<div class="card">
  <h3>对方联系方式</h3>
  <div id="contact-box" class="hidden" data-testid="contact-box">暂不显示（双方确认后可见）</div>
</div>
<div class="card">
  <h3>对接记录</h3>
  <div class="row">对接类型：<span id="rec-type" data-testid="rec-type">-</span></div>
  <div class="row">状态：<span id="rec-status" data-testid="rec-status">-</span></div>
  <div class="row">纪要：<span id="minutes" data-testid="minutes">-</span></div>
</div>
<script>
const q = new URLSearchParams(location.search);
const recId = q.get('rec');
const viewer = q.get('viewer');
document.getElementById('rec').textContent = recId;
document.getElementById('viewer').textContent = viewer;
async function refresh(){
  const r = await fetch('/api/v1/mini/recommendations/'+recId+'?viewer_org_id='+viewer);
  const d = await r.json();
  document.getElementById('intention').textContent = d.intention;
  document.getElementById('closed-row').style.display = d.is_closed ? '' : 'none';
  document.getElementById('close-reason').textContent = d.close_reason || '';
  const box = document.getElementById('contact-box');
  if (d.contact){ box.textContent = '对方联系方式：'+d.contact; box.className='contact'; }
  else { box.textContent = '暂不显示（双方确认后可见）'; box.className='hidden'; }
  const recs = await fetch('/api/v1/meetings/by-recommendation/'+recId);
  const m = await recs.json();
  if (m && m.id){
    document.getElementById('rec-type').textContent = m.record_type;
    document.getElementById('rec-status').textContent = m.status;
    document.getElementById('minutes').textContent = m.minutes_summary || '-';
  }
}
async function setIntention(state){
  await fetch('/api/v1/recommendations/'+recId+'/intention',{
    method:'POST',headers:{'Content-Type':'application/json'},
    body:JSON.stringify({org_id:Number(viewer),state:state})});
  await refresh();
}
refresh();
</script></body></html>"""


WORKBENCH_HTML = """<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>员工工作台 - 对接撮合</title>
<style>
 body{font-family:-apple-system,Segoe UI,Microsoft YaHei,sans-serif;background:#eef1f6;margin:0;padding:18px}
 .wrap{max-width:900px;margin:0 auto}
 .card{background:#fff;border-radius:12px;padding:16px;margin-bottom:14px;box-shadow:0 1px 4px rgba(0,0,0,.08)}
 h3{margin:0 0 10px;color:#1f2d3d}
 label{display:inline-block;min-width:96px;color:#555}
 input,select,textarea{padding:7px 9px;border:1px solid #dcdfe6;border-radius:6px;margin:4px 8px 4px 0;font-size:14px}
 textarea{width:100%;box-sizing:border-box;min-height:56px}
 button{border:0;border-radius:8px;padding:9px 16px;font-size:14px;margin:6px 8px 0 0;cursor:pointer;background:#2b6cb0;color:#fff}
 button.gray{background:#607d8b}
 li{margin:4px 0}
 .status{font-weight:bold;color:#0a7d33}
</style></head><body><div class="wrap">
<div class="card">
  <h3>意向通知</h3>
  <ul id="notes" data-testid="notes"></ul>
  <button class="gray" onclick="loadNotes()">刷新通知</button>
</div>
<div class="card">
  <h3>创建撮合会</h3>
  <div><label>推荐编号</label><input id="f-rec" data-testid="f-rec" value=""></div>
  <div><label>发布时间</label><input id="f-time" data-testid="f-time" value="2026-12-02T14:30"></div>
  <div><label>形式</label>
    <select id="f-format" data-testid="f-format">
      <option value="online">线上</option>
      <option value="room">会议室</option>
    </select>
    <input id="f-room" data-testid="f-room" placeholder="会议室编号(会议室形式需要)" value="ROOM-A101">
  </div>
  <div><label>甲方参与人</label><input id="f-p1" data-testid="f-p1" value="甲方联系人"></div>
  <div><label>乙方参与人</label><input id="f-p2" data-testid="f-p2" value="乙方联系人"></div>
  <button onclick="createMeeting()" data-testid="btn-create">创建撮合会</button>
  <div class="row" style="margin-top:10px">对接记录：<span id="meeting-info" data-testid="meeting-info" class="status">未创建</span></div>
</div>
<div class="card">
  <h3>会后纪要</h3>
  <button class="gray" onclick="holdMeeting()" data-testid="btn-hold">标记已举行（scheduled→held）</button>
  <div style="margin-top:10px"><label>纪要</label></div>
  <textarea id="f-summary" data-testid="f-summary">双方就资源对接达成初步意向</textarea>
  <div><label>下一步</label><input id="f-next" data-testid="f-next" value="下周二提供合作清单" style="width:60%"></div>
  <button onclick="saveMinutes()" data-testid="btn-minutes">保存纪要</button>
  <div class="row" style="margin-top:10px">当前状态：<span id="cur-status" data-testid="cur-status" class="status">-</span></div>
</div>
</div>
<script>
let meetingId = null;
let recId = null;
const q = new URLSearchParams(location.search);
if (q.get('rec')){ document.getElementById('f-rec').value = q.get('rec'); }
async function loadNotes(){
  const r = await fetch('/api/v1/notifications');
  const d = await r.json();
  const ul = document.getElementById('notes'); ul.innerHTML='';
  (d.items||[]).forEach(n=>{
    const li=document.createElement('li');
    li.textContent = n.kind+' · recommendation '+n.recommendation_id+' · org '+n.org_id+' · '+n.state;
    ul.appendChild(li);
  });
}
async function createMeeting(){
  recId = Number(document.getElementById('f-rec').value);
  const fmt = document.getElementById('f-format').value;
  const payload = {
    recommendation_id: recId,
    publisher_org_id: 1001,
    partner_org_id: 1002,
    scheduled_at: new Date(document.getElementById('f-time').value).toISOString(),
    meeting_format: fmt,
    participants: [
      {org_id:1001, name:document.getElementById('f-p1').value},
      {org_id:1002, name:document.getElementById('f-p2').value}
    ]
  };
  if (fmt==='room'){ payload.room_id = document.getElementById('f-room').value; }
  const r = await fetch('/api/v1/meetings',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)});
  const m = await r.json();
  meetingId = m.id;
  document.getElementById('meeting-info').textContent = m.record_type+' · '+m.status+' · 会议室桩 '+ (m.room_booking_ref||'无');
  document.getElementById('cur-status').textContent = m.status;
}
async function holdMeeting(){
  if(!meetingId) return;
  const r = await fetch('/api/v1/meetings/'+meetingId+'/hold',{method:'POST'});
  const m = await r.json();
  document.getElementById('cur-status').textContent = m.status;
  document.getElementById('meeting-info').textContent = m.record_type+' · '+m.status;
}
async function saveMinutes(){
  if(!meetingId) return;
  const r = await fetch('/api/v1/meetings/'+meetingId+'/minutes',{method:'POST',headers:{'Content-Type':'application/json'},
    body:JSON.stringify({summary:document.getElementById('f-summary').value,next_step:document.getElementById('f-next').value})});
  const m = await r.json();
  document.getElementById('cur-status').textContent = m.status;
}
loadNotes();
</script></body></html>"""
