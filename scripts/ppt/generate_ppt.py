"""
生成技术答辩 PPT。
用法:
    python scripts/ppt/generate_ppt.py [输出文件.pptx]
"""

import sys
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.util import Inches, Pt

PROJECT_ROOT = Path(__file__).parent.parent


def set_slide_title(slide, title: str, subtitle: str = ""):
    """设置幻灯片标题。"""
    slide.shapes.title.text = title
    if subtitle and len(slide.placeholders) > 1:
        slide.placeholders[1].text = subtitle


def add_title_slide(prs, title: str, subtitle: str):
    slide_layout = prs.slide_layouts[0]  # Title Slide
    slide = prs.slides.add_slide(slide_layout)
    set_slide_title(slide, title, subtitle)
    return slide


def add_section_slide(prs, title: str, bullets: list[str]):
    """标题 + 项目列表。"""
    slide_layout = prs.slide_layouts[1]  # Title and Content
    slide = prs.slides.add_slide(slide_layout)
    set_slide_title(slide, title)
    tf = slide.placeholders[1].text_frame
    tf.clear()
    for i, bullet in enumerate(bullets):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.text = bullet
        p.level = 0
        p.font.size = Pt(20)
    return slide


def add_two_column_slide(
    prs,
    title: str,
    left_title: str,
    left_items: list[str],
    right_title: str,
    right_items: list[str],
):
    """两栏对比幻灯片。"""
    slide_layout = prs.slide_layouts[5]  # Blank
    slide = prs.slides.add_slide(slide_layout)

    # 标题
    title_shape = slide.shapes.add_textbox(Inches(0.5), Inches(0.3), Inches(9), Inches(1))
    title_shape.text_frame.text = title
    title_shape.text_frame.paragraphs[0].font.size = Pt(32)
    title_shape.text_frame.paragraphs[0].font.bold = True

    # 左栏
    left = slide.shapes.add_textbox(Inches(0.5), Inches(1.4), Inches(4.3), Inches(6))
    tf = left.text_frame
    tf.text = left_title
    tf.paragraphs[0].font.size = Pt(24)
    tf.paragraphs[0].font.bold = True
    tf.paragraphs[0].font.color.rgb = RGBColor(0x1A, 0x5F, 0x7A)
    for item in left_items:
        p = tf.add_paragraph()
        p.text = item
        p.level = 0
        p.font.size = Pt(18)

    # 右栏
    right = slide.shapes.add_textbox(Inches(5.2), Inches(1.4), Inches(4.3), Inches(6))
    tf = right.text_frame
    tf.text = right_title
    tf.paragraphs[0].font.size = Pt(24)
    tf.paragraphs[0].font.bold = True
    tf.paragraphs[0].font.color.rgb = RGBColor(0x7A, 0x3F, 0x1A)
    for item in right_items:
        p = tf.add_paragraph()
        p.text = item
        p.level = 0
        p.font.size = Pt(18)

    return slide


def add_code_slide(prs, title: str, code: str):
    """代码/流程文本幻灯片。"""
    slide_layout = prs.slide_layouts[5]
    slide = prs.slides.add_slide(slide_layout)

    title_shape = slide.shapes.add_textbox(Inches(0.5), Inches(0.3), Inches(9), Inches(0.8))
    title_shape.text_frame.text = title
    title_shape.text_frame.paragraphs[0].font.size = Pt(28)
    title_shape.text_frame.paragraphs[0].font.bold = True

    box = slide.shapes.add_textbox(Inches(0.5), Inches(1.2), Inches(9), Inches(6.3))
    tf = box.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    p.text = code
    p.font.name = "Consolas"
    p.font.size = Pt(16)
    p.font.color.rgb = RGBColor(0x20, 0x20, 0x20)

    return slide


