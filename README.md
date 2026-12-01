# Agent Skills

WorkBuddy skill 的公开仓库。当前收录三个条目：

| Skill | 用途 | 触发场景 |
| :--- | :--- | :--- |
| `zh-web-typography` | 中文网页排版规范与实现方案：中英文/数字混排、全角标点收窄、标点禁则、孤行与断词保护、断点换行、标题视觉居中、字号行高节奏、产品名不换行、文案本地化。附 CSS 基线、断行工具类、审计脚本与验收数值表。 | 搭建/改造中文站点、落地页、官网、产品页、文档站、博客；诊断页面「看起来不专业」的排版原因；定义设计系统字阶 token；交付前排版走查。 |
| `wg-screenshot-to-ppt` | 将截图或图片转换为可编辑 PowerPoint。支持按原图还原、按讲解目的重排、只保留关键画面三类做法，交付可编辑 PPTX 与逐页核对。 | 课件、汇报、营销素材、操作教程转 PPT；长图拆页；现有 PPT 插入/替换页面。 |
| `wg-c-drive-cleaner` | Windows C 盘安全清理：先只读扫描、出报告、用户确认，再按白名单分类清理；区分 GREEN/YELLOW/RED 风险，禁止触碰用户文档、代码与系统关键文件。 | C 盘空间不足、临时文件/缓存/更新缓存清理、磁盘占用报告。 |

## 安装

把 `skills/<name>/` 整个目录复制到 `~/.workbuddy/skills/<name>/`，新开会话即可加载。

## 目录结构

### zh-web-typography

- `SKILL.md` — 六条硬规则、实施顺序、交付标准、反模式清单
- `assets/typography-base.css` — 可直接引入项目的 CSS 基线
- `references/01-fonts.md` ～ `05-copy-spec.md` — 字体、标点与空距、断行、标题居中、文案规范
- `scripts/audit_typography.py` — 项目目录排版审计，支持 `--json` 与 `--max-samples N`

### wg-screenshot-to-ppt

- `SKILL.md` — 还原/重排/保留关键画面三种策略、重建与核对清单、清单 JSON 格式
- `scripts/build.py` — 主构建器，依赖 python-pptx 与 Pillow，生成原生可编辑对象
- `scripts/build.mjs` — 等价 Node 构建器，依赖 `@oai/artifact-tool`（通常不可从公共源获取）
- `scripts/crop_icon.py` — 用 Pillow 裁切透明 PNG，可处理单色图标底色

### wg-c-drive-cleaner

- `SKILL.md` — 扫描优先、确认后删除的工作流与安全红线
- `references/targets.md` — 清理白名单、风险分级与禁止触碰的路径
- `references/safety-rules.md` — 边界规则、符号链接/占位文件/文件占用等边缘情况
- `scripts/scan_space.ps1` — 只读扫描，输出各类目标占用与大户目录
- `scripts/clean_space.ps1` — 分类清理，默认 DryRun，必须显式 `-Execute` 才真删

## 说明

- `zh-web-typography` 与 `wg-c-drive-cleaner` 标记为 `agent_created: true`；`wg-screenshot-to-ppt` 为本机已安装的截图转 PPT 工具 skill。
- 排版类 skill 的核心原则：校正放在渲染层，不放在内容层；文本节点保持干净、可复制、可检索。
- PPT 类 skill 优先使用 Python 构建器；Node 构建器仅当内部依赖可解析时使用。
- C 盘清理 skill 的 PowerShell 脚本仅作分发，未在本仓库环境执行验证；使用前请先阅读 `references/safety-rules.md`，遵循「扫描 → 报告 → 确认 → DryRun → 执行」流程。
- 已扫描确认：文件内无本机路径、账号、邮箱或密钥。
