# 01 · 字体栈与字型校正

## 问题的本质

汉字与拉丁字母的空间使用方式不同：汉字撑满方形字身，拉丁字母按基线、x-height 与上下伸部组织。两套字体独立设计时不会互相校准，直接混排的结果是**中文看起来比西文大**。

反之，如果中文调整过、西文没跟上，结果是西文偏小偏轻。这不是字号能修的——统一改 `font-size` 会同时放大两边，差值不变。

参考实例：Apple 简体中文官网的字号统一为同一数值，但「买」的字面高度明显高于相邻「Mac」中的 `M`，因为两者来自不同字体，视觉重量不在同一基准上。

## Apple 的做法：SF Pro SC

Apple 中文官网的字体栈第一项是一款**非公开的定制网络字体** `SF Pro SC`：

```css
.typography-label:lang(zh-CN) {
  font-family: SF Pro SC, SF Pro Display, SF Pro Icons,
               PingFang SC, Helvetica Neue, Helvetica, Arial, sans-serif;
}
```

该字体：

- 仅包含汉字与部分标点，不含西文
- 字型源自苹方（PingFang SC），但**汉字整体缩小**
- **全角标点宽度压缩至字宽的 0.5–0.6 倍**
- 未内置于任何 Apple 系统，仅随官网加载

按此字体栈，实际渲染结果是：汉字与全角标点走 SF Pro SC，西文 fallback 到 SF Pro Display。

**不要试图在自己的项目里引用 `SF Pro SC`**——它是 Apple 私有字体，无公开授权。要学的是机制：用 `unicode-range` 把中西文拆成两个 `@font-face`，分别对不同字符集做尺寸修正。

## 反向做法：思源系列

思源宋体（Source Han Serif / Noto Serif SC）选择了相反方向——**不缩小汉字，而放大西文**。其内含的西文部分源自 Source Serif，但被调整得更大，使混排观感一致。

实测参考（原文数据）：同一行文案以 64px 为基准，

- 全部使用 Source Han Serif → 中英混排最协调
- 将西文换为 Source Serif 4 → 英文明显偏小，字号未变
- 要修正需把西文提到约 77px → 此时西文字重又偏重，需配合 `weight` 与 `optical-size` 微调

结论：**两条路径都成立，但不要混用。** 若中文字体自带校正过的西文，就别再单独挂一个西文字体；若另挂，就必须做数值校正。

## 落地配方

### 配方 A：零加载系统字体栈（默认推荐）

适用于绝大多数项目。加载成本为零，性能最好，代价是各平台观感略有差异。

```css
:root {
  --font-sans: -apple-system, BlinkMacSystemFont,
               "PingFang SC", "HarmonyOS Sans SC", "MiSans",
               "Source Han Sans SC", "Noto Sans SC",
               "Microsoft YaHei", system-ui, sans-serif;
}
```

排序逻辑：先 iOS/macOS 苹方，再鸿蒙与小米兰亭，再思源黑体，最后 Windows 雅黑兜底。`system-ui` 放在最后而非最前，避免在中文环境下优先命中只含西文的系统 UI 字体。

### 配方 B：自托管 + `size-adjust` 校正

需要与品牌西文字体（如 Inter、SF Pro 替代品）混排时使用。

```css
@font-face {
  font-family: "Site Sans";
  src: url("/fonts/latin-subset.woff2") format("woff2");
  unicode-range: U+0000-00FF, U+0131, U+2000-206F, U+2122;
  font-display: swap;
}

@font-face {
  font-family: "Site Sans";
  src: url("/fonts/cjk-subset.woff2") format("woff2");
  unicode-range: U+4E00-9FFF, U+3000-303F, U+FF00-FFEF, U+3400-4DBF;
  size-adjust: 96%;        /* 关键：按西文字体 x-height 实测调整 */
  font-display: swap;
}
```

**`size-adjust` 的取值必须实测**，不能照抄。方法是：并排渲染一行「Mac 买」与「买 Mac」，截图后在图像工具里量 `M` 与「买」的字面高度，调到两者视觉等高。典型区间 94%–97%，落在此区间之外通常意味着字体配对本身有问题。

同一 `font-family` 挂多个 `unicode-range` 不同的 `@font-face` 是标准做法，浏览器会按字符逐字选源。这正是 Apple 字体栈实现混排分工的底层机制。

### 配方 C：可变字体

```css
@font-face {
  font-family: "Site Sans";
  src: url("/fonts/site-sans-var.woff2") format("woff2-variations");
  font-weight: 100 900;
  font-display: swap;
}

body { font-optical-sizing: auto; }
```

`font-optical-sizing: auto` 让 `opsz` 轴随字号自动变化，标题处笔画变细、小字处笔画加粗，是替代「标题单独挂一个字体文件」的现代方案。

## 配套硬性设置

```css
body {
  font-synthesis: none;          /* 禁止伪粗体/伪斜体，避免中文被算法加粗成糊块 */
  -webkit-font-smoothing: antialiased;  /* 深色背景下的中文细笔画必须开 */
  text-rendering: optimizeLegibility;
}

/* 价格、表格、编号使用等宽数字，避免数字跳动 */
.tabular { font-variant-numeric: tabular-nums; }
```

## 体积与字重控制

中文字体单字重未裁剪时约 3–8MB，是中文站 LCP 的最大变量。约束：

- **正文最多两个字重**（400 + 600 或 400 + 700），标题复用正文字重
- 用 `unicode-range` 按字符集切片，或用子集化工具按实际用字生成（中文站常用 `cn-font-split` 之类的 Rust/WASM 子集化方案）
- 用 `font-display: swap` 并配对 `size-adjust` + `ascent-override` 的兜底字体，抑制字体替换时的布局抖动
- 首屏关键文本可考虑 `font-display: optional`，彻底避免重排

## 检查点

- [ ] 字体栈中存在明确的中文字体，且排在 `system-ui` 之前
- [ ] 若中西文来自不同字体，已做 `size-adjust` 校正并有实测依据
- [ ] `font-synthesis: none` 已设置
- [ ] 中文字重数量 ≤ 2
- [ ] 深色背景页面已启用 `-webkit-font-smoothing: antialiased`
