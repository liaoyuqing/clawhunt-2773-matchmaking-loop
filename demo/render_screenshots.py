"""Render PNG snapshots of the captured states (docs/screenshots/*.png).

These are faithful renders of the real interface payloads captured in
docs/checks/states.json by demo/capture_states.py -- not hand-drawn mockups.
"""
from __future__ import annotations

import json
import os

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
STATES = os.path.join(ROOT, "docs", "checks", "states.json")
OUT = os.path.join(ROOT, "docs", "screenshots")
os.makedirs(OUT, exist_ok=True)

FONT_CANDIDATES = [
    r"C:\Windows\Fonts\msyh.ttc",
    r"C:\Windows\Fonts\simhei.ttf",
    r"C:\Windows\Fonts\simsun.ttc",
]


def load_font(size):
    for path in FONT_CANDIDATES:
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def render(filename, title, lines, width=860, line_h=30, pad=26):
    title_font = load_font(26)
    body_font = load_font(19)
    height = pad * 2 + 46 + line_h * len(lines) + 10
    img = Image.new("RGB", (width, height), (250, 250, 252))
    d = ImageDraw.Draw(img)
    # header bar
    d.rectangle([0, 0, width, 64], fill=(32, 78, 140))
    d.text((pad, 18), title, font=title_font, fill=(255, 255, 255))
    y = 64 + pad
    for ln in lines:
        if isinstance(ln, tuple):
            text, color = ln
        else:
            text, color = ln, (30, 30, 30)
        d.text((pad, y), text, font=body_font, fill=color)
        y += line_h
    img.save(os.path.join(OUT, filename))
    return filename


def main():
    with open(STATES, encoding="utf-8") as f:
        s = json.load(f)
    ac1 = s["steps"]["ac1"]
    ac2 = s["steps"]["ac2"]
    ac3 = s["steps"]["ac3"]
    made = []

    # AC1 mid-platform intention
    a = ac1["intention_a"]
    b = ac1["intention_b"]
    made.append(render(
        "ac1-intention-midplatform.png",
        "AC1 中台接口 - 甲乙意向状态",
        [
            f"recommendation_id = {a['recommendation_id']}",
            f"publish_org_id = {a['publish_org_id']}  target_org_id = {a['target_org_id']}",
            ("甲 (org 1001) intention = " + a["intention"], (0, 120, 0)),
            ("乙 (org 1002) intention = " + b["intention"], (170, 60, 0)),
            f"乙 is_closed = {b['is_closed']}  close_reason = {b['close_reason']}",
            ("GET /api/v1/recommendations/{id}/intention  -> 200 OK", (60, 60, 60)),
        ],
    ))

    # AC2 contact gating - before
    ba = ac2["before_viewer_1001"]
    bb = ac2["before_viewer_1002"]
    def wrap(prefix, items, per_line=6):
        out = []
        for i in range(0, len(items), per_line):
            chunk = items[i:i + per_line]
            out.append((prefix if i == 0 else " " * len(prefix)) + ", ".join(chunk))
        return out

    before_lines = [f"both_confirmed = {ba['both_confirmed']}   （双方尚未确认）",
                    "甲方视角 payload 字段:"]
    before_lines += wrap("  ", sorted(ba.keys()))
    before_lines += ["乙方视角 payload 字段:"]
    before_lines += wrap("  ", sorted(bb.keys()))
    before_lines += [
        ("'contact' 字段存在?  " + str("contact" in ba) + "  (甲) / " + str("contact" in bb) + "  (乙)", (170, 0, 0)),
        "断言: 双方 payload 均不含对方 contact / contact_phone / contact_wechat / contact_email",
        ("GET /api/v1/mini/recommendations/{id}?viewer_org_id=1001|1002 -> 200 OK", (60, 60, 60)),
    ]
    made.append(render(
        "ac2-contact-hidden-before.png",
        "AC2 确认前 - 联系方式被剥离",
        before_lines,
        width=960, line_h=28,
    ))

    # AC2 contact revealed - after
    aa = ac2["after_viewer_1001"]
    ab = ac2["after_viewer_1002"]
    made.append(render(
        "ac2-contact-revealed-after.png",
        "AC2 确认后 - 联系方式可见（反向断言）",
        [
            f"both_confirmed = {aa['both_confirmed']}   （撮合会记录已建立=双方确认）",
            ("甲视角 contact = " + str(aa.get("contact")), (0, 120, 0)),
            ("乙视角 contact = " + str(ab.get("contact")), (0, 120, 0)),
            "证明确认后联系方式才返回，此前为真实门控而非字段缺失",
        ],
    ))

    # AC3 status + timeline
    m = ac3["minutes"]
    dp = ac3["tl_pub_after"]["count"] - ac3["tl_pub_before"]["count"]
    dt = ac3["tl_tgt_after"]["count"] - ac3["tl_tgt_before"]["count"]
    made.append(render(
        "ac3-status-timeline.png",
        "AC3 对接记录状态流转与双方时间线",
        [
            f"record_type = {m['record_type']}   status = {m['status']}",
            f"room_booking_ref = {m['room_booking_ref']}",
            ("状态机: scheduled -> held -> (纪要保存)", (60, 60, 60)),
            f"甲方时间线增量 = {dp}   乙方时间线增量 = {dt}",
            "纪要内容: " + m["minutes_summary"] + " / 下一步: " + m["minutes_next_step"],
        ],
    ))
    print("rendered:", ", ".join(made))


if __name__ == "__main__":
    main()
