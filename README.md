# VPN Gate SSTP 每日干净节点

每天拉一次 VPN Gate 官方服务器列表页，筛出带明确 MS-SSTP 端口、当前
会话数 ≤10 的干净节点，名单提交回本仓库 `docs/`。

## 口径（先说清）

- 官方页面只展示约 100 条（注册总量四千多，防 DoS 只露一部分，且轮换），
  所以这是**可见子集的每日快照，不是全量**。全量名单官方从不发布。
- SSTP 端口只有网页版列表带；CSV API 只有 OpenVPN 配置，所以数据源
  只能是网页。
- 只写主机名没写端口的行按默认端口 443 纳入（官方教程：端口不是 443
  才需要加后缀）。完全没开 MS-SSTP 的行自然排除。
- 不做连接测试：名单是拉取时刻的快照，节点上下线快，能不能连以实测为准。

## 名单格式（docs/）

- `sstp_ipport.txt` — `IP:port`，一行一条
- `sstp_links.txt` — `sstp://vpn:vpn@主机名:port`
- `sstp_ipport_userpass.txt` — `IP:port:vpn:vpn`
- `index.html` — 拉取时间、扫描行数、干净条数和明细表

按会话数从少到多排序。账号密码都是官方公开的 `vpn` / `vpn`。

## 运行

- 定时：每天 08:17（北京时间）自动跑一轮（cron `17 0 * * *` UTC）。
- 手动：Actions 页 → VPN Gate SSTP daily → Run workflow。
- 干净门槛改 workflow 里的 `MAX_SESSIONS`（当前 10）。
- 拉取或解析失败时脚本直接报错退出、不写名单，昨天的名单保留不动，
  Actions 那轮会标红，一眼能看出来。
