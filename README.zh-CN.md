<p align="center">
<img src="assets/banner.png" alt="Maestro: the strongest model plans and reviews, smaller models build" width="100%">
</p>

<p align="center">
<a href="LICENSE"><img src="assets/badges/license.svg" alt="License: Apache-2.0"></a>
<a href="https://github.com/aezzatelashry/maestro/releases/latest"><img src="assets/badges/version.svg" alt="Latest version"></a>
<a href="https://code.claude.com"><img src="assets/badges/claude-code.svg" alt="Claude Code plugin and skill"></a>
</p>

<p align="center">
面向 Claude Code 的成本感知多模型编排
</p>

**Language:** [English](README.md) | [العربية](README.ar.md) | [Français](README.fr.md) | [Español](README.es.md) | 简体中文

<!-- source-hash: 3a9a2483830e8ab5 -->

> 本页是机器翻译，没有任何会说中文的人审阅过。英文版 [README.md](README.md) 是准确的参考；如果两者有出入，以英文版为准。

**Maestro** 是一个 Claude Code plugin。你手上最强的模型（Fable；没有 Fable 时用 Opus）负责规划、指挥和审查，较小的模型（Opus、Sonnet、Haiku）负责构建。每个任务都交给能做好它的最小模型。

大多数实现工作不需要最贵的模型，审查和判断才需要。Maestro 把两者分开。

最新版本：**3.10.1**（2026-12-07）。每个版本的变更见 [CHANGELOG.md](CHANGELOG.md)。

## 工作方式

```mermaid
flowchart TD
    R["你的请求"] --> A["想法放大器<br>3 个选项"]
    A --> S["请求澄清器<br>4 行，含假设"]
    S --> X["执行提示词<br>保存为文件<br>（中型或大型）"]
    R -.->|"idea: ..."| C["议会<br>3 个备选方案"]
    C -.->|"然后等待你的批准"| X
    X --> P["Maestro 制定计划"]
    R -->|"修复或小改动"| P
    P --> O["Opus<br>复杂逻辑"]
    P --> M["Sonnet<br>常规构建"]
    P --> H["Haiku<br>机械性工作"]
    O --> V["Maestro 审查"]
    M --> V
    H --> V
    V --> D["完成，附证据"]

    classDef maestro fill:#E8B04B,stroke:#101A2E,color:#101A2E,font-weight:bold
    classDef worker fill:#F4EBD9,stroke:#101A2E,color:#101A2E
    classDef io fill:#101A2E,stroke:#E8B04B,color:#F4EBD9
    class A,S,P,V maestro
    class C,O,M,H worker
    class R,X,D io
```

## 控制页面

![Maestro 控制页面，“今日”视图，使用示例数据](assets/dashboard.png)

截图由 `scripts/readme_assets.py` 根据 `assets/sample/` 中的示例 ledger 生成。图中的数字是示例数据，不是实测值。

这是一个本地页面，用来查看和管理 Maestro，无需手动打开文件。说 «لوحة الإدارة»（“管理面板”），或在 plugin 文件夹中运行 `python3 scripts/ui.py`（Windows：`py -3 scripts\ui.py`）。服务器只监听 `127.0.0.1`，不发起任何出站连接。更多内容见 [docs/control-page.md](docs/control-page.md)。

## 安装

有两种方式，二选一，不要两个都装。

### A. 作为 plugin 安装（推荐）

在 Claude Code 中：

```
/plugin marketplace add aezzatelashry/maestro
/plugin install elashry-maestro@maestro
```

以后更新：

```
/plugin marketplace update maestro
```

运行：`/elashry-maestro:maestro`

### B. 作为独立 skill 安装

