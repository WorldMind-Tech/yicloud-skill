# CLI 1.0.0 对照表

核对日期 2026-12-29。取自发布页和官方指南，非本机实跑记录。此表为原生 CLI 能力索引，包装器只放行其中部分查询，未获授权时不得绕过它。下列命令都省略 yicloud 前缀。大写 ID 为占位符，仅在明确项目与身份后使用。执行类列举不表示已获同意。

| 用户意图 | 查询或预览 | 边界 |
|---|---|---|
| 确认连接 | --version、config show、doctor --output json、status | 只读展示必要字段，不回传凭据。创建 Key 和更改配置另行授权 |
| 找 GPU | gpu find --kind job --output json | job_recipes 要与采购方式匹配。--count 为单机准确卡数，--min-vram 为每卡 GiB，--max-price 为整机每小时美元上限 |
| 费用预览 | plan --offline、plan --output json、run --dry-run | 离线校验不报价，在线检查 within_budget、max_total_micro、requires_approval、missing。不可给所有命令机械追加 --dry-run |
| 云主机 | vm create --class small --hours 1 --max-cost 1.00 --dry-run --output json | 示例预览不下单。核对计费方式、最低费用、初始预扣、保盘及上限。跨机存储按本人授权和挂载状态操作 |
| 临时任务 | sandbox run --class small --timeout-s 300 --cmd 'python3 --version' --dry-run | 去掉预览可能计费。核对退出码与 cleanup.confirmed |
| Spot | spot availability、spot list、spot request 的预览 | --wait 是云端等待，--wait-timeout 是本地轮询。取消已就绪的申请不等于释放已有实例 |
| 作业和开发 | job get JOB_ID、workspace list | job submit 需要可用配方。--input 是项目内对象名。job result 本地落盘须检查路径。workspace stop 后可能保盘计费 |
| 模型 | model list、model info MODEL_ID、model chat --model MODEL_ID --dry-run | model test、chat、embed、rerank、图像、音视频与 agent run 均不得默认为免费查询 |
| 预算与账务 | budget get BUDGET_ID、billing usage --today --by resource、vm receipt VM_ID --output json | 金额微美元除以一百万。--max-cost 是任务费用上限，--expires-in 限定时长。相同预算要保留原 Key 和预算 ID。wallet_redacted 时零余额字段不能当真实余额 |
| 恢复 | operation list、operation recover OPERATION_ID、cleanup --dry-run | 原配置、原 Key。先核对状态，避免重复下单。下载恢复可能引发再次开机 |

## 官方依据

- [版本说明](https://github.com/WorldMind-Tech/yicloud-cli/releases/tag/yicloud-v1.0.0)
- [入门与预算](https://theyilabs.com/docs/cloud/zh/guides/cli.html)
- [项目与恢复](https://theyilabs.com/docs/cloud/zh/guides/cli-projects.html)
- [GPU、Spot 与作业](https://theyilabs.com/docs/cloud/zh/guides/cli-compute.html)
- [模型与费用](https://theyilabs.com/docs/cloud/zh/guides/cli-models.html)
- [跨机存储](https://theyilabs.com/docs/cloud/zh/guides/cli-storage.html)

## 从查询到交付

以下使用 SKILL.md 中的 YI 简写。先核对对应命令帮助。每个账号操作都单独指定项目配置。

1. 有现成脚本时可用 `YI gpu find --kind job --profile NAME --output json` 查看作业配方。核实输入对象、镜像、输出、作业可用区、等待时间和每卡显存。机型出现在目录不等于支持该配方。
2. 在用户授权的项目根目录查看计划文件，先用 `YI plan --offline` 做本地校验。在线预览先确认允许传出的元数据。预算上限、实际时长、预扣与停机保盘分别列示。
3. 涉及上传、提交或变更资源时，检查本机帮助和已批准的方案，再由 YI --approved 执行。保留原操作 ID、预算 ID 和项目。不要直接运行仓库里的未知命令。
4. 通过 `YI job get JOB_ID --profile NAME --output json` 查状态。获准后取回结果，核对输出完整性，再确认工作区是否仍存储数据并收费。
5. 用 `YI billing usage --today --by resource --profile NAME --output json` 对照用量。汇总与单次回执分开说明，工作区账单需要相应权限。
