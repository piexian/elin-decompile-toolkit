# Elin 反编译考据工具箱

[English](README_en.md)

> [!TIP]
> **懒人安装：把这句话发给你的 Agent**
>
> ``` bash
> 帮我安装 `piexian/elin-decompile-toolkit` 这个 Agent Skill。优先运行 `npx skills add piexian/elin-decompile-toolkit -y`；如果 GitHub 不可用，改用 `https://gitcode.com/PIEXIAN/elin-decompile-toolkit.git`。安装后确认 `SKILL.md` 和 `scripts/` 同级，并运行 `python -m scripts --help` 验证。
> ```
给 AI Agent 用的 [Agent Skill](https://skills.sh)：从本地《Elin》提取官方数据、反编译源码、比较 Stable/Nightly 版本、生成 wiki 草稿和本地知识库。

## 安装

需要已安装《Elin》和 Python 3.8+；反编译另需 .NET SDK 10+ 与 `ilspycmd`。图片裁剪需要 Pillow。

```bash
npx skills add piexian/elin-decompile-toolkit -y
```

国内 GitHub 访问不畅时：

```bash
npx skills add https://gitcode.com/PIEXIAN/elin-decompile-toolkit.git -y
```

只临时使用、不安装：

```bash
npx skills use "https://github.com/piexian/elin-decompile-toolkit" --skill "elin-decompile-toolkit" > skill.txt
```

常用安装参数：

```bash
npx skills add piexian/elin-decompile-toolkit -g                    # 全局安装
npx skills add piexian/elin-decompile-toolkit -a zcode -a codex     # 指定 Agent
npx skills add piexian/elin-decompile-toolkit --copy                 # 复制而非链接
```

也可手动把整个目录复制到 Agent 的 skills 目录，例如 `~/.agents/skills/`、`~/.claude/skills/` 或项目 `.agents/skills/`；保持 `SKILL.md` 与 `scripts/` 同级。

依赖由 Agent 先检查，默认不自动安装；你同意后静默执行。npm/PyPI 失败时只对当前命令回退国内镜像。安装细节见 [SKILL.md](SKILL.md)。

## 可选：接入 Elin MCP

| 服务 | 用途 |
|---|---|
| 远程 `elin` | 查询源码索引、Wiki、表结构和 ID，无需本地安装 |
| `elin-runtime` | 控制运行中的游戏，执行 C#、命令、截图、日志和热加载 |

让 Agent 按 [官方 MCP 流程](https://mcp.elin-modding.net/llms.txt) 配置；Runtime 需要 Mod、Node.js 20+ 和客户端重启。正常游玩时关闭 Runtime MCP。

## 使用

```bash
python -m scripts check --game <游戏目录>
python -m scripts workspace init --channel stable --version <版本> --game <游戏目录> --root work
WS=work/stable/<版本>
python -m scripts data extract --workspace "$WS" --game <游戏目录> --all
python -m scripts decompile --workspace "$WS" --game <游戏目录> --project
python -m scripts lookup thing 奶酪 --workspace "$WS"
python -m scripts corpus build --workspace "$WS"
python -m scripts chunks --workspace "$WS"
```

所有产物保存在 `work/<channel>/<version>/`，正式版和夜间版分开。

| 命令 | 用途 |
|---|---|
| `data extract --all` | 提取官方语言包及全部 30 张核心 `Source*` 数值表（物品、配方、材质、元素、角色、地点、任务、神祇、状态、公式、地图与机制表等） |
| `decompile` / `source split` | 反编译源码并按类拆分 |
| `diff code` / `diff lang` | 比较两个隔离版本的源码和语言表 |
| `lookup` | 按官方中/英/日名称或 ID 查询 |
| `corpus build` / `chunks` | 构建 RAG 语料和 AstrBot 上传块 |
| `pages` / `sprites` | 生成角色、地点、神祇草稿并裁剪图集 |
| `scripts/build_race_base_tabx.py` | 独立脚本（仅标准库）：从 `data` 目录生成种族 `Data:Race/Base.tabx`（JsonConfig），可离线产出 `.tabx` 或加 `--upload` 上传至目标 MediaWiki |
| `ylvapedia fetch` / `pages enrich-ylvapedia` | 缓存并生成带来源的外部补充审阅稿 |
| `scripts/chara_panel.py` | 独立脚本（仅标准库）：按角色 id 模拟生成面板（元素区间与潜力、DV/PV、AI 参数），输出 Monster SMW 模板草稿 |
| `scripts/build_chara_panel_tabx.py` | 独立脚本（仅标准库）：批量模拟角色面板与专长，生成平铺的 `Panel.tabx` 与 `PanelNotes.tabx`（供站点 Lua 模块渲染） |

官方中文名和本地游戏数据优先，禁止自译；Ylvapedia 只作补充。`ilspycmd` 输出严格按 UTF-8/GBK 检测；语言包 `*r` 表示随机名字，通常应查 `aka` 或 `detail`，不是固定原名占位。不要混用版本或使用部分解析结果。

## 参考：社区角色生成模拟代码

Ylvapedia 用户页 [User:びゃっこ](https://ylvapedia.wiki/wiki/User:%E3%81%B3%E3%82%83%E3%81%A3%E3%81%93#キャラ生成シミュレーション用コード) 的 `cs.eval` C# 代码（`Unkokko`）展示了角色生成面板的取数链路：种族/职业 `elementMap`（含属性与默认 1 级技能）、`Element.GetSourceValue` 等级缩放、`Skill.GetSourcePotential` 技能潜力、`Feat.Apply`、`Chara.DV/PV` 与 `Tactics` 的 AI 参数回退。该页 2026-12-24 版本有多处实现错误（`curve` 常数、最小/最大累加、技能潜力写入元素值、DV/PV 重复累加、Tactics 角色 ID 回退缺失等），只能作为源码方法链索引；按本地反编译源码与 `data/` 重算，缺少 uid 种子时只能给出期望与区间。

该工作流已实现为独立脚本 `scripts/chara_panel.py`：`python3 scripts/chara_panel.py --data-dir work/stable/23.362.1/data <角色id>...`，默认输出到标准输出，支持 `--out-dir`、`--level` 与 `--template`。

批量预生成（供 `模块:MonsterPanel` 读取的 `Data:Chara/Panel.tabx` 与 `Data:Chara/PanelNotes.tabx`）使用共享模拟库 `scripts/chara_sim.py` 与生成器 `scripts/build_chara_panel_tabx.py`（生成时会校验所有单元格无换行控制符且不超过 400 字符；`PanelNotes` 已存在时不覆盖）：

```bash
python3 scripts/build_chara_panel_tabx.py --stable-dir work/stable/23.362.1/data \
  --extra-chara imotonekomaton=/path/to/Nightly/data --out-dir build/panel-tabx
```

`PanelNotes.tabx` 的人工补充与覆盖独立维护；也可用 `--notes-json <种子.json>` 首次生成种子内容。

完整参数、版本 diff、知识库、MCP 安装和故障处理见 [SKILL.md](SKILL.md)。
