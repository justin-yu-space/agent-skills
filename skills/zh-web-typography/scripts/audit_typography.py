#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""中文网页排版与版式系统审计。

扫描 HTML / CSS 文件，报告混排空距、全角标点、标点禁则、断行保护、
标题视觉居中，以及色彩令牌、间距刻度、字阶数量与文字对比度的
可自动检出问题。

用法:
    python audit_typography.py <路径> [--json] [--max-samples N]

退出码: 存在 FAIL 项时为 1，否则为 0。
"""

from __future__ import annotations

import argparse
import bisect
import json
import re
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

# ---------------------------------------------------------------------------
# 常量
# ---------------------------------------------------------------------------

CJK = "\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff"
SKIP_DIRS = {"node_modules", ".git", ".svn", "vendor", ".workbuddy",
             "dist-new", ".next", ".nuxt", "__pycache__"}
HTML_EXT = {".html", ".htm"}
CSS_EXT = {".css"}

RE_SKIP_BLOCK = re.compile(
    r"<(script|style|pre|code|svg|textarea|title)\b[^>]*>.*?</\1\s*>",
    re.IGNORECASE | re.DOTALL,
)
RE_TAG = re.compile(r"<[^>]*>")
RE_ANY_TAG = re.compile(
    r"<(/?)([a-zA-Z][a-zA-Z0-9-]*)((?:\"[^\"]*\"|'[^']*'|[^>\"'])*?)(/?)>",
    re.DOTALL,
)
RE_STYLE_BLOCK = re.compile(r"<style\b[^>]*>(.*?)</style\s*>",
                            re.IGNORECASE | re.DOTALL)
RE_CSS_COMMENT = re.compile(r"/\*.*?\*/", re.DOTALL)
RE_SPACE_ALL = re.compile(r"text-spacing-trim\s*:\s*space-all", re.IGNORECASE)
RE_KEEP_ALL = re.compile(r"word-break\s*:\s*keep-all", re.IGNORECASE)
# 版式系统层的代理指标
RE_VAR_FUNC = re.compile(r"var\([^)]*\)", re.IGNORECASE)
RE_COLOR_LITERAL = re.compile(
    r"#[0-9a-fA-F]{3,8}\b|\b(?:rgba?|hsla?)\s*\([^)]*\)"
    r"|\b(?:red|blue|green|black|white|gray|grey|orange|yellow|"
    r"purple|pink|teal|cyan|magenta|gold|silver)\b",
    re.IGNORECASE,
)
RE_HEX = re.compile(r"^#([0-9a-fA-F]{3,8})$")
RE_RGB = re.compile(r"^rgba?\s*\(\s*([\d.]+)[,\s]+([\d.]+)[,\s]+([\d.]+)",
                    re.IGNORECASE)
RE_PX = re.compile(r"\d+(?:\.\d+)?px", re.IGNORECASE)
RE_SPACING_PROP = re.compile(
    r"^(?:margin|padding|gap|row-gap|column-gap|inset|top|right|bottom|left)"
    r"(?:-[\w-]+)?$", re.IGNORECASE)
RE_COLOR_PROP = re.compile(
    r"^(?:color|background|background-color|border(?:-[\w-]+)?-color|fill|stroke)$",
    re.IGNORECASE)
RE_CJK_LATIN = re.compile(rf"[{CJK}][A-Za-z0-9]|[A-Za-z0-9][{CJK}]")
# 拉丁字母/数字组成的多词连写串（可能为产品名、型号）
RE_LATIN_RUN = re.compile(
    r"(?<![A-Za-z0-9])[A-Za-z][A-Za-z0-9]*(?: [A-Za-z0-9]+)+(?![A-Za-z0-9])")
RE_HEADING_OPEN = re.compile(r"<h([1-6])\b", re.IGNORECASE)

VOID_TAGS = {"area", "base", "br", "col", "embed", "hr", "img", "input",
             "link", "meta", "param", "source", "track", "wbr"}

# 行末全角标点
TRAILING_PUNCT = "，。、；：！？：,.;:!?）"

# 数字 + 中文量词/序数：中文习惯不加空距，跳过以免噪声
DIGIT_UNIT_FOLLOWERS = set(
    "第月日年号个种项类次位名条层级倍成折岁楼层页行列章节期版分秒时点"
    "元角克米升寸码回部篇册届批轮天周度斤吨毫"
)
# 中文 + 数字前的常见引导字
CJK_DIGIT_LEADERS = set("第共约近超达至计合")

CENTER_FIX_PAT = ("end-punct", "center-punct", "center-symbol", "title-punct")

ALIGN_SPEC = {"tag": 1, "class": 2, "id": 3}

# ---------------------------------------------------------------------------
# 数据结构
# ---------------------------------------------------------------------------


@dataclass
class Finding:
    file: str
    line: int
    level: str
    code: str
    message: str
    sample: str = ""


@dataclass
class Report:
    files_scanned: int = 0
    findings: list = None

    def __post_init__(self):
        if self.findings is None:
            self.findings = []

    def add(self, f: Finding) -> None:
        self.findings.append(f)

    def count(self, level: str) -> int:
        return sum(1 for f in self.findings if f.level == level)


# ---------------------------------------------------------------------------
# 文本处理
# ---------------------------------------------------------------------------


def mask_html(text: str) -> str:
    """把标签与非正文区块替换为等长空格，保留偏移与换行。"""
    chars = list(text)

    def blank(start: int, end: int) -> None:
        for k in range(start, end):
            if chars[k] not in "\r\n":
                chars[k] = " "

    for m in RE_SKIP_BLOCK.finditer(text):
        blank(m.start(), m.end())

    masked = "".join(chars)
    chars = list(masked)
    for m in RE_TAG.finditer(masked):
        blank(m.start(), m.end())
    return "".join(chars)


def build_line_index(text: str) -> list:
    starts = [0]
    for i, ch in enumerate(text):
        if ch == "\n":
            starts.append(i + 1)
    return starts


def line_at(starts: list, pos: int) -> int:
    return bisect.bisect_right(starts, pos)


def context(text: str, pos: int, width: int = 14) -> str:
    lo = max(0, pos - width)
    hi = min(len(text), pos + width)
    return re.sub(r"\s+", " ", text[lo:hi]).strip()


def strip_tags(fragment: str) -> str:
    return re.sub(r"\s+", " ", RE_TAG.sub("", fragment)).strip()


def attr_value(attrs: str, name: str) -> str:
    m = re.search(rf"{name}\s*=\s*\"([^\"]*)\"", attrs) or \
        re.search(rf"{name}\s*=\s*'([^']*)'", attrs)
    return m.group(1) if m else ""


# ---------------------------------------------------------------------------
# CSS 解析（近似）
# ---------------------------------------------------------------------------


def parse_rules(css: str) -> list:
    """把样式表拆成 (选择器, 属性, 值) 三元组，支持 @media 等嵌套块。"""
    rules = []
    stack = []
    buf = []
    for ch in css:
        if ch == "{":
            stack.append("".join(buf).strip())
            buf = []
        elif ch == "}":
            if stack:
                stack.pop()
            buf = []
        elif ch == ";":
            decl = "".join(buf).strip()
            if stack and ":" in decl:
                prop, _, val = decl.partition(":")
                rules.append((stack[-1], prop.strip().lower(), val.strip()))
            buf = []
        else:
            buf.append(ch)
    return rules


def simplify_selector(sel: str):
    """取选择器最后一个复合选择器，返回 (类型, 名称)；无法化简则返回 None。"""
    sel = re.sub(r"::?[a-zA-Z-]+(\([^)]*\))?", "", sel)
    for sep in (">", "+", "~"):
        sel = sel.replace(sep, " ")
    parts = sel.split()
    if not parts:
        return None
    last = parts[-1].strip()
    if re.fullmatch(r"[a-zA-Z][\w-]*", last):
        return ("tag", last.lower())
    m = re.fullmatch(r"\.([\w-]+)", last)
    if m:
        return ("class", m.group(1))
    m = re.fullmatch(r"#([\w-]+)", last)
    if m:
        return ("id", m.group(1))
    return None


def build_align_rules(css: str) -> list:
    out = []
    for order, (sel, prop, val) in enumerate(parse_rules(css)):
        if prop != "text-align" or not val:
            continue
        for part in sel.split(","):
            key = simplify_selector(part.strip())
            if key:
                out.append((key, val.split()[0].lower(), order))
    return out


def _best_align(candidates: list, rules: list):
    hit = None
    for kind, name in candidates:
        key = (kind, name)
        spec = ALIGN_SPEC[kind]
        for k, val, order in rules:
            if k == key:
                score = (spec, order)
                if hit is None or score >= hit[0]:
                    hit = (score, val)
    return hit[1] if hit else None


def resolve_align(el: dict, rules: list):
    """近似解析元素的实际 text-align：自身优先，其次逐级向父元素查找。"""
    if not rules:
        return None

    def cands(tag, classes, ident):
        c = [("tag", tag)]
        c += [("class", x) for x in classes]
        if ident:
            c.append(("id", ident))
        return c

    val = _best_align(cands(el["tag"], el["classes"], el.get("id")), rules)
    if val:
        return val
    for anc in reversed(el["ancestors"]):
        val = _best_align(cands(anc["tag"], anc["classes"], anc.get("id")), rules)
        if val:
            return val
    return None


# ---------------------------------------------------------------------------
# 版式系统：颜色解析与对比度
# ---------------------------------------------------------------------------


def parse_color(val: str):
    """只解析确定性的字面色；变量、渐变、具名色一律返回 None。"""
    v = val.strip().lower()
    m = RE_HEX.match(v)
    if m:
        h = m.group(1)
        if len(h) in (3, 4):
            h = "".join(c * 2 for c in h)
        if len(h) >= 6:
            return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))
    m = RE_RGB.match(v)
    if m:
        return tuple(max(0, min(255, int(float(x)))) for x in m.groups())
    return None


def luminance(rgb: tuple) -> float:
    vals = []
    for c in rgb:
        s = c / 255.0
        vals.append(s / 12.92 if s <= 0.04045 else ((s + 0.055) / 1.055) ** 2.4)
    return 0.2126 * vals[0] + 0.7152 * vals[1] + 0.0722 * vals[2]


def contrast_ratio(a: tuple, b: tuple) -> float:
    la, lb = luminance(a), luminance(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


def check_layout_css(css: str, label: str, rep: Report) -> None:
    """版式系统代理指标。只报告能确定的问题，不做风格评判。"""
    rules = parse_rules(css)
    has_color_tokens = bool(re.search(r"--color-[\w-]+\s*:", css))
    has_space_tokens = bool(re.search(r"--space-[\w-]+\s*:", css))

    color_hits = []
    space_hits = []
    font_sizes = set()
    pairs = {}

    for sel, prop, val in rules:
        if ":root" in sel or sel.strip().lower() == "html":
            continue
        clean = RE_VAR_FUNC.sub("", val)

        # L1：令牌已定义，组件层仍写字面色
        if (has_color_tokens and RE_COLOR_PROP.match(prop)
                and RE_COLOR_LITERAL.search(clean)):
            color_hits.append(f"{sel} {{ {prop}: {val[:36]} }}")

        # L2：刻度已定义，组件层仍写 px 间距
        if (has_space_tokens and RE_SPACING_PROP.match(prop)
                and RE_PX.search(clean)
                and not re.fullmatch(r"-?0(?:px)?", clean.strip())):
            space_hits.append(f"{sel} {{ {prop}: {val[:36]} }}")

        # L3：字阶数量（只数，不评价角色）
        if prop == "font-size":
            font_sizes.add(re.sub(r"\s+", "", val)[:60])

        # L4：同一规则内可确定的文字/背景组合
        if prop in ("color", "background", "background-color"):
            rgb = parse_color(clean.strip()) if not RE_VAR_FUNC.search(val) else None
            if rgb:
                key = str(simplify_selector(sel) or sel)
                pairs.setdefault(key, {"sel": sel})[prop] = rgb

    if color_hits:
        rep.add(Finding(
            file=label, line=0, level="INFO", code="L1 色彩令牌",
            message=f"已定义 --color-* 令牌，仍有 {len(color_hits)} 处字面颜色"
                    "写在组件规则里；按职责改用 var(--color-*)",
            sample=" | ".join(color_hits[:2])[:160],
        ))

    if space_hits:
        rep.add(Finding(
            file=label, line=0, level="INFO", code="L2 间距刻度",
            message=f"已定义 --space-* 刻度，仍有 {len(space_hits)} 处 px 间距"
                    "散落在组件规则里；改用 var(--space-*)",
            sample=" | ".join(space_hits[:2])[:160],
        ))

    if len(font_sizes) > 8:
        rep.add(Finding(
            file=label, line=0, level="INFO", code="L3 字阶数量",
            message=f"样式表中有 {len(font_sizes)} 种不同的 font-size 取值；"
                    "超过 8 档时，标题/正文/辅助/强调的语气分工容易被稀释",
            sample=", ".join(sorted(font_sizes)[:4]),
        ))

    for key, entry in pairs.items():
        if "color" not in entry or not any(
                k in entry for k in ("background", "background-color")):
            continue
        bg = entry.get("background-color", entry.get("background"))
        ratio = contrast_ratio(entry["color"], bg)
        if ratio < 4.5:
            rep.add(Finding(
                file=label, line=0, level="WARN", code="L4 文字对比度",
                message=f"文字与直接背景对比度 {ratio:.2f}:1，低于正文 4.5:1"
                        "（大字号需 ≥3:1）；变量、继承与渐变组合本脚本无法判定",
                sample=f"{entry['sel']} → {ratio:.2f}:1",
            ))


# ---------------------------------------------------------------------------
# HTML 扫描
# ---------------------------------------------------------------------------


def scan_headings(text: str, starts: list) -> list:
    """顺序扫描标签，产出每个标题的标签名、类名、祖先链、行号与内部 HTML。"""
    out = []
    stack = []
    current = None

    for m in RE_ANY_TAG.finditer(text):
        closing, tag, attrs, selfclose = (
            m.group(1), m.group(2).lower(), m.group(3), m.group(4))
        is_void = tag in VOID_TAGS or bool(selfclose)

        if closing:
            if current and current["tag"] == tag:
                current["inner"] = text[current["inner_start"]:m.start()]
                out.append(current)
                current = None
            if stack and stack[-1]["tag"] == tag:
                stack.pop()
            continue

        classes = attr_value(attrs, "class").split()
        ident = attr_value(attrs, "id") or None

        if re.fullmatch(r"h[1-6]", tag) and not is_void:
            current = {
                "tag": tag,
                "classes": classes,
                "id": ident,
                "ancestors": [dict(a) for a in stack],
                "line": line_at(starts, m.start()),
                "inner_start": m.end(),
            }

        if not is_void:
            stack.append({"tag": tag, "classes": classes, "id": ident})

    return out


# ---------------------------------------------------------------------------
# 检查项
# ---------------------------------------------------------------------------


def check_html(path: Path, text: str, css_low: str, rep: Report,
               max_samples: int) -> None:
    masked = mask_html(text)
    starts = build_line_index(text)
    name = str(path)
    autospace_on = "text-autospace" in css_low

    # ---- H1 中西文相邻 -----------------------------------------------------
    seen = set()
    hits = 0
    for m in RE_CJK_LATIN.finditer(masked):
        pos = m.start()
        cur = masked[pos]
        nxt = masked[pos + 1] if pos + 1 < len(masked) else ""
        if cur in CJK_DIGIT_LEADERS and nxt.isdigit():
            continue
        if cur.isdigit() and nxt in DIGIT_UNIT_FOLLOWERS:
            continue
        hits += 1
        snip = context(masked, pos)
        if snip in seen or len(seen) >= max_samples:
            continue
        seen.add(snip)
        rep.add(Finding(
            file=name,
            line=line_at(starts, pos),
            level="INFO" if autospace_on else "WARN",
            code="H1 混排空距",
            message=("汉字与西文/数字直接相邻"
                     + ("（已声明 text-autospace，由浏览器补足间距）"
                        if autospace_on else
                        "（未声明 text-autospace，此处将完全无间距）")),
            sample=snip,
        ))
    if hits > len(seen):
        rep.add(Finding(file=name, line=0, level="INFO", code="H1 混排空距",
                        message=f"另有 {hits - len(seen)} 处同类问题未逐条列出"))

    # ---- H2 居中标题末尾标点 -----------------------------------------------
    align_rules = build_align_rules(css_low)
    for h in scan_headings(text, starts):
        plain = strip_tags(h["inner"])
        if not plain or plain[-1] not in TRAILING_PUNCT:
            continue
        blob = " ".join(h["classes"]) + " " + h["inner"]
        if any(flag in blob for flag in CENTER_FIX_PAT):
            continue

        align = resolve_align(h, align_rules)
        if align is None:
            rep.add(Finding(
                file=name, line=h["line"], level="INFO", code="H2 标题居中",
                message="标题末尾带全角标点，但无法从样式表判定对齐方式；"
                        "若为居中，需加 .end-punct 或 .center-punct 做视觉居中",
                sample=plain[:40],
            ))
        elif "center" in align:
            rep.add(Finding(
                file=name, line=h["line"], level="WARN", code="H2 标题居中",
                message=f"居中标题（text-align: {align}）末尾带全角标点，"
                        "未见视觉居中补偿，将偏左约半个字宽",
                sample=plain[:40],
            ))

    # ---- H3 产品名 / 型号不拆 ----------------------------------------------
    h3_seen = 0
    h3_total = 0
    for m in RE_LATIN_RUN.finditer(masked):
        run = m.group(0)
        if not re.search(r"\d", run):
            continue
        h3_total += 1
        if h3_seen >= max_samples:
            continue
        h3_seen += 1
        rep.add(Finding(
            file=name,
            line=line_at(starts, m.start()),
            level="INFO",
            code="H3 整体不拆",
            message="产品名/型号内部为可断行空格，窄屏下可能被拦腰截断；"
                    "建议改用 &nbsp; 或 .nowrap 锁住整体",
            sample=run,
        ))
    if h3_total > h3_seen:
        rep.add(Finding(file=name, line=0, level="INFO", code="H3 整体不拆",
                        message=f"另有 {h3_total - h3_seen} 处同类问题未逐条列出"))

    # ---- H4 孤行风险 -------------------------------------------------------
    if "text-wrap" not in css_low:
        shown = 0
        for m in re.finditer(r"<p\b[^>]*>(.*?)</p\s*>", text,
                             re.IGNORECASE | re.DOTALL):
            if shown >= 3:
                break
            inner = m.group(1)
            plain = strip_tags(inner)
            if len(plain) < 8 or "nowrap" in inner:
                continue
            rep.add(Finding(
                file=name,
                line=line_at(starts, m.start()),
                level="INFO",
                code="H4 孤行风险",
                message="段落未做末行保护，样式表也未见 text-wrap: pretty；"
                        "建议加在正文段落上",
                sample=plain[-18:],
            ))
            shown += 1


def check_css(css_blob: str, sources: list, rep: Report) -> None:
    where = ", ".join(sources) if sources else "（未找到样式表）"
    label = where if len(where) < 120 else where[:117] + "…"
    # 去掉注释，避免注释中提到的属性名造成误判
    low = RE_CSS_COMMENT.sub(" ", css_blob)

    if not low.strip():
        rep.add(Finding(file=label, line=0, level="WARN", code="C0 样式",
                        message="未发现任何 CSS，排版属性无法生效"))
        return

    if "text-autospace" not in low:
        rep.add(Finding(
            file=label, line=0, level="WARN", code="C1 混排空距",
            message="未声明 text-autospace。该属性默认关闭，不写等于不存在；"
                    "建议在 :root 设置 text-autospace: normal",
        ))

    if RE_SPACE_ALL.search(low):
        rep.add(Finding(
            file=label, line=0, level="FAIL", code="C2 标点挤压",
            message="出现 text-spacing-trim: space-all，该值关闭标点挤压，"
                    "应改为 trim-start 或 normal",
        ))

    if "text-spacing-trim" not in low:
        rep.add(Finding(
            file=label, line=0, level="WARN", code="C2 标点挤压",
            message="未声明 text-spacing-trim，全角标点将保持全宽，"
                    "标题中易出现半个字空洞",
        ))
    elif "halt" not in low and "palt" not in low:
        rep.add(Finding(
            file=label, line=0, level="WARN", code="C2 标点挤压",
            message="已用 text-spacing-trim 但缺 OpenType 兜底；"
                    "Firefox 与 Safari 不支持该属性，建议加 "
                    "@supports not (text-spacing-trim: trim-start) "
                    "{ font-feature-settings: \"halt\" 1 }",
        ))

    if "line-break" not in low:
        rep.add(Finding(
            file=label, line=0, level="WARN", code="C3 标点禁则",
            message="未声明 line-break: strict，句号逗号可能落在行首",
        ))

    if RE_KEEP_ALL.search(low):
        rep.add(Finding(
            file=label, line=0, level="WARN", code="C4 断行策略",
            message="出现 word-break: keep-all，中文会失去正常断行能力并溢出，"
                    "除非确认仅用于短标签，否则应移除",
        ))

    if "text-wrap" not in low:
        rep.add(Finding(
            file=label, line=0, level="INFO", code="C5 孤行",
            message="未使用 text-wrap: pretty / balance，孤行与标题行长"
                    "只能靠人工 nowrap 保护",
        ))

    check_layout_css(low, label, rep)


# ---------------------------------------------------------------------------
# 主流程
# ---------------------------------------------------------------------------


def iter_files(root: Path) -> list:
    if root.is_file():
        return [root]
    out = []
    for p in root.rglob("*"):
        if not p.is_file():
            continue
        if any(part in SKIP_DIRS for part in p.parts):
            continue
        if p.suffix.lower() in HTML_EXT | CSS_EXT:
            out.append(p)
    return sorted(out)


def read_text(path: Path) -> str:
    for enc in ("utf-8", "utf-8-sig", "gb18030"):
        try:
            return path.read_text(encoding=enc)
        except UnicodeDecodeError:
            continue
        except OSError:
            return ""
    return path.read_text(encoding="utf-8", errors="replace")


def main(argv: list) -> int:
    ap = argparse.ArgumentParser(
        description="中文网页排版与版式系统审计：混排、标点、禁则、断行、标题居中、令牌与对比度")
    ap.add_argument("path", help="待扫描的文件或目录")
    ap.add_argument("--json", action="store_true", help="输出 JSON")
    ap.add_argument("--max-samples", type=int, default=6,
                    help="每类问题最多列出的样例数，默认 6")
    args = ap.parse_args(argv)

    root = Path(args.path).expanduser()
    if not root.exists():
        print(f"路径不存在: {root}", file=sys.stderr)
        return 2

    files = iter_files(root)
    if not files:
        print(f"未找到 HTML/CSS 文件: {root}", file=sys.stderr)
        return 2

    rep = Report(files_scanned=len(files))
    css_parts = []
    css_sources = []

    for path in files:
        text = read_text(path)
        if path.suffix.lower() in CSS_EXT:
            css_parts.append(text)
            css_sources.append(str(path))
            continue
        for m in RE_STYLE_BLOCK.finditer(text):
            css_parts.append(m.group(1))
            css_sources.append(f"{path}<style>")

    css_blob = "\n".join(css_parts)
    css_low = RE_CSS_COMMENT.sub(" ", css_blob)
    check_css(css_blob, css_sources, rep)

    for path in files:
        if path.suffix.lower() in CSS_EXT:
            continue
        check_html(path, read_text(path), css_low, rep, args.max_samples)

    if args.json:
        print(json.dumps({
            "files_scanned": rep.files_scanned,
            "summary": {lvl: rep.count(lvl) for lvl in ("FAIL", "WARN", "INFO")},
            "findings": [asdict(f) for f in rep.findings],
        }, ensure_ascii=False, indent=2))
    else:
        print_report(rep)

    return 1 if rep.count("FAIL") else 0


def print_report(rep: Report) -> None:
    bar = "=" * 66
    print(bar)
    print(f"中文排版与版式系统审计 · 扫描 {rep.files_scanned} 个文件")
    print(bar)

    order = {"FAIL": 0, "WARN": 1, "INFO": 2}
    grouped = {}
    for f in rep.findings:
        grouped.setdefault(f.file, []).append(f)

    if not rep.findings:
        print("\n未发现可自动检出的排版问题。")
        print("注意：视觉细项（标题对齐、断行位置、标点留白）仍需浏览器实测。")
        return

    for fname, items in grouped.items():
        items.sort(key=lambda x: (order[x.level], x.line))
        print(f"\n{fname}")
        for f in items:
            loc = f"L{f.line:<4} " if f.line else "      "
            print(f"  [{f.level}] {loc}{f.code}  {f.message}")
            if f.sample:
                print(f"          └─ {f.sample}")

    print("\n" + "-" * 66)
    print(f"FAIL {rep.count('FAIL')}   WARN {rep.count('WARN')}   "
          f"INFO {rep.count('INFO')}")
    print("-" * 66)
    print("FAIL 必须修复；WARN 需逐条确认是否为例外场景；INFO 为改进建议。")
    print("脚本只覆盖静态可判定项，视觉验证不可省略。")


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
