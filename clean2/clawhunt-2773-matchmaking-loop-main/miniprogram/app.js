// 会员小程序夹具入口（虚构数据）。真实会员小程序由 S3-MINI 提供，本夹具仅用于自动化用例。
App({
  globalData: { apiBase: "" },
  onLaunch() {
    // 后端地址只从本地配置文件读取，不硬编码任何主机或端口。
    const cfg = wx.getStorageSync("apiBase") || "";
    this.globalData.apiBase = cfg;
  },
});
