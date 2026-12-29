# Yi Cloud Skill

[简体中文](README.md) · **English**

Yi Cloud Skill connects coding assistants such as Codex and Claude Code to Yi Cloud from your project directory. The assistant uses your project's dependencies and runtime requirements to compare virtual machines (VMs) and sandboxes, estimate model API costs, and manage resources through the local `yicloud` CLI after you approve a plan.

You can browse public machine types and prices without a Yi Cloud account. Before accessing project data or incurring charges, the assistant checks which project will be billed, what resources the task needs, how long it may run, and what data it may use. At the end of a run, it checks the outputs, remaining resources, and billing receipts separately.

[Capabilities](#capabilities) · [Installation](#installation) · [Project access](#project-access) · [Compute selection](#compute-selection) · [Costs and approval](#costs-and-approval) · [Results and billing](#results-and-billing) · [Troubleshooting](#troubleshooting) · [Development and testing](#development-and-testing)

> **Internal review** · Adapted from the community contribution `yi-cloud`. Commands follow [Yi Cloud CLI 1.0.0](https://github.com/WorldMind-Tech/yicloud-cli/releases/tag/yicloud-v1.0.0). Testing so far covers offline behavior. Client integration, live provisioning, and billing still need verification. Permission to redistribute the contribution outside the team is pending.

## Capabilities

| Service | What you can check or preview | What the assistant can do with your approval |
| --- | --- | --- |
| Virtual machines | Regions, architecture, CPU, memory, storage, GPUs, billing mode, and estimated initial hold | Provision a VM, connect to a specific instance, retrieve files, and stop or delete the VM as agreed |
| Sandboxes | Runtime limits, network access, workspace capacity, and cost at the timeout limit | Upload selected files, run commands, download results, and verify cleanup |
| Spot | Interruptible rates, recent availability signals, and pending requests | Submit or cancel a request and check which resources have already been allocated |
| GPU jobs and development environments | Job recipes, job status, workspaces, and project plans | Submit jobs, retrieve outputs, and manage workspaces where the installed CLI supports these actions |
| Model API | Available models, compatibility, and estimated costs for chat, embeddings, and reranking | Send approved inputs to the selected model and save the response to a new file |
| Usage and billing | Task budgets, resource usage, holds, released amounts, and final charges | Clean up remaining resources or recover an interrupted operation within the approved scope |

[SKILL.md](SKILL.md) defines how the assistant selects tools, when it asks for approval, and how it delivers results. Available operations depend on the installed CLI version, project permissions, and current capacity. The [CLI reference](references/cli.md) maps native commands to the scripts in this repository. The linked reference guides are in Chinese.

## Installation

### Requirements

- A local coding assistant that can load `SKILL.md` and read access to this private repository.
- Python 3.9 or later. Compute selection, quotes, and offline tests use the standard library.
- [Yi Cloud CLI](https://github.com/WorldMind-Tech/yicloud-cli/releases). Use the installer for your operating system, then verify the version in the terminal your assistant uses.
- The optional [HTTP model client](scripts/model.py) requires `requests`. On Windows, it also needs `keyring` to read a named profile from the system credential store.

```sh
python3 --version
yicloud --version
```

The commands below use `python3`. On Windows, substitute `py -3` or `python` as appropriate. You can run the offline tests before installing the CLI or configuring an account.

### Install the skill

The repository is named `yicloud-skill`. Clients load it as `yi-cloud`. Choose the command for your client and make sure `SKILL.md` sits directly inside the `yi-cloud` directory.

**[Codex](https://developers.openai.com/codex/skills/)**

```sh
git clone https://github.com/WorldMind-Tech/yicloud-skill.git "$HOME/.agents/skills/yi-cloud"
```

**[Claude Code](https://code.claude.com/docs/en/skills)**

```sh
git clone https://github.com/WorldMind-Tech/yicloud-skill.git "$HOME/.claude/skills/yi-cloud"
```

These paths install the skill for your user account. To limit it to one project, use `.agents/skills/yi-cloud` or `.claude/skills/yi-cloud` under that project's root. Keep this private repository out of commits to the host project.

If you already have a copy, check which directory the client loads and whether it contains local edits. Keep one active copy to avoid duplicate entries. For a Git installation, run `git status --short` in the installation directory. Save any changes you want to keep before running `git pull --ff-only`.

### Verify the installation

Reopen your client. Select `$yi-cloud` in Codex or enter `/yi-cloud` in Claude Code. A public catalog lookup is enough for the first check. To verify the scripts separately, run these commands from the root of this repository.

```sh
python3 -B scripts/yi.py --version
python3 -B scripts/offers.py --help
python3 -B scripts/offers.py vm --limit 1
```

The first two commands check the CLI and the local script. The third queries the live catalog and returns JSON with `checked_utc`, `catalog_rows`, and `candidates`. If the candidate list is empty, inspect `failed_sources` and `skipped`. A successful public lookup confirms catalog access. Verify project permissions separately.

## Project access

A Yi Cloud CLI **profile** stores local connection settings. The selected profile determines which credentials the assistant uses. GitHub repository access, the browser session for the Yi Cloud console, and local CLI credentials are managed separately.

For first-time setup, follow the [access guide](references/access.md) and run `yicloud configure` locally. Grant only the permissions the task requires. You can reuse an existing profile. Keep API keys, private SSH keys, and full configuration files out of chats, logs, and issues.

### Identify the project to bill

1. If you name a profile, the assistant checks that it exists and is configured.
2. Otherwise, `resolve-profile` matches the project directory name against configured profiles, ignoring case. It returns a name only for a unique match. In a monorepo, specify the subproject directory explicitly.
3. If there is no match, more than one match, or a credential override, confirm the intended project before continuing. Public price lookups remain available.
4. Use `doctor` to check the effective endpoint, workspace, cloud project, and permissions. Repeat this check whenever you switch projects.

Run the following commands from the skill repository root. Replace `PROJECT_DIR` with the path to your application or research project and `NAME` with the verified local profile name.

```sh
python3 -B scripts/yi.py profile list --output json
python3 -B scripts/yi.py resolve-profile --project-dir "PROJECT_DIR"
python3 -B scripts/yi.py doctor --profile NAME --output json
```

**Environment overrides.** When `YI_CLOUD_API_KEY` is set, `yi.py` blocks account operations that require a named profile. To use a saved profile, run the command in a child process that does not inherit this variable. To access a model directly with an environment credential, use the separate `--env` mode in the [model guide](references/models.md) and verify the project again. Never print the variable's value.

## Compute selection

The assistant checks the workload's entry point, dependencies, data location, and expected outputs within the scope you authorize. If there is no runnable script or compatible template, establish how the task will run before selecting a machine. Without comparable runs, the assistant marks runtime as unknown and reports only verified rates and limits.

### Choose a resource

| Workload | Start with | Check before committing |
| --- | --- | --- |
| Run a script or test once and retrieve a few files | Sandbox | Network access, command timeout, disk capacity, and time to retrieve results |
| Use SSH, customize the environment, or retain a disk | VM | Architecture, drivers, permitted source addresses, and disk charges after shutdown |
| Run a batch workload with a defined entry point, image, and outputs | GPU job | Machine support for the job recipe, input objects, and output paths |
| Return to the same development environment across sessions | Workspace | Storage mounts, runtime limits, and resources retained after stopping |
| Get predictions from a hosted model | Model API | Model capabilities, input type, request count, output limits, and permission to send data |

### Filtering and ranking

[offers.py](scripts/offers.py) queries standard classes and regional machine types. Specifying a region, architecture, or Spot restricts the search to regional machine types. The script filters out incompatible options and ranks machines that explicitly require no approval first. Within each approval group, it prefers options whose network is not marked `none`, then sorts by hourly price per machine. Comparing total job costs also requires runtime data from similar workloads.

| Option | Meaning |
| --- | --- |
| `--region`, `--arch` | Repeat the region option to include multiple regions. Architecture must match the catalog value. |
| `--vcpu`, `--memory-gb`, `--disk-gb` | Minimum CPU, memory, and disk capacity per machine. |
| `--gpu`, `--vram-gb` | GPU model keyword and minimum memory per GPU. Each GPU must meet the memory requirement independently. |
| `--gpus`, `--exact-gpus` | Minimum or exact GPU count per machine. Choose one. |
| `--count` | Number of machines in `offers.py`. Defaults to one. |
| `--hours`, `--seconds` | Reservation in hours for VMs or timeout in seconds for sandboxes. |
| `--budget-usd` | Budget filter for the entire batch. Requires a duration. |
| `--spot`, `--profile` | Search interruptible offers only. Supply a verified profile to check recent availability for each candidate. |
| `--limit` | Maximum number of candidates to return. Defaults to three. |

**Machines and GPUs.** This query requests two machines with exactly four GPUs each, for eight GPUs total. Each GPU must have at least 24 GB of memory. In the native `yicloud gpu find` command, `--count` means GPUs per machine.

```sh
python3 -B scripts/offers.py vm --exact-gpus 4 --vram-gb 24 --count 2 --hours 1
```

### Availability and Spot

Catalog lookups and quotes do not reserve capacity. Allocation depends on availability at creation time. A response with `capacity_confirmed: false` means this lookup has not secured any resources.

- **Recent shortages.** The script skips machines marked `recently_unavailable` and continues within the original region, budget, and hardware constraints.
- **Incomplete coverage.** The `failed_sources` field lists catalog sources that did not respond successfully. Report availability only for the regions checked.
- **Changing Spot supply.** With a profile, the script skips recently unavailable offers, missing signals, and changed prices, then checks the next candidate. Public pricing alone does not include this availability check.
- **No eligible options.** Review search coverage and recorded exclusions before asking whether to change the region, budget, or GPU type. Willingness to wait for capacity and willingness to accept interruptions are separate decisions.

Consider Spot only when the task can resume and you accept interruptions. A pending request can start a machine automatically when capacity becomes available. After cancellation, check for instances that may already have been allocated. See the [VM and Spot guide](references/compute.md).

## Costs and approval

The assistant estimates the batch cost during selection, checks the current quote and initial hold before execution, and reconciles the final receipt after the run. **The budget filter narrows the candidate list. Enforce spending limits on the platform separately.**

| Cost item | Basis | What to check |
| --- | --- | --- |
| Catalog estimate | Hourly rate per machine × duration × machine count | The script rounds each machine's cost up to the next microdollar before summing. If duration is unknown, report the unit rate only. |
| VM preview | Rate, initial hold, and disk retention rate returned by `vm create --dry-run` | Check the minimum charge, billing mode, and terms for stopping early. |
| Sandbox estimate | Rate for the selected configuration, timeout, and quantity | Leave enough time to retrieve files and check the service's time limits. |
| Text model estimate | Input per request, output limit, number of calls, and catalog rates | The estimate uses the higher applicable rates without cache discounts. Price image, audio, and video requests separately. |
| Final charges | Resource receipts and usage under the corresponding budget | Report released holds separately to avoid counting them as spending. |

[quote.py](scripts/quote.py) checks quotes for standard classes and regional machine types. The following commands are read-only. Replace `CLASS` and `MODEL_ID` with identifiers from the current catalog. Model estimates use token counts without transmitting the text to be processed.

```sh
python3 -B scripts/quote.py vm --class CLASS --hours 2 --count 1
python3 -B scripts/quote.py sandbox --class CLASS --seconds 300
python3 -B scripts/quote.py model --model MODEL_ID --input-tokens 2000 --output-tokens 500 --count 10
```

### Approval before execution

The assistant presents the billing project, configuration, quantity, latest end time, spending limit, files to transfer, output location, and cleanup plan in a single approval request. It calls out any queuing, network access changes, paid test runs, permission increases, or deletions. Steps already covered by an unchanged approval need no further confirmation.

Without approval, `yi.py` turns VM creation into a preview and blocks operations outside its read-only scope. The assistant may pass `--approved` only after you confirm the current plan. The caller supplies this flag. The script cannot verify consent given in a conversation. The platform enforces permissions, quotas, and budgets.

If the project, price, configuration, data scope, or cleanup plan changes before submission, review and approve the revised plan. For tasks that use several resources, compare their combined cost with the available budget.

## Results and billing

Keep the project, operation ID, resource ID, and budget ID for each run. If a creation request times out, check the original operation and any allocated resources before retrying. Resubmit only after confirming that the original request failed.

Check each outcome independently at the end of a run.

| Check | Evidence of completion | If still pending |
| --- | --- | --- |
| Execution | The exit code or job status matches the expected outcome. | Identify the failed stage and the point from which execution can resume. |
| Delivery | The expected files exist and are readable at the agreed destination. | Mark retrieval as pending and indicate whether recovery requires restarting a machine. |
| Cleanup | Resources have been released as agreed, or retained resources and their expiration times are documented. | List instances, disks, and pending requests that may still incur charges. |
| Settlement | The receipt is final, with actual charges and released holds reported separately. | Mark settlement as pending. Keep the initial hold separate from the final charge. |

Use these commands to review a completed VM run in an authorized project. Replace `VM_ID` with the original instance ID. For a sandbox, use the corresponding `sandbox receipt` command.

```sh
python3 -B scripts/yi.py operation list --profile NAME --output json
python3 -B scripts/yi.py vm receipt VM_ID --profile NAME --output json
```

When the receipt shows `final=true`, divide `total_micro` by 1,000,000 to obtain the charge in US dollars. If `wallet_redacted=true`, wallet fields are masked. A returned zero does not establish the actual balance.

## Troubleshooting

| Symptom | What to check first |
| --- | --- |
| The client cannot find `yi-cloud` | Confirm that the installation directory contains `SKILL.md` directly. Check for duplicate or nested installations, then start a new session. |
| The CLI works in your terminal but the assistant cannot find it | Run `yicloud --version` in the assistant's terminal. Check its PATH and Python interpreter. |
| Public lookups work but account operations fail | Verify the profile, environment overrides, project, key permissions, and workspace approval status. |
| The search returns too few candidates or none | Check `failed_sources`, then inspect `skipped` for duration, budget, supply, and price changes. Some hardware filters do not contribute to these counts. |
| Submission fails despite sufficient budget | Check minimum charges, holds, available balance, project limits, and resource quotas separately. |
| A local call times out | Look up the cloud operation by ID first. Resuming a download or restarting a VM may incur charges. |
| Charges continue after the job ends | Check retained disks, workspace state, allocated Spot instances, and whether the receipt is final. |

## Development and testing

| File | Responsibility |
| --- | --- |
| [SKILL.md](SKILL.md) · [agents/openai.yaml](agents/openai.yaml) | Activation criteria, assistant workflow, and client display metadata |
| [scripts/yi.py](scripts/yi.py) | CLI discovery, profile matching, read-only command rules, and approval flag checks |
| [scripts/offers.py](scripts/offers.py) · [scripts/quote.py](scripts/quote.py) | Catalog queries, candidate filtering, availability checks, and quotes |
| [scripts/model.py](scripts/model.py) | Model API requests, parameter validation, and response storage |
| [scripts/preview.py](scripts/preview.py) · [Test fixture](references/plan.json) | Offline evaluation of deadlines, budgets, and resumability using synthetic prices |
| [references/](references/README.md) | Guides for [access](references/access.md), [compute](references/compute.md), [sandboxes](references/sandbox.md), [models](references/models.md), and the [CLI](references/cli.md) |
| [test_skill.py](test_skill.py) · [test_preview.py](test_preview.py) | Regression tests for commands, pricing, resource selection, and offline decisions |

Run the full suite or either module from the repository root.

```sh
python3 -B -m unittest discover -v
python3 -B -m unittest test_skill -v
python3 -B -m unittest test_preview -v
```

The tests use simulated catalogs, commands, and billing data. They require no cloud account. When changing selection rules, check multiple machines and GPUs, per-GPU memory, shortages, exact budget limits, and uninterrupted workloads. For execution changes, cover credential conflicts, unapproved actions, and duplicate submissions. See the [acceptance scenarios](references/cases.md) for live integration checks.

To report a problem, open an [issue](https://github.com/WorldMind-Tech/yicloud-skill/issues) using the [feedback template](.github/ISSUE_TEMPLATE/feedback.md). Include the client, operating system, CLI version, reproduction steps, expected behavior, and actual outcome. For billing issues, distinguish the estimate, initial hold, and final charge. Remove credentials, personal information, business data, and raw logs before submitting.