def main():
    output = (
        Path(sys.argv[1])
        if len(sys.argv) > 1
        else PROJECT_ROOT / "docs" / "答辩PPT_智能家庭影院.pptx"
    )
    output.parent.mkdir(parents=True, exist_ok=True)

    prs = Presentation()
    prs.slide_width = Inches(10)
    prs.slide_height = Inches(7.5)

    # 1. 封面
    add_title_slide(
        prs,
        "智能家庭影院",
        "豆瓣电影数据可视化 + AI 推荐 + TVBox 源播放\n技术答辩",
    )

    # 2. 项目概述
    add_section_slide(
        prs,
        "项目概述",
        [
            "基于豆瓣电影 Top250 / 高分片库的数据可视化影院系统",
            "课程侧：数据分析大屏、多维度统计、AI 影评简报",
            "实用侧：家庭影院点播、TVBox 源接入、点击即播",
            "数据驱动：从爬虫采集到 Web 展示的完整闭环",
            "AI 赋能：RAG 模糊找片、个性化推荐、单部影片洞察",
        ],
    )

    # 3. 业务价值
    add_section_slide(
        prs,
        "业务价值与场景",
        [
            "数据可视化：评分分布、导演统计、国家/类型/年份趋势等 11 个维度",
            "智能选片：自然语言描述找片，降低家庭决策成本",
            "家庭模式：按成员偏好过滤类型，适合亲子/家庭观影",
            "TVBox 播放：整合公开 CMS 源，实现零成本点播",
            "可扩展：按相同模式可接入图书、音乐等业务线",
        ],
    )

    # 4. 系统架构
    add_code_slide(
        prs,
        "系统架构",
        """run.py
├── core/                      # 全局配置 + 通用工具
├── pipelines/movie/
│   ├── crawler/               # 发现 → 爬取 → API 补全
│   └── analyzer/analyze.py    # 清洗 → 11 维分析 → TF-IDF 索引
├── sources/tvbox/engine.py    # TVBox CMS 源解析
└── web/                       # Flask 应用
    ├── app.py                 # 应用工厂（67 行）
    ├── routes/                # Blueprints：pages/api/sse/tvbox
    ├── services/              # 业务服务：movies/ai/tvbox/user
    ├── rag_engine.py          # TF-IDF 检索
    └── data/                  # CSV + SQLite + 缓存""",
    )

    # 5. 数据流程
    add_section_slide(
        prs,
        "数据流程：discover → crawl → enrich → analyze → web",
        [
            "发现：从豆瓣片单/榜单收集候选电影 ID",
            "爬取：抓取 Top250 列表与详情（requests / selenium）",
            "补全：通过豆瓣移动 API 补充字段，生成 movies_enriched.csv",
            "分析：清洗数据，生成 11 个分析数据集 + TF-IDF 索引",
            "展示：Flask Web 提供页面、API、AI SSE、TVBox 代理",
        ],
    )

    # 6. 算法：TF-IDF RAG
    add_two_column_slide(
        prs,
        "算法设计 ①：RAG 模糊找片",
        "业务需求",
        [
            '用户说："想看点治愈系的高分动画"',
            "无法精确匹配片名或类型",
            "需要理解语义并召回相关电影",
            "最后由 LLM 生成推荐理由",
        ],
        "技术实现",
        [
            "本地 TF-IDF 索引：片名/导演/主演/类型/国家/简介/短评",
            "简单正则分词：2+ 中文字符或 2+ 字母/数字",
            "余弦相似度初筛 Top-30 候选",
            "DeepSeek LLM 精排并生成推荐理由",
            "零向量库依赖，本地即可运行",
        ],
    )

    # 7. 算法：AI 推荐
    add_two_column_slide(
        prs,
        "算法设计 ②：AI 个性化推荐",
        "业务输入",
        [
            "收藏夹历史",
            "家庭模式开关",
            "排除类型（恐怖/情色/惊悚）",
            "用户画像（类型/导演/演员/氛围）",
        ],
        "技术实现",
        [
            "构建 Prompt：片库概况 + 用户上下文 + 电影摘要",
            "SSE 流式输出 DeepSeek 推荐结果",
            "画像更新：从 LLM 输出提取 JSON 块合并到 SQLite",
            "持续学习用户偏好，越用越准",
        ],
    )

    # 8. 算法与业务协调
    add_section_slide(
        prs,
        "算法与业务的协调",
        [
            "轻量优先：TF-IDF 替代向量库，满足课程/家庭场景的可部署性",
            "可控成本：RAG 先本地召回，再调用 LLM，减少 Token 消耗",
            "安全过滤：家庭模式在业务层过滤，算法层无需感知敏感内容",
            "可解释性：LLM 输出推荐理由和场景标签，用户知道为何推荐",
            "离线可用：分析数据集与索引本地生成，Web 启动不依赖外部 AI",
        ],
    )

    # 9. 工程化改进
    add_section_slide(
        prs,
        "工程化改进（本次重构）",
        [
            "web/app.py 从 1750 行拆分为 67 行应用工厂 + Blueprints + Services",
            "配置集中化：core/config.py 统一管理路径/API/默认值",
            "代码质量：ruff lint/format + pre-commit 钩子",
            "测试覆盖：28 → 63 个用例，新增服务层单元测试",
            "数据刷新：scripts/refresh_movies.py 一键执行分析/爬虫流程",
            "Makefile：make analyze / test / lint / format / check",
        ],
    )

    # 10. 技术栈
    add_section_slide(
        prs,
        "技术栈",
        [
            "后端：Python 3.12 + Flask（无 ORM）",
            "数据分析：pandas + numpy + scikit-learn (TF-IDF)",
            "AI：OpenAI SDK + DeepSeek API（SSE 流式）",
            "爬虫：requests + BeautifulSoup + selenium",
            "数据库：SQLite WAL 模式（用户状态与缓存）",
            "工程化：pytest + ruff + pre-commit + Makefile",
        ],
    )

    # 11. 总结
    add_section_slide(
        prs,
        "总结",
        [
            "一个完整的数据可视化 + 家庭影院系统",
            "算法侧：TF-IDF 召回 + LLM 精排，兼顾效果与成本",
            "业务侧：大屏、搜索、推荐、播放、收藏形成闭环",
            "工程侧：模块化、可测试、可扩展、易维护",
            "后续：可接入 GitHub Actions CI、向量模型升级、更多数据源",
        ],
    )

    prs.save(output)
    print(f"✅ PPT 已生成: {output}")


if __name__ == "__main__":
    main()
