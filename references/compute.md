# 云主机、Spot 与核账

## 从实时目录推荐

用 `OFFERS --help` 看完整参数。只传当前任务的约束，下面各行是独立模板。未知参数连同选项一起省略，金额单位为美元。

```text
OFFERS vm
OFFERS vm --exact-gpus 4 --count 2 --hours 1
OFFERS vm --arch ARCH --vcpu CORES --memory-gb RAM --disk-gb DISK --hours HOURS --count COUNT --budget-usd TOTAL
OFFERS vm --gpus CARDS --vram-gb PER_GPU --gpu TYPE_FRAGMENT --region REGION
OFFERS sandbox --vcpu CORES --memory-gb RAM --seconds TIMEOUT --count COUNT
OFFERS vm --spot --profile NAME --gpus CARDS --hours HOURS
```

1. 每次先用 `yicloud region list --output json` 发现当前地区，再用 `yicloud machine-type list --region REGION --output json` 逐区拉取。未限定地区、架构或 Spot 时还用 `yicloud class list --output json` 比较平台调度的标准规格。`--region` 可重复指定。地区和硬件名称使用本次目录的标识。目录失败时检查 `failed_sources`，只报告已查范围，不能用旧列表补齐。
2. `--vcpu`、`--memory-gb`、`--disk-gb`、`--gpus` 都是每台最低要求。严格卡数用 --exact-gpus 代替 --gpus，`--vram-gb` 是每张卡的最低显存，`--gpu` 匹配型号中的字符串。核实驱动、指令集、网络和数据驻留要求。不要用多卡显存之和替代单卡需求。`--count` 是整机台数，按每台相同时长估算。只给预算时先了解运行量，可先报单价。
3. 过滤服务类型、硬件、时长、近期缺货和整批预算。按需结果排除仅限 Spot 的机型。优先无需审批且网络适用的项，同等条件按价格排序。`--limit` 控制候选数。标有 `invitation_required` 的候选先核实工作区审批。`recently_unavailable` 反映近期下单情况，未标记也无法保证空闲。`capacity_confirmed=false` 表示尚未分配容量。未查到候选时区分查询失败、约束、超预算和缺货。
4. 允许中断时单独查询 `--spot`，不能将按需地区或机型直接套用。只看公开价可不传 profile。传入已核实的 `--profile NAME` 时，脚本为入选项调用 `yicloud spot availability`。根据 `level`、`observed_at`、近期尝试及中断情况选择，说明价格和稳定性的取舍。若状态未知或无有效样本，不报成功率。脚本会跳过近期缺货、信号缺失或价格变化的候选，并依序补位。结果不足时可扩大 `--limit` 查更多候选，禁止擅自排队。
5. 输出查询时间、适用条件、首选和备选、未知项及价格。单价最低不一定总成本最低，比较不同性能的方案时说明运行时间依据。未提供预算时不设上限，不用账户余额推导用户愿意支付的金额。

## 复核报价

```text
QUOTE vm --class CLASS --hours HOURS --count COUNT
QUOTE vm --region REGION --machine-type TYPE --hours HOURS --count COUNT
QUOTE vm --region REGION --machine-type TYPE --spot --hours HOURS --count COUNT
YI vm list --profile NAME --label project=PROJECT --all --output json
```

`QUOTE vm` 调用 `yicloud vm create --dry-run`。以本次试算的 `total_initial_hold_usd` 为整批首次预扣，`total_running_usd_per_hour`、`total_stopped_usd_per_hour` 分别为整批每小时运行和停机保留费。`minimum_seconds`、`minimum_charge_micro` 为单台最低计费。`per_second` 按实际开机时间结算，`prepaid` 提前停机不退租金。已有 VM 使用自身价格和 `billing_mode`。沙盒改用[沙盒估价](sandbox.md)。

核对实时报价与候选是否一致。目录、试算、Spot 信号均不会锁定库存。创建前复查规格及价格，超预算或失效时停下，给出重新查询后的选项。用户确认的范围应涵盖上传、运行和收尾动作。

## 已获批的云主机任务

1. 确认 `NAME`、项目、批次、预计费用、运行上限和 SSH 来源。核对 SSH 实际出口，用指定公钥和最小必要 CIDR，例如单个 IPv4 用 /32。不得上传私钥、共享宽泛白名单或把跨机私网连通作为前提。
2. 每台单独创建并记录返回的 ID、运行期限和幂等键。示意参数必须与已批报价一致。用 shell 的单个参数传公钥全文，`PUBLIC_KEY` 不是公钥文件名。