独立 skill 名为 **Elashry Pro Maestro-skill**（`elashry-pro-maestro-skill`）。从 [latest release](https://github.com/aezzatelashry/maestro/releases/latest) 下载 `elashry-pro-maestro-skill.zip`，解压到 `~/.claude/skills/`，或者运行下面的命令。

更新时，删除 `~/.claude/skills/elashry-pro-maestro-skill` 后重复上述步骤。

macOS / Linux：

```bash
curl -L -o /tmp/elashry-pro-maestro-skill.zip https://github.com/aezzatelashry/maestro/releases/latest/download/elashry-pro-maestro-skill.zip
mkdir -p ~/.claude/skills && unzip -o /tmp/elashry-pro-maestro-skill.zip -d ~/.claude/skills
```

Windows（PowerShell）：

```powershell
Invoke-WebRequest https://github.com/aezzatelashry/maestro/releases/latest/download/elashry-pro-maestro-skill.zip -OutFile "$env:TEMP\elashry-pro-maestro-skill.zip"
Expand-Archive "$env:TEMP\elashry-pro-maestro-skill.zip" "$HOME\.claude\skills" -Force
```

运行：`/elashry-pro-maestro-skill`

Maestro 需要 Claude Code。plugin 还需要 Python 3.10 或更新版本，仅使用标准库。见 [requirements and install](docs/requirements-and-install.md)。写入 ledger 的 hooks 和内置的五个 agent 只随 plugin 提供，独立 skill 不包含。

## 首次使用

说 "maestro" 或 «المايسترو»（“指挥家”），或者运行与你的安装方式对应的命令。其余都是普通的话，不需要记任何命令。

- 带着任务说，Maestro 就去执行；只是打招呼或没有具体内容时，它会显示选项菜单（«القائمة»（“菜单”））。
- 任何构建新东西的请求，都会先显示想法放大器：按你原样的请求、一个更大的版本和一个不同的角度。«زي ما قلت»（“按我说的做”）会按原样执行。
- «فكرة: ...»（“想法：……”）或 `idea: ...` 启动议会模式：三个备选方案和一个执行提示词，然后停下来等待批准。
- «ورّيني الخطة الأول»（“先给我看计划”）只给出计划，在你批准之前不会有任何 executor。«صرفنا قد إيه»（“我们花了多少”）给出基于 ledger 的花费与质量报告。

## 功能

| 模式 | 作用 | 详情 |
|---|---|---|
| 规划与审查 | 评估请求规模，把计划写成任务表，把每个任务分配给能做好它的最小模型，并亲自审查工作：看 diff 和检查结果，而不是 executor 的报告 | [modes](docs/modes.md) |
| 想法放大器 | 任何构建新东西的请求：按你原样的请求、一个更大的版本和一个不同的角度，各自附上产生它的思路，以选项形式给出（`references/amplify.md`） | [modes](docs/modes.md) |
| 请求澄清器 | «فهمت طلبك كده»（“我是这样理解你的请求的”）：四行（目标、产出、限制、完成的标准）加上写明的假设；它被设计成只在错误假设会导致返工、向外发送内容或不可逆操作时才停下（`references/sharpen.md`） | [modes](docs/modes.md) |
| 即时提示词 | 按固定模板（九个部分，包括交付）生成的执行提示词文件，不经过议会，也没有第二次停顿；文件中会注明没有独立的批评意见（`references/templates/prompt.md`） | [modes](docs/modes.md) |
| 每条消息 | 每条消息都会有一个 hook 提醒模型：把消息归为问题、小改动或构建，并以一行状态开头来回复；一次只做一个目标，其余的在队列里等待，在做目标之外且你没有要求的工作之前会先停下来。执行计数器给出估算，并在每个数字旁写明来源（`references/every-message.md`）；这些是给模型的指令，没有在真实使用中试过，`{"every_message": false}` 可将其关闭 | [modes](docs/modes.md) |
| 议会模式 | 把一个想法变成三个备选方案和一个执行提示词，分三种规模：快速、标准和完整 | [council](docs/council.md) |
| 文档 | 投标文件、提交材料、项目报告、演示文稿和 BOQ。每个数字都追溯到来源，不编造任何内容 | [modes](docs/modes.md) |
| 控制页面 | 用于查看 ledger、想法、你的规则和设置检查的本地页面 | [control page](docs/control-page.md) |
| Ledger 与报告 | 每次 subagent 运行都由 hook 在 `~/.claude/maestro/ledger.jsonl` 中记录为一行；报告按模型和类型汇总 | [ledger](docs/ledger.md) |
| 清单 | 已安装的 plugin、skill、MCP 服务器和 hook 的只读列表 | [inventory](docs/inventory.md) |

## 文档

每个页面也有阿拉伯语版本，位于 `docs/ar/`。其他语言链接到英文页面。

| 页面 | 内容 | 阿拉伯语 |
|---|---|---|
| [What it does and how to use it](docs/modes.md) | 每种模式以及启动它的话 | [ar](docs/ar/modes.md) |
| [Council mode](docs/council.md) | 规模、席位、实测成本 | [ar](docs/ar/council.md) |
| [Control page](docs/control-page.md) | 各部分、安全性、可以写入的内容 | [ar](docs/ar/control-page.md) |
| [Ledger and report](docs/ledger.md) | ledger 命令、Fable 覆盖范围、优先级 | [ar](docs/ar/ledger.md) |
| [Inventory](docs/inventory.md) | 清单列出的内容和值得一看的部分 | [ar](docs/ar/inventory.md) |
| [Requirements and install](docs/requirements-and-install.md) | 要求和两种安装路径 | [ar](docs/ar/requirements-and-install.md) |
| [Hooks](docs/hooks.md) | 四个 hook、如何关闭它们、状态栏 | [ar](docs/ar/hooks.md) |
| [Files and private files](docs/files.md) | 仓库中和 `~/.claude/maestro/` 中有什么 | [ar](docs/ar/files.md) |
| [Known limitations](docs/limitations.md) | 完整列表 | [ar](docs/ar/limitations.md) |
| [Coming from fable-conductor](docs/migrating.md) | 从已停用的 skill 迁移 | [ar](docs/ar/migrating.md) |

## 已知限制

- 有几种模式只是给模型的指令，不是强制执行的代码。想法放大器、请求澄清器、即时提示词和“每条消息”更新还没有在真实使用中试过；菜单、仅计划、watch、dashboard、audit、owner profile 和 evolve 模式也没有端到端运行过。
- Hook 只负责记录和通知，无法让模型使用某个工具或遵守某条规则。
- Windows：完整的测试套件于 2026-12-07 在 GitHub Actions 的 Windows runner 上运行过（Python 3.10、3.12 和 3.14），hooks 在一台 Windows 11 机器上手动试过。未测试：日常使用的真实 Windows 机器、OneDrive 上的文件夹或网络共享、会锁定文件的杀毒软件，以及 macOS。检查只在 Windows 上运行。
- 除英语和阿拉伯语以外的翻译都是机器翻译，没有任何会说该语言的人审阅过。英文版是参考。

359 个自动化测试在 GitHub Actions 的 Windows 上运行，另外还有 `ruff check` 和 `ruff format --check`。完整列表见 [docs/limitations.md](docs/limitations.md)。

## 许可证

Copyright 2026 Ahmed Elashry。基于 [Apache License 2.0](LICENSE) 授权。

你可以使用、修改和分享 Maestro，包括商业用途。如果你分享副本或修改后的版本，必须：

- 附上 [LICENSE](LICENSE) 和 [NOTICE](NOTICE) 文件，其中包含作者姓名；
- 标明你修改过的文件。
