const cfg = require("../../config.js");

Page({
  data: { recId: "", viewerOrgId: "", intention: "pending", isClosed: false, closeReason: "", contact: "", contactText: "暂不显示（双方确认后可见）" },

  onLoad(query) {
    const recId = query.rec || "";
    const viewerOrgId = query.viewer || "";
    this.setData({ recId, viewerOrgId });
    // API 基址在运行时由自动化脚本通过启动参数注入；仓库不写死任何地址。
    const apiFromQuery = query.api ? decodeURIComponent(query.api) : "";
    this.apiBase = apiFromQuery || getApp().globalData.apiBase || cfg.apiBase;
    this.refresh();
  },

  refresh() {
    const base = this.apiBase;
    wx.request({
      url: base + "/api/v1/mini/recommendations/" + this.data.recId + "?viewer_org_id=" + this.data.viewerOrgId,
      success: (res) => {
        const d = res.data || {};
        this.setData({
          intention: d.intention,
          isClosed: !!d.is_closed,
          closeReason: d.close_reason || "",
          contact: d.contact || "",
          contactText: d.contact ? ("对方联系方式：" + d.contact) : "暂不显示（双方确认后可见）",
        });
      },
    });
  },

  onInterested() { this.setIntention("interested"); },
  onDeclined() { this.setIntention("declined"); },

  setIntention(state) {
    wx.request({
      url: this.apiBase + "/api/v1/recommendations/" + this.data.recId + "/intention",
      method: "POST",
      header: { "Content-Type": "application/json" },
      data: { org_id: Number(this.data.viewerOrgId), state },
      success: () => this.refresh(),
    });
  },
});
