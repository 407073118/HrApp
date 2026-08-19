"""HTML 日报导入器测试。"""

from __future__ import annotations

import hashlib
from datetime import date

import pytest


def test_parse_html_extracts_mobile_friendly_sections_and_source_metadata() -> None:
    """HTML 应转换为标题、摘要、列表和表格组成的结构化日报。"""
    from app.modules.briefs.importer import parse_brief_html

    html = """
    <!doctype html>
    <html lang="zh-CN">
      <head>
        <meta charset="utf-8">
        <meta name="description" content="盘前先判断科技拥挤，再验证成交与广度。">
        <title>2026-08-19 A股盘前早会报告</title>
      </head>
      <body>
        <h1>A股盘前早会报告</h1>
        <p>这段导语不应覆盖 meta 摘要。</p>
        <h2>30秒摘要</h2>
        <ul>
          <li>指数稳定不等于赚钱效应修复</li>
          <li>先核对真实持仓，再判断行业</li>
        </ul>
        <h2>关键数据</h2>
        <table>
          <tr><th>指标</th><th>数值</th></tr>
          <tr><td>上涨家数</td><td>1,842</td></tr>
        </table>
        <script>window.secret = '不应进入正文';</script>
      </body>
    </html>
    """.encode()

    parsed = parse_brief_html(html, filename="2026-08-19_A股盘前早会报告.html")

    assert parsed.title == "2026-08-19 A股盘前早会报告"
    assert parsed.brief_date == date(2026, 8, 19)
    assert parsed.summary == "盘前先判断科技拥挤，再验证成交与广度。"
    assert [section.name for section in parsed.payload.sections] == ["30秒摘要", "关键数据"]
    assert parsed.payload.sections[0].items == [
        "指数稳定不等于赚钱效应修复",
        "先核对真实持仓，再判断行业",
    ]
    assert parsed.payload.sections[1].items == ["指标｜数值", "上涨家数｜1,842"]
    assert parsed.payload.highlights == [
        "指数稳定不等于赚钱效应修复",
        "先核对真实持仓，再判断行业",
        "指标｜数值",
    ]
    assert parsed.payload.source is not None
    assert parsed.payload.source.filename == "2026-08-19_A股盘前早会报告.html"
    assert parsed.payload.source.sha256 == hashlib.sha256(html).hexdigest()


def test_parse_html_supports_gb18030_and_filename_date() -> None:
    """旧式中文 HTML 没有 meta 时，应回退到首段摘要和文件名日期。"""
    from app.modules.briefs.importer import parse_brief_html

    html = """
    <html><head><title>合润盘前日报</title></head><body>
      <h1>合润盘前日报</h1>
      <p>隔夜市场震荡，今日先看组合风险。</p>
      <h2>持仓影响</h2><p>高位成长仓位先观察，不抢开盘反弹。</p>
    </body></html>
    """.encode("gb18030")

    parsed = parse_brief_html(html, filename="2026-08-20_盘前日报.htm")

    assert parsed.brief_date == date(2026, 8, 20)
    assert parsed.summary == "隔夜市场震荡，今日先看组合风险。"
    assert parsed.payload.sections[0].name == "持仓影响"
    assert parsed.payload.sections[0].items == ["高位成长仓位先观察，不抢开盘反弹。"]


def test_parse_html_rejects_document_without_readable_content() -> None:
    """空壳 HTML 不得发布为一篇空日报。"""
    from app.core.errors import AppError
    from app.modules.briefs.importer import parse_brief_html

    with pytest.raises(AppError) as error:
        parse_brief_html(b"<html><script>alert(1)</script></html>", filename="2026-08-19.html")

    assert error.value.code == "BRIEF_IMPORT_EMPTY"
