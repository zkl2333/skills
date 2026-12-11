#!/usr/bin/env python3
"""中文成稿硬禁令与 AI 模型腔扫描器（零外部依赖）。

支持两种阵地模式：
  --mode story  个人博客 / 微信公众号故事长文（默认）：严查破折号、提示性冒号、双引号、正文小标题、
                翻案句、硬停词、职场黑话、套话首尾、洞察路标，并给出句长变异系数与连词密度提醒。
  --mode note   GitHub 公开技术与学习笔记：放行二级标题、提示性冒号、列表与参数表，严查此地无银脱敏声明、
                冗余前置问题目录、带序号/总结腔二级标题，以及共用的翻案句、硬停词、黑话与洞察路标。

只报警，不自动改文；存在「需要修改」硬禁令时返回退出码 1。
"""

from __future__ import annotations

import argparse
import collections
import re
import sys
from dataclasses import dataclass
from pathlib import Path

# 与 references/voice.md 严格同步的词表
HARD_STOPS = (
    "说白了",
    "说穿了",
    "先说结论",
)

HARD_JARGON = (
    "赋能",
    "抓手",
    "商业闭环",
    "价值闭环",
    "能力沉淀",
    "拉通",
    "底层逻辑",
    "顶层设计",
    "认知跃迁",
    "价值释放",
    "能力建设",
    "降本增效",
    "内容矩阵",
    "全链路",
    "组合拳",
    "打开想象空间",
    "结构性机会",
    "关键命题",
    "深层逻辑",
    "技术底座",
    "公共底座",
    "技术主权",
    "单点风险",
    "主脊柱",
    "材料锚点",
    "认知增量",
    "迭代闭环",
)

CONTEXT_JARGON = (
    "沉淀",
    "颗粒度",
    "对齐",
    "协同",
    "链路",
    "生态位",
    "心智",
    "范式",
    "方法论",
    "核心变量",
    "打法",
    "想象空间",
    "闭环",
    "不丢",
)

LYRIC_WORDS = (
    "安放",
    "抵达",
    "微光",
    "褶皱",
    "丰盈",
    "滚烫",
    "轻盈",
    "赤裸",
    "剥开",
)

ROAD_SIGNS = (
    "更微妙的是",
    "还有一层",
    "只说对了一半",
    "值得注意的是",
    "需要指出的是",
    "从某种意义上说",
    "总而言之",
    "综上所述",
)

SENTENCE_START = r"(?:^|(?<=[。！？!?]))[ \t]*"

ERA_OPENER_PATTERNS = (
    re.compile(SENTENCE_START + r"在当今[^，。！？\n]{0,16}(?:时代|社会|世界)", re.MULTILINE),
    re.compile(SENTENCE_START + r"在这个[^，。！？\n]{0,16}的(?:时代|年代)", re.MULTILINE),
    re.compile(SENTENCE_START + r"随着[^，。！？\n]{2,18}的(?:快速发展|不断进步|发展|普及)", re.MULTILINE),
)

COMMON_OPENER_PATTERN = re.compile(SENTENCE_START + r"众所周知", re.MULTILINE)

RALLY_CLOSE_PATTERN = re.compile(
    SENTENCE_START + r"(?:[^，。！？\n]{1,6}，)?让我们[^。！？\n]{0,30}吧",
    re.MULTILINE,
)

QUOTED_SPANS = re.compile(r"“[^”\n]*”|「[^」\n]*」|『[^』\n]*』|\"[^\"\n]*\"")

TABLE_ALIGNMENT_ROW = re.compile(
    r"^[ \t]*\|?(?:[ \t]*:?-{3,}:?[ \t]*\|)+[ \t]*(?::?-{3,}:?[ \t]*)?$",
    re.MULTILINE,
)

ENUMERATION_FIRST = re.compile(r"(?:^|[。！？；，\s])首先[，,]?")
ENUMERATION_REST = re.compile(r"(?:^|[。！？；，\s])(?:其次|再次|再者|最后)[，,]?")

ROAD_STRIP_CHARS = "。！？!? \n"

