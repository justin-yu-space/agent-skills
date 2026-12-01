# Agent Skills

自建 WorkBuddy skill 的公开仓库。当前只收录一个条目，后续可按相同目录结构增量加入。

| Skill | 用途 | 触发场景 |
| :--- | :--- | :--- |
| `zh-web-typography` | 中文网页排版规范与实现方案：中英文/数字混排、全角标点收窄、标点禁则、孤行与断词保护、断点换行、标题视觉居中、字号行高节奏、产品名不换行、文案本地化。附 CSS 基线、断行工具类、审计脚本与验收数值表。 | 搭建/改造中文站点、落地页、官网、产品页、文档站、博客；诊断页面「看起来不专业」的排版原因；定义设计系统字阶 token；交付前排版走查。 |

## 安装

把 `skills/zh-web-typography/` 整个目录复制到 `~/.workbuddy/skills/zh-web-typography/`，新开会话即可加载。

## 目录结构

- `SKILL.md` — 六条硬规则、实施顺序、交付标准、反模式清单
- `assets/typography-base.css` — 可直接引入项目的 CSS 基线
- `references/01-fonts.md` ～ `05-copy-spec.md` — 字体、标点与空距、断行、标题居中、文案规范
- `scripts/audit_typography.py` — 项目目录排版审计，支持 `--json` 与 `--max-samples N`

## 说明

- 本仓库只收录自建 skill（`agent_created: true`），不含第三方 skill。
- 核心原则：排版校正放在渲染层，不放在内容层；文本节点保持干净、可复制、可检索。
- 已扫描确认：文件内无本机路径、账号、邮箱或密钥。