```text
YI --approved vm create --profile NAME --region REGION --machine-type TYPE --hours HOURS --label project=PROJECT --label run=RUN --ssh-public-key "PUBLIC_KEY" --allowed-cidr CIDR --idempotency-key REQUEST_ID --output json
YI vm wait ID --profile NAME --state running
YI vm get ID --profile NAME --output json
YI --approved vm ssh ID --profile NAME --identity-file PRIVATE_KEY_PATH --command "uname -m && df -h"
```

3. 标准规格用 `--class CLASS` 替换地域与机型。Spot 直开另传 `--spot --expected-spot-price-micro-per-hour PRICE_MICRO`。需要锁定计费模式时，核对版本后可用 `--input-json FILE` 传 `expected_billing_mode`，不得在文件中写入私钥、Token。
4. 按 `ssh_user` 与 `public_ip` 用 SCP 传必要文件，保留主机密钥校验。核对环境、依赖、磁盘、驱动，先跑授权样例再执行完整命令。记录版本、随机种子、配置、日志、退出码与耗时。断开 SSH 后仍计费，用可恢复方式运行长任务，并将检查点及时取回机外。到达预算或截止时间前按已批方案收尾。
5. 用 `vm get`、`vm list --state running` 检查。连接故障依次看 `vm network ID`、`vm diagnose ID`、`vm serial ID`，不要输出含秘密的启动日志。主机操作只对授权 ID 使用 `YI --approved vm ... --profile NAME`。

| 操作 | 注意事项 |
|---|---|
| `stop ID`、`start ID --hours H`、`renew ID --hours H` | 停机后等 `vm wait ID --state stopped`。启动和续租先重新估价与确认，预付主机按剩余租期处理 |
| `reboot ID`、`reinstall ID --yes` | 重启影响在跑任务，重装清空系统盘。先说明影响并确认范围 |
| `allowlist ID --allowed-cidr CIDR` | 替换整份清单，保留项逐条重复传参。核对 `vm network` 的能力、当前版本与生效状态 |
| `rotate-ip ID --yes` | 会断开连接，旧动态 IP 可能丢失。核实剩余次数，完成后重新取地址 |

## Spot 直开、排队和订阅

```text
YI spot availability --profile NAME --kind vm --region REGION --machine-type TYPE
YI spot history --profile NAME --kind vm --region REGION --machine-type TYPE
YI spot list --profile NAME
YI spot get REQUEST_ID --profile NAME
```

也可按 `--gpu` 和 `--strategy` 查询当前 CLI 支持的组合。没有历史尝试时，不据此推算成功率。查询不保留容量。只有允许中断、能保存检查点时才建议 Spot。

- 获批后可用 `YI --approved spot request --profile NAME --kind vm --region REGION --machine-type TYPE --max-price HOURLY_USD --wait WAIT_DURATION --runtime RUN_DURATION --ssh-public-key "PUBLIC_KEY" --allowed-cidr CIDR --idempotency-key UUID`。等待单可在后台自动开机。上限是整机小时价，等待时间与运行时长分开计算。沙盒改为 `--kind sandbox`，删除 SSH 参数，按秒或分钟限定时长。
- `spot subscribe` 只订阅，需指定报价条件、最高小时价和等待时长。`--notify-email`、`--fallback-region`、`--auto-recover` 分别涉及对外通知、跨区和额外恢复，需单独覆盖。`spot cancel REQUEST_ID` 会取消等待或关闭恢复，已经开出的机器还要单独处置。

## 恢复与核账

创建回包丢失时，先在原设备、原端点、原 profile 下用 `YI operation list --profile NAME` 查单。恢复可能有副作用，获授权后用 `YI --approved operation recover OPERATION_ID --profile NAME` 恢复。按批次标签查 `vm list` 或 `sandbox list`。同一次请求重试只用相同参数和原幂等键，避免重复创建。网络修改超时还需复用原 `--version`。

核对输出、取回结果后再按授权删除。停机保留仍收费，保留期限看当前资源和平台规则，期满可能销毁。没有删除授权时，报告机器 ID、状态、截止时间及剩余费用。

```text
YI --approved vm delete ID --profile NAME --yes
YI vm wait ID --profile NAME --state deleted
YI vm receipt ID --profile NAME --output json
```

沙盒用相同的 `sandbox wait`、`sandbox receipt`。`final=true` 后以 `total_micro / 1000000` 汇总美元实付，不把 `released_micro` 计入费用。需要明细时用 `--format csv`，再查列表和 Spot 等待单，排除遗漏。

[官方云主机指南](https://theyilabs.com/docs/cloud/zh/guides/vms.html) · [网络和配额](https://theyilabs.com/docs/cloud/zh/reference/quotas.html) · [API 和幂等](https://theyilabs.com/docs/cloud/zh/reference/api.html)