STORY_FORBIDDEN_PUNCTUATION = {
    "：": "中文冒号",
    ":": "英文冒号",
    "—": "破折号",
    "–": "连接号式破折号",
}

STORY_DOUBLE_QUOTE_PATTERN = re.compile(r"[“”\"]")

CJK_BOLD_CLING_PATTERN = re.compile(r"(?<=[。？！])\*\*(?=[\u4e00-\u9fff])")

PIVOT_PATTERNS = (
    re.compile(r"(?:并)?不是[^。！？\n]{0,90}而是"),
    re.compile(r"不(?:仅仅|仅|只|单)是[^。！？\n]{0,90}而是"),
    re.compile(r"并非[^。！？\n]{0,90}而是"),
    re.compile(r"不在于[^。！？\n]{0,90}而在于"),
    re.compile(r"与其说[^。！？\n]{0,90}(?:不如|毋宁|倒不如)"),
    re.compile(r"[。！？!?]\s*而是"),
    re.compile(r"表面(?:上)?[^。！？\n]{0,90}(?:其实|实际|实则)"),
    re.compile(r"看似[^。！？\n]{0,90}(?:其实|实际|实则)"),
)

SEMANTIC_PIVOT_PATTERNS = (
    re.compile(r"(?:总|一直|曾|都)?以为[^！？\n]{2,60}?(?:其实|才发现|才明白|才知道|后来才)"),
    re.compile(r"(?:总|都|一直)以为[^！？\n]{2,60}?[。，](?:可|但|其实)"),
    re.compile(r"回头(?:看|一看)?才(?:发现|明白|知道)"),
    re.compile(r"(?:并)?不是[^。！？\n]{1,40}，(?:更|才)?是[^，。！？\n]"),
    re.compile(r"从来(?:都)?(?:不是|与[^。！？，\n]{1,12}无关)"),
    re.compile(r"答案(?:是否定的|恰恰相反)|恰恰相反"),
    re.compile(r"表面(?:上)?[^！？\n]{0,60}。[^！？\n]{0,12}(?:其实|实际|实则)"),
    re.compile(r"看似[^！？\n]{0,60}。[^！？\n]{0,12}(?:其实|实际|实则)"),
    re.compile(r"[^，。！？\n]{1,12}不重要，(?:重要|要紧)的是"),
    re.compile(r"真正[^，。！？\n]{0,16}的(?:，)?是"),
)

NOMINALIZATION_PATTERNS = (
    re.compile(
        r"进行(?:了|一次|一场|着)?[^。，！？\n]{0,10}"
        r"(?:调整|优化|升级|分析|讨论|沟通|梳理|复盘|迭代|探索|尝试|思考|规划|布局)"
    ),
    re.compile(r"实现了?[^。，！？\n]{0,14}的?[^。，！？\n]{0,6}(?:提升|增长|突破|转变|跃升|落地)"),
    re.compile(r"完成了?对[^。，！？\n]{0,16}的"),
    re.compile(r"起到了?[^。，！？\n]{0,12}的?作用"),
    re.compile(r"具有[^。，！？\n]{0,10}(?:意义|价值)"),
)

CONJUNCTIONS = (
    "因为",
    "所以",
    "但是",
    "然而",
    "同时",
    "此外",
    "而且",
    "并且",
    "因此",
    "不仅",
)

ROAD_SIGN_PATTERNS = (
    re.compile(
        rf"(?:^|[。！？!?]\s*){re.escape(ROAD_SIGNS[0])}[^。！？!?\n]{{0,24}}",
        re.MULTILINE,
    ),
    re.compile(
        rf"(?:^|[。！？!?]\s*){re.escape(ROAD_SIGNS[1])}"
        r"(?=(?:更|原因|问题|意思|考虑|变化|逻辑|价值|作用|风险|影响|值得|很少|不容易|常被|往往))"
        r"[^。！？!?\n]{0,24}",
        re.MULTILINE,
    ),
    *(
        re.compile(
            rf"(?:^|[。！？!?]\s*){re.escape(phrase)}[^。！？!?\n]{{0,24}}",
            re.MULTILINE,
        )
        for phrase in ROAD_SIGNS[2:]
    ),
)

