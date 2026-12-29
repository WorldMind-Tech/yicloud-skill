# Yi Cloud Skill

**简体中文** · [English](README.en.md)

Yi Cloud Skill 让 Codex、Claude Code 等编程助手在当前项目中使用 Yi Cloud。助手根据项目依赖和运行要求筛选云主机或沙盒，核对模型调用费用，并在用户确认后调用本机的 `yicloud` 管理资源。

只查机型和公开价格时，无需配置云账号。涉及项目数据或费用时，助手先核对计费项目、资源规格、运行时限和数据范围。任务结束后，分别检查输出文件、资源状态和费用回执。

[功能范围](#功能范围) · [安装与验证](#安装与验证) · [连接项目](#连接项目) · [算力选型](#算力选型) · [费用与授权](#费用与授权) · [任务与结算](#任务与结算) · [故障排查](#故障排查) · [开发与测试](#开发与测试)

> **内部评审版**　本仓库基于用户贡献的 `yi-cloud` 改编，命令对照版本为 [Yi Cloud CLI 1.0.0](https://github.com/WorldMind-Tech/yicloud-cli/releases/tag/yicloud-v1.0.0)。当前验证范围为本地离线测试。客户端加载、真实资源分配与计费仍待联调，来稿的对外分发授权尚待确认。

## 功能范围

| 服务 | 可以查询或预览的内容 | 确认后可交给助手的操作 |
| --- | --- | --- |
| 云主机 | 地区、架构、CPU、内存、磁盘、GPU、计费方式、预计预扣 | 创建主机、连接指定实例、取回文件、按约定停止或删除 |
| 沙盒 | 运行时限、网络条件、工作空间和超时费用 | 上传指定文件、执行命令、下载结果、检查清理状态 |
| Spot | 可中断机型报价、近期供给信号、等待单状态 | 提交或取消等待单，核对已分配的资源 |
| GPU 作业与开发环境 | 作业配方、作业状态、工作区列表、项目计划 | 在本机 CLI 支持的范围内提交作业、取回结果、管理工作区 |
| 模型 API | 可用模型及兼容性，文本对话、向量和重排的预估费用 | 向选定模型发送已授权的输入，将响应保存到新文件 |
| 用量与账单 | 任务预算、资源用量、预扣、预扣释放和最终费用 | 按授权处理遗留资源或恢复中断的操作 |

[SKILL.md](SKILL.md) 定义助手如何选择工具、何时停下确认、如何交付结果。实际可用的操作由本机 CLI 版本、项目权限和平台当前提供的资源共同决定。原生命令与本仓库脚本的对应关系见 [CLI 对照表](references/cli.md)。

## 安装与验证

### 运行环境

- 本地可加载 `SKILL.md` 的编程助手，以及当前私有仓库的读取权限。
- Python 3.9 或更高版本。算力筛选、报价和离线测试使用 Python 标准库。
- [Yi Cloud CLI](https://github.com/WorldMind-Tech/yicloud-cli/releases)。按操作系统选择安装包，安装后在编程助手使用的终端中检查版本。
- 仅使用 [HTTP 模型脚本](scripts/model.py) 时需要 `requests`。在 Windows 上从系统凭据库读取具名配置时还需要 `keyring`。

```sh
python3 --version
yicloud --version
```

以下命令使用 `python3`。Windows 用户可按本机配置换成 `py -3` 或 `python`。离线测试可以在安装 CLI 和配置账号之前运行。

### 安装到客户端

仓库名为 `yicloud-skill`，客户端识别的名称为 `yi-cloud`。选择对应客户端的目录克隆，确保 `SKILL.md` 直接位于 `yi-cloud` 下。

**[Codex](https://developers.openai.com/codex/skills/)**

```sh
git clone https://github.com/WorldMind-Tech/yicloud-skill.git "$HOME/.agents/skills/yi-cloud"
```

**[Claude Code](https://code.claude.com/docs/en/skills)**

```sh
git clone https://github.com/WorldMind-Tech/yicloud-skill.git "$HOME/.claude/skills/yi-cloud"
```

以上为个人安装路径。只在单个项目中启用时，可使用项目根目录下的 `.agents/skills/yi-cloud` 或 `.claude/skills/yi-cloud`。私有仓库内容应保留在授权范围内，避免随业务项目一同提交。

如果已经安装过旧版，先查看客户端实际加载的目录和本地修改。保留一份有效安装，避免同名条目重复出现。通过 Git 安装的版本可在安装目录中执行 `git status --short`，确认没有待保留的修改后再执行 `git pull --ff-only`。

### 验证安装

重新打开客户端，在 Codex 中选择 `$yi-cloud`，或在 Claude Code 中输入 `/yi-cloud`。首次验证只查询公开规格即可。若需要单独检查脚本，在本仓库根目录执行以下命令。

```sh
python3 -B scripts/yi.py --version
python3 -B scripts/offers.py --help
python3 -B scripts/offers.py vm --limit 1
```

前两条检查 CLI 和本地脚本。最后一条联网查询目录，正常返回包含 `checked_utc`、`catalog_rows` 和 `candidates` 的 JSON。候选为空时先看 `failed_sources` 和 `skipped`。公开查询成功只能说明目录可访问，项目权限还需单独验证。

## 连接项目

Yi Cloud CLI 用 **profile** 保存一组本机连接设置。编程助手使用哪个 profile，决定了它会以哪组凭据访问云端。GitHub 仓库权限、控制台登录状态与本地 CLI 凭据分别管理。

首次使用时，按[接入与权限](references/access.md)在本机完成 `yicloud configure`，只为当前任务开通所需权限。已有配置可直接复用。不要把 API Key、SSH 私钥或完整配置发到对话、日志或 Issue 中。

### 如何确定计费项目

1. 用户明确指定 profile 时，先核对该配置是否存在、是否已连接。
2. 未指定时，`resolve-profile` 用业务项目根目录名匹配已配置的 profile，忽略大小写。只有一个匹配项时才返回名称。多项目仓库可显式指定子项目目录。
3. 未匹配、匹配到多个配置或检测到凭据覆盖时，先确认目标项目。此时仍可查公开报价。
4. 使用 `doctor` 核对实际端点、工作区、云项目和权限。切换项目后重新检查，避免沿用上一项任务的计费配置。

以下命令从 Skill 仓库根目录运行。将 `PROJECT_DIR` 替换为业务项目路径，将 `NAME` 替换为已确认的本地配置名。

```sh
python3 -B scripts/yi.py profile list --output json
python3 -B scripts/yi.py resolve-profile --project-dir "PROJECT_DIR"
python3 -B scripts/yi.py doctor --profile NAME --output json
```

**环境变量覆盖。** 当 `YI_CLOUD_API_KEY` 已设置时，`yi.py` 会拦截需要具名配置的账号操作。要使用已保存的 profile，请在不继承该变量的子进程中执行。直接使用环境凭据访问模型时，按[模型接入说明](references/models.md)使用独立的 `--env` 模式，并重新核对项目。不要打印变量值。

## 算力选型

选机从任务本身开始。助手先在授权范围内检查运行入口、依赖、数据位置和预期输出，再补充影响选型的条件。没有可运行脚本或适配模板时，先确定执行方式。没有可比较的运行记录时，耗时标为未知，只列出能核实的单价和限制。

### 资源类型

| 运行需求 | 优先考虑 | 选定前核对 |
| --- | --- | --- |
| 执行一次脚本或测试，取回少量文件 | 沙盒 | 网络、命令超时、磁盘、结果取回时间 |
| 需要 SSH、自定义环境或保留磁盘 | 云主机 | 系统架构、驱动、访问来源、停机后的保盘费用 |
| 已有批处理入口、镜像和输出约定 | GPU 作业 | 机型是否支持对应作业配方、输入对象与结果路径 |
| 需要多次进入同一开发环境 | 工作区 | 存储挂载、运行期限、停止后的资源状态 |
| 只需要已有模型的推理结果 | 模型 API | 模型能力、输入类型、调用次数、输出限制与数据授权 |

### 筛选与排序

[offers.py](scripts/offers.py) 查询标准规格和各地区机型。限定地区、架构或 Spot 时只查看相应的地区机型。脚本先过滤不满足资源要求的条目，再优先排列明确无需审批的选项。在同一审批条件下，网络未标为 `none` 的候选排在前面，随后按整机小时价升序排列。这个顺序只反映目录条件。比较任务总成本时，还需要同类任务的耗时记录。

| 参数 | 含义 |
| --- | --- |
| `--region`、`--arch` | 地区可重复指定，架构按目录值匹配 |
| `--vcpu`、`--memory-gb`、`--disk-gb` | 每台机器的最低 CPU、内存和磁盘要求 |
| `--gpu`、`--vram-gb` | GPU 型号关键字与每张卡的最低显存。多卡显存相加不能代替单卡要求 |
| `--gpus`、`--exact-gpus` | 每台最少卡数或指定卡数，二选一 |
| `--count` | 在 `offers.py` 中表示机器台数，默认 1 台 |
| `--hours`、`--seconds` | 云主机按小时指定，沙盒按秒指定 |
| `--budget-usd` | 整批机器的预算筛选条件，需要同时提供时长 |
| `--spot`、`--profile` | 只查可中断报价。另给已核实的 profile 时，逐项检查近期供给信号 |
| `--limit` | 最多返回多少个候选，默认 3 个 |

**注意卡数与台数。** 下列查询需要两台机器，每台恰好 4 张卡，每张至少 24 GB 显存，共 8 张卡。原生 `yicloud gpu find` 的 `--count` 表示单机卡数，和这里的用法不同。

```sh
python3 -B scripts/offers.py vm --exact-gpus 4 --vram-gb 24 --count 2 --hours 1
```

### 缺货与 Spot

目录列出可选规格，查询和试算都不会预留库存。能否分配仍取决于实际创建时的容量。查询结果中的 `capacity_confirmed: false` 表示本次尚未分配资源。

- **近期缺货**　跳过带有 `recently_unavailable` 标记的机型，在原地区、预算和硬件条件内继续筛选。
- **查询不完整**　`failed_sources` 列出未查到的目录来源。只能说明已查范围的结果，不能据此断言所有地区都缺货。
- **Spot 供给变化**　指定 profile 后，近期不可用、信号缺失或价格已变化的候选会被跳过，脚本继续检查后续机型。只查公开价时不会额外验证供给信号。
- **无可用候选**　先核对查询范围和已记录的排除原因，再由用户决定是否放宽地区、预算或卡型。允许等待与允许任务中断是两个独立条件。

仅在任务支持恢复且用户接受中断时考虑 Spot。等待单可能在资源到位后自动开机。取消等待单后，仍需检查是否已有实例分配。详见[云主机、Spot 与核账](references/compute.md)。

## 费用与授权

费用按三个阶段核对。选机时估算整批运行费用，执行前复核实际报价与预扣，任务结束后以最终回执核账。**预算筛选只影响候选列表，不能替代服务端的费用上限。**

| 费用项目 | 计算依据 | 使用时注意 |
| --- | --- | --- |
| 目录估算 | 整机小时价 × 指定时长 × 台数 | 脚本按单台向上取整到微美元后汇总。运行时间未知时只报单价 |
| 云主机预览 | `vm create --dry-run` 返回的价格、初始预扣和保盘费率 | 比较最低计费、计费模式和提前停机规则 |
| 沙盒估价 | 选定规格的单价、超时上限与数量 | 预留文件取回时间，核对服务端时长限制 |
| 文本模型估价 | 每次输入量、输出上限、调用次数和目录费率 | 取较高适用费率，不预设缓存优惠。图像、音视频需单独核价 |
| 最终结算 | 资源回执及对应预算下的用量 | 预扣释放额单列，避免重复计入实际支出 |

[quote.py](scripts/quote.py) 支持按标准规格或地区机型复核报价。以下为只读命令，`CLASS` 和 `MODEL_ID` 需替换为本次查询返回的标识。模型估价只使用数量，不会发送待处理的正文。

```sh
python3 -B scripts/quote.py vm --class CLASS --hours 2 --count 1
python3 -B scripts/quote.py sandbox --class CLASS --seconds 300
python3 -B scripts/quote.py model --model MODEL_ID --input-tokens 2000 --output-tokens 500 --count 10
```

### 执行前确认

助手应在同一次确认中列出计费项目、规格与数量、最晚结束时间、费用上限、允许传输的文件、输出位置和资源处理方式。涉及排队、开放网络、付费试跑、扩权或删除时，应明确列出相应动作。方案未变且已获授权的步骤无需重复确认。

未获得执行确认时，`yi.py` 将云主机创建请求转为预览，并拦截未列入只读范围的操作。只有用户确认当前方案后，助手才能传入 `--approved`。该参数由调用方提供，脚本本身无法验证对话中的授权。权限、配额与预算仍由平台执行。

提交前如发现项目、价格、规格、数据范围或清理计划发生变化，应更新方案并重新确认。一个任务涉及多项资源时，先汇总费用，再核对预算能否覆盖全部操作。

## 任务与结算

任务执行期间保留项目、操作 ID、资源 ID 和预算 ID，以便在网络中断后核对原请求。创建请求超时，先查询原操作和已分配资源。未确认原请求失败前，避免再次提交。

结束时分别核对四项结果。

| 核对项 | 完成依据 | 尚未完成时 |
| --- | --- | --- |
| 任务执行 | 退出码或作业状态符合预期 | 说明失败阶段及可恢复位置 |
| 结果交付 | 预期文件已生成，能在约定位置读取 | 标记待取回，说明恢复是否需要重新开机 |
| 资源清理 | 已按约定释放，或明确保留的资源与到期时间 | 列出仍可能计费的实例、磁盘和等待单 |
| 费用结算 | 回执已最终确认，实际支出与释放预扣分别列明 | 标记待结算，不把预扣当作最终费用 |

在有权查看的项目内，可通过以下命令回查已结束的主机。沙盒使用对应的 `sandbox receipt` 命令。

```sh
python3 -B scripts/yi.py operation list --profile NAME --output json
python3 -B scripts/yi.py vm receipt VM_ID --profile NAME --output json
```

当资源回执中 `final=true` 时，`total_micro` 除以 1,000,000 得到美元金额。`wallet_redacted=true` 表示钱包字段已隐藏，此时不能用返回的零值判断余额。

## 故障排查

| 现象 | 优先检查 |
| --- | --- |
| 客户端找不到 `yi-cloud` | 检查安装目录下是否直接包含 `SKILL.md`，排除重复安装与多套目录嵌套，重新打开会话 |
| 终端能用 CLI，助手找不到 | 在助手实际使用的终端运行 `yicloud --version`，检查其 PATH 和 Python 解释器 |
| 公开目录可查，账号操作被拒绝 | 核对 profile、环境变量覆盖、项目归属、Key 权限和工作区审批状态 |
| 返回空列表或候选不足 | 先检查 `failed_sources`，再看 `skipped` 中的时长、预算、供给和价格变化记录。部分硬件条件不计入该统计 |
| 预算足够仍无法提交 | 分别检查最低计费、预扣、余额、项目限额和资源配额 |
| 本地调用超时 | 先按操作 ID 查询云端状态。下载恢复或重新开机可能产生额外费用 |
| 任务结束后仍有费用 | 核对磁盘保留、工作区状态、已分配的 Spot 实例及回执是否最终结算 |

## 开发与测试

| 文件 | 职责 |
| --- | --- |
| [SKILL.md](SKILL.md) · [agents/openai.yaml](agents/openai.yaml) | 触发条件、处理流程、客户端展示信息 |
| [scripts/yi.py](scripts/yi.py) | CLI 定位、项目匹配、只读命令范围和执行确认检查 |
| [scripts/offers.py](scripts/offers.py) · [scripts/quote.py](scripts/quote.py) | 拉取目录、筛选候选、检查供给与复核报价 |
| [scripts/model.py](scripts/model.py) | 访问指定的模型接口，检查请求参数并保存响应 |
| [scripts/preview.py](scripts/preview.py) · [模拟数据](references/plan.json) | 离线比较任务期限、预算和可恢复条件。演示价格仅供测试 |
| [references/](references/README.md) | [连接](references/access.md)、[算力](references/compute.md)、[沙盒](references/sandbox.md)、[模型](references/models.md)和 [CLI](references/cli.md) 使用说明 |
| [test_skill.py](test_skill.py) · [test_preview.py](test_preview.py) | 命令检查、费用计算、选机与离线决策回归测试 |

在仓库根目录运行全部测试，或按模块单独执行。

```sh
python3 -B -m unittest discover -v
python3 -B -m unittest test_skill -v
python3 -B -m unittest test_preview -v
```

测试使用模拟目录、命令和计费数据，无需真实账号。修改选型规则时应同时检查多机多卡、单卡显存、候选缺货、预算临界值和不可中断任务。修改执行逻辑时应覆盖凭据冲突、未确认操作和重复提交风险。真实云环境的验证步骤见[验收场景](references/cases.md)。

通过 [Issues](https://github.com/WorldMind-Tech/yicloud-skill/issues) 提交反馈时，按[反馈模板](.github/ISSUE_TEMPLATE/feedback.md)记录客户端、操作系统、CLI 版本、复现步骤、预期与实际结果。涉及费用时注明预估、预扣和最终结算分别是多少。提交前移除凭据、个人信息、业务数据及未经处理的日志。
