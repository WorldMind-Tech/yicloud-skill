# 连接平台与创建项目

## 复用本地连接

优先检查已有连接。用户已按[控制台](https://cloud.theyilabs.com/)引导在当前设备配置过 CLI 时，直接读取本机 profile 列表，按当前项目匹配并用 `doctor` 检查。不要求重新登录网页、重新创建 Key 或重复粘贴。网页登录和本机 CLI 授权分开核对。仅在尚未接入或用户要管理项目、权限、限额时才用网页。

- 按[当前项目选择规则](../SKILL.md)解析 `NAME`。没有明确映射时，`YI resolve-profile` 从 `yicloud profile list --output json` 的已配置项中匹配。此命令由 Skill 脚本提供。地区按用户指定、项目要求和实时目录选择，不预设固定地区。
- 端点为 `https://cloud.theyilabs.com`。若 `YI_CLOUD_URL` 指向其他地址，先澄清。`YI_CLOUD_API_KEY` 会覆盖 CLI 的已存凭据，只检查变量是否设置，不打印值。存在覆盖时不要仅凭 profile 名判断归属。用户明确指定使用该环境凭据时，用 `MODEL status --env` 核对云项目及用途。要使用已存凭据时，在不含该覆盖的子进程中运行 CLI，不修改系统设置。无法确认归属时暂停账号操作。
- 用户指定已有项目就复用相应配置。用户要独立记账时，按当前项目选择独立的云项目与 profile，核对当前工作区，避免重名和覆盖。项目对 Key 分组，不能隔离工作区内算力资源。只询价无需创建任何项目。
- 先检查 `YI --version`。没有 CLI 时按[官方指南](https://theyilabs.com/docs/cloud/zh/guides/cli.html)从 [WorldMind-Tech 发布页](https://github.com/WorldMind-Tech/yicloud-cli/releases)安装适合平台的版本，核验下载和安装路径。Windows x64 默认在 `%LOCALAPPDATA%\YiCloud\bin\yicloud.exe`。安装后用 `YI --version` 和 `YI --help` 核对命令。

## 新建项目和 API Key

先查本机 CLI 帮助和[官方接口](https://theyilabs.com/docs/cloud/zh/reference/api.html)。用户尚未配置时，优先使用控制台当前提供的本地接入指引。管理项目和 Key 可用控制台，用户可自行操作或明确授权助手代办。不要依赖特定浏览器，不猜测内部接口。

1. 打开 [Yi Cloud 控制台](https://cloud.theyilabs.com/api-keys)，使用已有登录，需人工登录时交给用户。[Cloud 账单](https://cloud.theyilabs.com/billing)同时查看工作区可用余额、预扣、钱包中适用金额。[账号账单](https://account.theyilabs.com/billing)核实专项额度和有效期，不能把普通免费额度算进去。
2. 列出准备新建或复用的项目名、Key 备注、用途、累计美元上限和影响。新 Key 只勾选本次任务必需且已批准的用途。三项均能消费额度，沙盒和云主机权限能操作工作区内其他项目的同类资源。根据本项目预算和报价确认限额。取得对应授权再提交，不能因持有旧 Key 自动新建、扩权、提额或作废。
3. 「项目」中核对是否已存在，缺少且获准时在「项目名称」填入短名并点「新建项目」。等待新项目出现。在「新建 API Key」选择此项目，填备注和已批金额，将「上限怎么算」设为「一共」或批准的周期，逐一核对三个复选框和选中项目，再创建一次。若响应中断，先查列表，不重复提交。
4. Key 只显示一次。保留页面至确认连接成功。不要捕获、回显或记录明文。若浏览器工具无法避免回传秘密，由用户点击最终创建并复制。需要手动配置时，根据 `YI region list --output json` 和用户需求选择地区，给用户一条已填好配置名与地区的本地终端命令。Windows 未刷新 PATH 时用 `& "$env:LOCALAPPDATA\YiCloud\bin\yicloud.exe"` 代替 `yicloud`。

```text
yicloud configure --profile NAME --region REGION --endpoint https://cloud.theyilabs.com
```

不指定地区可能先询问地区。只在 `API key` 隐藏提示处粘贴并回车。Windows 下优先右键粘贴，Ctrl+V 可能仅录入控制字符。禁止把 Key 放在命令行、聊天、脚本、日志或版本库。若丢失且无法恢复，重新建 Key 或作废旧 Key 需单独授权。

## 验证连接

`configure` 会切换默认 profile。记录之前的选择，若只为本次项目临时接入且需恢复，按已获授权用 `YI --approved profile use OLD_NAME` 恢复，后续命令仍显式传 `--profile NAME`。首次配置由用户在本地终端完成。包装器只使用已核实的连接。

```text
YI doctor --profile NAME --output json
YI model list --profile NAME --output json
YI sandbox list --profile NAME --limit 1 --output json
YI vm list --profile NAME --limit 1 --output json
```

按实际用途取子集。需 SSH 加 `--require ssh`。核对 `authentication=valid`、实际 `scopes`、云项目 ID 和列表退出码。列表为空也可通过。凭据存储提示或公开估价成功不能证明鉴权成功。无权调用某一项时说明缺少的用途，继续独立可做的部分。

- 400 且没有请求 ID 时检查端点和粘贴方式。401 核实凭据来源，403 核实用途或资源审批，402 核实剩余额度和在途预扣，409 核实库存以外的配额或状态冲突，429 按服务端等待时间处理。
- [Key 权限和限额](https://theyilabs.com/docs/cloud/zh/guides/api-keys.html) · [排障手册](https://theyilabs.com/docs/cloud/zh/troubleshooting.html)