SOFT_MARKERS = (
    "本质上",
    "更深层次",
    "归根结底",
    "换句话说",
    "不可否认",
    "核心是",
    "关键在于",
    "这意味着",
    "意味着什么",
)

REPEATED_OPENERS = (
    "其实",
    "不过",
    "当然",
    "所以",
    "但是",
    "后来",
    "当时",
    "很多人",
    "问题是",
    "更重要的是",
    "说到这里",
)

LEFT_BRANCH_PATTERNS = (
    re.compile(r"(?:^|[。！？]\s*)在[^，。！？\n]{12,70}(?:以后|之后|之前|以前|过程中|情况下|背景下)，"),
    re.compile(r"(?:^|[。！？]\s*)那些[^，。！？\n]{10,60}的[^，。！？\n]{2,30}[，。]"),
    re.compile(r"(?:^|[。！？]\s*)(?:真正|最终|最后)让[^，。！？\n]{8,70}的，是"),
)

METAPHOR_FIELDS = {
    "温度": ("降温", "升温", "冷却", "余温", "温度最高"),
    "生死战争": ("杀死", "死因", "枪响", "开火", "战场", "引爆", "弹药"),
    "建筑灾害": ("坍塌", "崩塌", "地基", "砖头", "支柱", "废墟"),
    "仓储租赁": ("仓库", "库房", "租金", "取货", "入库", "库存"),
    "道路竞赛": ("赛道", "跑道", "岔路", "十字路口", "终点线", "门票"),
    "机器器官": ("齿轮", "引擎", "发动机", "血管", "骨架", "肌肉"),
    "海洋航行": ("蓝海", "浪潮", "潮水", "航船", "灯塔", "彼岸"),
}

# GitHub 技术笔记专属硬禁令模式
NOTE_REDACTION_DECLARATION_PATTERNS = (
    re.compile(
        r"(?:具体)?(?:选用|使用|采用)?的?[^。！？\n]{0,24}"
        r"(?:开源)?(?:权重|型号|模型名|数据集|业务数据|产品名|商业名称)"
        r"[^。！？\n]{0,16}(?:隐去|略去|隐掉|脱敏|保密|省去)"
    ),
    re.compile(r"出于(?:商业|业务|隐私)?保密[^。！？\n]{0,20}(?:隐去|略去|不列出|未列出)"),
)

NOTE_REDUNDANT_TOC_PATTERNS = (
    re.compile(r"(?:主要|一共|共|总共)?遇到了?\s*\d+\s*个问题[，,：:]*\s*(?:先列|列在)"),
    re.compile(r"下面按顺序记一下[^。\n]{0,20}(?:原因|处理方式|排查)"),
)

NOTE_NUMBERED_H2_PATTERN = re.compile(
    r"^##[ \t]+(?:\d+[.、]|[一二三四五六七八九十]+[、.])[ \t]*\S+",
    re.MULTILINE,
)

NOTE_SUMMARY_H2_PATTERN = re.compile(
    r"^##[ \t]*(?:总结|小结|经验小结|总结与展望|下一步计划|心得体会|写在最后)\b.*$",
    re.MULTILINE,
)


@dataclass
class Paragraph:
    position: int
    text: str
    han: int
    sentences: int


def han_count(text: str) -> int:
    return len(re.findall(r"[\u4e00-\u9fff]", text))


def line_number(text: str, position: int) -> int:
    return text.count("\n", 0, position) + 1


def content_start(match: re.Match[str]) -> int:
    value = match.group()
    return match.start() + len(value) - len(value.lstrip(ROAD_STRIP_CHARS + "；，"))


def excerpt(value: str, width: int = 72) -> str:
    value = re.sub(r"\s+", " ", value).strip()
    return value if len(value) <= width else value[: width - 1] + "…"


def mask_non_prose(text: str) -> str:
    """屏蔽 YAML frontmatter、MDX import/export、JSX 标签、代码、公式与链接 URL，保留原行号偏移。"""

    def mask(match: re.Match[str]) -> str:
        return "".join("\n" if char == "\n" else " " for char in match.group())

    patterns = (
        re.compile(r"\A---\s*\n.*?\n---\s*(?:\n|\Z)", re.DOTALL),
        re.compile(r"```.*?```", re.DOTALL),
        re.compile(r"\$\$.*?\$\$", re.DOTALL),
        re.compile(r"\$[^$\n]+\$"),
        re.compile(r"`[^`\n]*`"),
        re.compile(r"^(?:import|export)\s+[^\n]+$", re.MULTILINE),
        re.compile(r"<[A-Za-z/][^>]*>", re.DOTALL),
        re.compile(r"!\[[^\n\]]*\]\([^\n)]*\)"),
        re.compile(r"\]\([^\n)]*\)"),
        re.compile(r"https?://[^\s)>]+"),
    )
    masked = text
    for pattern in patterns:
        masked = pattern.sub(mask, masked)
    return TABLE_ALIGNMENT_ROW.sub(lambda match: match.group().replace(":", "-"), masked)


def non_overlapping_terms(text: str, terms: tuple[str, ...]):
    matches = []
    occupied = []
    for term in sorted(terms, key=len, reverse=True):
        for match in re.finditer(re.escape(term), text):
            start, end = match.span()
            if any(start < old_end and end > old_start for old_start, old_end in occupied):
                continue
            matches.append((start, term))
            occupied.append((start, end))
    return sorted(matches)


def all_matches(text: str, patterns: tuple[re.Pattern[str], ...]):
    matches = []
    for pattern in patterns:
        matches.extend(pattern.finditer(text))
    return sorted(matches, key=lambda match: match.start())


def heavy_de_sentences(text: str):
    matches = []
    for match in re.finditer(r"[^。！？!?\n]+(?:[。！？!?]|$)", text):
        value = match.group()
        if han_count(value) >= 38 and value.count("的") >= 4:
            matches.append(match)
    return matches


def anaphora_runs(text: str, minimum: int = 3):
    matches = []
    for sentence in re.finditer(r"[^。！？!?\n]+(?:[。！？!?]|$)", text):
        clauses = [
            clause.strip()
            for clause in re.split(r"[，、；,;]", sentence.group())
            if han_count(clause) >= 3
        ]
        if len(clauses) < minimum:
            continue
        run = 1
        for previous, current in zip(clauses, clauses[1:]):
            if previous[:2] == current[:2] and re.match(r"[\u4e00-\u9fff]{2}", current):
                run += 1
                if run >= minimum:
                    matches.append(sentence)
                    break
            else:
                run = 1
    return matches


def sentence_length_cv(text: str):
    lengths = [
        han_count(match.group())
        for match in re.finditer(r"[^。！？!?\n]+[。！？!?]", text)
        if han_count(match.group()) >= 4
    ]
    if len(lengths) < 12:
        return None
    mean = sum(lengths) / len(lengths)
    if mean == 0:
        return None
    variance = sum((value - mean) ** 2 for value in lengths) / len(lengths)
    return (variance**0.5) / mean, len(lengths)


def bracket_highlights(text: str):
    return list(re.finditer(r"[「『][^」』\n]{1,6}[」』]", text))


def prose_paragraphs(text: str) -> list[Paragraph]:
    paragraphs = []
    cursor = 0
    for block in re.split(r"\n\s*\n", text):
        position = text.find(block, cursor)
        cursor = max(position + len(block), cursor)
        clean = re.sub(r"[>*_`]", "", block).strip()
        if not clean or clean.startswith(("#", "http", "![", "```", "|")):
            continue
        if re.match(r"^(?:[-+*]|\d+[.、])\s", clean):
            continue
        count = han_count(clean)
        if count < 4:
            continue
        sentences = max(1, len(re.findall(r"[。！？!?]", clean)))
        paragraphs.append(Paragraph(position, clean, count, sentences))
    return paragraphs


def prose_lines(text: str) -> list[tuple[int, int]]:
    spans = []
    for match in re.finditer(r"[^\n]+", text):
        value = match.group().strip()
        if value.startswith(("#", "|", "![")) or han_count(value) < 4:
            continue
        spans.append(match.span())
    return spans


def metaphor_cluster(text: str, distance: int = 800):
    hits = []
    for field, words in METAPHOR_FIELDS.items():
        for word in words:
            for match in re.finditer(re.escape(word), text):
                hits.append((match.start(), field, word))
    hits.sort()
    for index, (start, _, _) in enumerate(hits):
        window = [hit for hit in hits[index:] if hit[0] - start <= distance]
        fields = {hit[1] for hit in window}
        if len(fields) >= 3:
            return window, fields
    return None


def short_streak(paragraphs: list[Paragraph], limit: int = 4):
    streak = []
    for paragraph in paragraphs:
        if paragraph.han <= 24 and paragraph.sentences <= 1:
            streak.append(paragraph)
            if len(streak) >= limit:
                return streak
        else:
            streak = []
    return None


def opener_counts(paragraphs: list[Paragraph]):
    counts = collections.Counter()
    examples = {}
    for paragraph in paragraphs:
        value = paragraph.text.lstrip("“‘\"（(「")
        for opener in REPEATED_OPENERS:
            if value.startswith(opener):
                counts[opener] += 1
                examples.setdefault(opener, paragraph.position)
                break
    return counts, examples


def read_text(path: str) -> str:
    if path == "-":
        return sys.stdin.read()
    return Path(path).read_text(encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description="检查中文成稿的硬禁令与模型化形状")
    parser.add_argument(
        "--mode",
        choices=("story", "note"),
        default="story",
        help="story=个人博客/微信公众号长文（默认）；note=GitHub 公开技术与学习笔记",
    )
    parser.add_argument("path", help="Markdown / MDX 或纯文本文件路径；传 - 从标准输入读取")
    args = parser.parse_args()

    try:
        text = read_text(args.path)
    except (OSError, UnicodeError) as error:
        print(f"无法读取稿件：{error}", file=sys.stderr)
        return 2

    prose = mask_non_prose(text)
    total_han = han_count(prose)
    if total_han == 0:
        print("没有检测到正文汉字。", file=sys.stderr)
        return 2

    failures: list[str] = []
    warnings: list[str] = []

    # CommonMark 中文句末标点闭合加粗粘连检查（两种模式皆必查）
    bold_clings = list(CJK_BOLD_CLING_PATTERN.finditer(prose))
    if bold_clings:
        lines = "、".join(str(line_number(text, m.start())) for m in bold_clings[:8])
        failures.append(
            f"CommonMark 中文加粗粘连共 {len(bold_clings)} 处（第 {lines} 行）："
            "闭合 ** 前为句末标点且后紧接汉字会导致 ** 裸露，闭合 ** 后请加一个空格。"
        )

    if args.mode == "story":
        quote_colons = []
        for symbol, label in STORY_FORBIDDEN_PUNCTUATION.items():
            matches = list(re.finditer(re.escape(symbol) + "+", prose))
            if symbol in ("：", ":"):
                hard = []
                for match in matches:
                    before = prose[match.start() - 1 : match.start()]
                    after = prose[match.end() : match.end() + 1]
                    if before.isdigit() and after.isdigit():
                        continue
                    tail = prose[match.end() : match.end() + 2].lstrip()
                    if tail[:1] in ("「", "『", "“", "‘", '"'):
                        quote_colons.append(match)
                    else:
                        hard.append(match)
                matches = hard
            if matches:
                lines = "、".join(str(line_number(text, match.start())) for match in matches[:8])
                failures.append(f"{label}共 {len(matches)} 处，出现在第 {lines} 行。")
        if quote_colons:
            lines = "、".join(str(line_number(text, match.start())) for match in quote_colons[:8])
            warnings.append(
                f"引出原话的冒号 {len(quote_colons)} 处（第 {lines} 行），确认引号内确为人物直接原话。"
            )

        double_quotes = list(STORY_DOUBLE_QUOTE_PATTERN.finditer(prose))
        if double_quotes:
            lines = "、".join(
                dict.fromkeys(str(line_number(text, m.start())) for m in double_quotes[:8])
            )
            failures.append(
                f"双引号共 {len(double_quotes)} 处（第 {lines} 行）：故事长文禁用双引号，需引用或强调请改用「」或直接去掉。"
            )

        headings = list(re.finditer(r"^#{1,6}[ \t]+\S+.*$", prose, re.MULTILINE))
        if headings:
            lines = "、".join(str(line_number(text, m.start())) for m in headings[:8])
            warnings.append(
                f"正文出现 Markdown 小标题 {len(headings)} 处（第 {lines} 行）："
                "故事长文默认不加小标题，靠口语转场一口气顺下来。"
            )

        bullets = list(re.finditer(r"^[ \t]*[-+*][ \t]+\S+.*$", prose, re.MULTILINE))
        if len(bullets) > 4:
            lines = "、".join(str(line_number(text, m.start())) for m in bullets[:6])
            warnings.append(
                f"列表项共 {len(bullets)} 行（第 {lines} 行起）："
                "确认仅用于文末 2-3 行渠道索引，叙事主干勿用 bullet 罗列观点或报功能菜名。"
            )
    else:
        # --mode note：GitHub 公开技术笔记专属检查
        for match in all_matches(prose, NOTE_REDACTION_DECLARATION_PATTERNS):
            failures.append(
                f"禁止写脱敏声明，第 {line_number(text, match.start())} 行，“{excerpt(match.group(), 48)}”（请直接静默脱敏）。"
            )
        for match in all_matches(prose, NOTE_REDUNDANT_TOC_PATTERNS):
            failures.append(
                f"冗余前置问题目录，第 {line_number(text, match.start())} 行，“{excerpt(match.group(), 48)}”（删掉前置清单，直奔首个问题标题）。"
            )
        for match in NOTE_NUMBERED_H2_PATTERN.finditer(prose):
            failures.append(
                f"二级标题带序号，第 {line_number(text, match.start())} 行，“{excerpt(match.group(), 48)}”（去掉编号，直接写完整真实疑问句）。"
            )
        for match in NOTE_SUMMARY_H2_PATTERN.finditer(prose):
            failures.append(
                f"冗余总结收尾节，第 {line_number(text, match.start())} 行，“{excerpt(match.group(), 48)}”（技术备忘记完最后一个边界直接停笔）。"
            )
        non_question_h2 = [
            match
            for match in re.finditer(r"^##[ \t]+([^\n]+)$", prose, re.MULTILINE)
            if "？" not in match.group(1) and "?" not in match.group(1)
        ]
        if non_question_h2:
            lines = "、".join(str(line_number(text, m.start())) for m in non_question_h2[:6])
            warnings.append(
                f"第 {lines} 行的二级标题不含问号，确认是否为完整、说人话的真实踩坑问题句而非教科书提纲标题。"
            )
        dashes = list(re.finditer(r"—+|–+", prose))
        if len(dashes) > 2:
            lines = "、".join(str(line_number(text, m.start())) for m in dashes[:8])
            warnings.append(
                f"破折号共 {len(dashes)} 处（第 {lines} 行），建议控制在 0-2 处以内，其余改用逗号、冒号或句号。"
            )

    # 两种模式共用的硬禁令检查
    stop_matches = non_overlapping_terms(prose, HARD_STOPS)
    for position, phrase in stop_matches:
        failures.append(f"硬停词，第 {line_number(text, position)} 行，{phrase}")

    jargon_matches = non_overlapping_terms(prose, HARD_JARGON)
    for position, phrase in jargon_matches:
        failures.append(f"黑话，第 {line_number(text, position)} 行，{phrase}")

    context_jargon_matches = non_overlapping_terms(prose, CONTEXT_JARGON)
    hard_spans = [(position, position + len(phrase)) for position, phrase in jargon_matches]
    context_jargon_matches = [
        (position, phrase)
        for position, phrase in context_jargon_matches
        if not any(
            position < end and position + len(phrase) > start for start, end in hard_spans
        )
    ]
    if context_jargon_matches:
        samples = "、".join(dict.fromkeys(phrase for _, phrase in context_jargon_matches))
        lines = "、".join(
            dict.fromkeys(str(line_number(text, position)) for position, _ in context_jargon_matches[:8])
        )
        warnings.append(
            f"有 {len(context_jargon_matches)} 处词语需结合语境判断（第 {lines} 行：{samples}），本义准确时保留，用来抬价时改写。"
        )

    road_signs = all_matches(prose, ROAD_SIGN_PATTERNS)
    for match in road_signs:
        failures.append(
            f"模型路标，第 {line_number(text, content_start(match))} 行，“{excerpt(match.group().lstrip(ROAD_STRIP_CHARS))}”"
        )

    template_frames = []
    p_lines = prose_lines(prose)
    if p_lines:
        first_start, first_end = p_lines[0]
        for pattern in ERA_OPENER_PATTERNS:
            template_frames.extend(
                (match, "时代套话开头") for match in pattern.finditer(prose, first_start, first_end)
            )
        last_start, last_end = p_lines[-1]
        unquoted = QUOTED_SPANS.sub(lambda match: " " * len(match.group()), prose)
        template_frames.extend(
            (match, "号召式结尾") for match in RALLY_CLOSE_PATTERN.finditer(unquoted, last_start, last_end)
        )
    template_frames.extend(
        (match, "套话开头") for match in COMMON_OPENER_PATTERN.finditer(prose)
    )
    template_frames.sort(key=lambda item: item[0].start())
    for match, label in template_frames:
        failures.append(
            f"{label}，第 {line_number(text, content_start(match))} 行，“{excerpt(match.group(), 36)}”"
        )

    enumeration_first = list(ENUMERATION_FIRST.finditer(prose))
    enumeration_rest = [
        match
        for match in ENUMERATION_REST.finditer(prose)
        if enumeration_first and match.start() > enumeration_first[0].start()
    ]
    if enumeration_first and enumeration_rest:
        warnings.append(
            f"“首先……其次……最后”提纲骨架（第 {line_number(text, content_start(enumeration_first[0]))} 行起），建议改按事情发生的真实顺序推进。"
        )

    pivots = all_matches(prose, PIVOT_PATTERNS)
    for match in pivots:
        failures.append(
            f"禁用翻案句，第 {line_number(text, match.start())} 行，“{excerpt(match.group())}”"
        )

    occupied_spans = [match.span() for match in pivots]
    semantic_pivots = []
    for match in all_matches(prose, SEMANTIC_PIVOT_PATTERNS):
        if any(match.start() < end and match.end() > start for start, end in occupied_spans):
            continue
        semantic_pivots.append(match)
        occupied_spans.append(match.span())
    for match in semantic_pivots:
        warnings.append(
            f"疑似翻案腔变形，第 {line_number(text, match.start())} 行，“{excerpt(match.group(), 44)}”，若属先立假靶再推翻请改正面陈述。"
        )

    anaphoras = anaphora_runs(prose)
    for match in anaphoras[:4]:
        warnings.append(
            f"三连以上同构排比，第 {line_number(text, match.start())} 行，“{excerpt(match.group(), 44)}”，最多留两项。"
        )

    lyric_matches = non_overlapping_terms(prose, LYRIC_WORDS)
    if len(lyric_matches) >= 2:
        samples = "、".join(dict.fromkeys(term for _, term in lyric_matches))
        warnings.append(
            f"模型偏爱抒情词 {len(lyric_matches)} 处（{samples}），写物理对象时保留，给抽象概念穿衣服时删掉。"
        )

    nominalizations = all_matches(prose, NOMINALIZATION_PATTERNS)
    for match in nominalizations[:4]:
        warnings.append(
            f"动词名词化，第 {line_number(text, match.start())} 行，“{excerpt(match.group(), 36)}”，还原成直接动词。"
        )

    conjunction_hits = non_overlapping_terms(prose, CONJUNCTIONS)
    if total_han >= 600 and len(conjunction_hits) * 1000 / total_han > 7:
        samples = "、".join(
            f"{term} {count} 次"
            for term, count in collections.Counter(term for _, term in conjunction_hits).most_common(4)
        )
        warnings.append(
            f"连词密度偏高（每千字 {len(conjunction_hits) * 1000 // total_han} 个：{samples}），中文小句靠语序和事理相接，试着删掉一半。"
        )

    highlights = bracket_highlights(prose)
    highlight_limit = max(3, total_han // 700)
    if len(highlights) > highlight_limit:
        samples = "、".join(dict.fromkeys(match.group() for match in highlights[:6]))
        warnings.append(
            f"「」括起的短词共 {len(highlights)} 处（{samples}），过密容易像批量造金句。"
        )

    cv_result = sentence_length_cv(prose)
    if cv_result and cv_result[0] < 0.42:
        warnings.append(
            f"全文 {cv_result[1]} 个句子长度过于整齐（变异系数 {cv_result[0]:.2f} < 0.42），压短几句落地，放开几句一气呵成。"
        )

    marker_matches = non_overlapping_terms(prose, SOFT_MARKERS)
    marker_limit = max(2, total_han // 900)
    if len(marker_matches) > marker_limit:
        samples = "、".join(dict.fromkeys(term for _, term in marker_matches))
        warnings.append(
            f"软性洞察路标共 {len(marker_matches)} 处（提醒线 {marker_limit} 处：{samples}）。"
        )

    left_branches = all_matches(prose, LEFT_BRANCH_PATTERNS)
    left_limit = max(2, total_han // 1200)
    if len(left_branches) > left_limit:
        samples = "；".join(
            f"第 {line_number(text, content_start(m))} 行“{excerpt(m.group(), 44)}”"
            for m in left_branches[:4]
        )
        warnings.append(f"长前置成分共 {len(left_branches)} 处，主干可能出现太晚：{samples}")

    dense_de = heavy_de_sentences(prose)
    dense_de_limit = max(1, total_han // 1500)
    if len(dense_de) > dense_de_limit:
        samples = "；".join(
            f"第 {line_number(text, m.start())} 行“{excerpt(m.group(), 44)}”"
            for m in dense_de[:4]
        )
        warnings.append(f"有 {len(dense_de)} 个长句含 4 个以上“的”，先把做事的人和动作放前面：{samples}")

    paragraphs = prose_paragraphs(prose)
    if args.mode == "story" and len(paragraphs) >= 10:
        one_sentence = sum(paragraph.sentences <= 1 for paragraph in paragraphs)
        ratio = one_sentence / len(paragraphs)
        if ratio >= 0.75:
            warnings.append(f"正文中 {ratio:.0%} 的段落只有一句话，留意是否形成单调的短句鼓点。")

    streak = short_streak(paragraphs)
    if streak:
        warnings.append(
            f"从第 {line_number(text, streak[0].position)} 行起连续 {len(streak)} 个短促单句段，检查是否在排队喊口号。"
        )

    counts, opener_examples = opener_counts(paragraphs)
    repeated = [(opener, count) for opener, count in counts.items() if count >= 4]
    if repeated:
        details = "、".join(f"{opener} {count} 次" for opener, count in repeated)
        first_pos = min(opener_examples[opener] for opener, _ in repeated)
        warnings.append(f"段落固定开场重复（第 {line_number(text, first_pos)} 行附近起：{details}）。")

    metaphors = metaphor_cluster(prose)
    if metaphors:
        window, fields = metaphors
        samples = "、".join(dict.fromkeys(hit[2] for hit in window))
        warnings.append(
            f"800 字内混用 {len(fields)} 套借喻（{'、'.join(sorted(fields))}：{samples}），还原成本义试试。"
        )

    print(f"模式 {args.mode} | 正文汉字数 {total_han}")
    print(
        f"翻案句 {len(pivots)}，翻案变形 {len(semantic_pivots)}，"
        f"同构排比 {len(anaphoras)}，名词化 {len(nominalizations)}，"
        f"黑话 {len(jargon_matches)}，硬停词 {len(stop_matches)}，"
        f"模型路标 {len(road_signs)}，套话首尾 {len(template_frames)}，"
        f"需辨语境词 {len(context_jargon_matches)}，抒情词 {len(lyric_matches)}"
    )

    if failures:
        print("\n需要修改（硬禁令）")
        for item in failures:
            print(f"- {item}")

    if warnings:
        print("\n需要人工判断（形状与语境提醒）")
        for item in warnings:
            print(f"- {item}")

    if not failures and not warnings:
        print("\n未发现检查器覆盖的问题。")

    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
