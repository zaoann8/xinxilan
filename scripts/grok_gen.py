#!/usr/bin/env python3
"""
grok_gen.py — 签证材料生成器（Grok 翻译 + Python 排版）

输出两个独立文件（适配 INZ 在线系统双上传位）:
  1. 原件扫描 PDF — 竖版 A4，仅展示原图
  2. 翻译件 PDF   — 竖版 A4，翻译表格 + 译者声明

用法:
  from grok_gen import generate_original, generate_translation, make_styles
"""

import os, io, json
from datetime import date
from PIL import Image, ImageOps
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.units import mm
from reportlab.platypus import (
    SimpleDocTemplate, Table, TableStyle,
    Paragraph, Spacer, Image as RLImage,
)
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT, TA_CENTER, TA_RIGHT
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

# ── 颜色 ──
COLOR_DARK_BLUE  = colors.HexColor("#1A3A5C")
COLOR_MID_BLUE   = colors.HexColor("#2C5F8A")
COLOR_LIGHT_BLUE = colors.HexColor("#EEF3F8")
COLOR_ALT_ROW    = colors.HexColor("#F5F7FA")
COLOR_BORDER     = colors.HexColor("#CCCCCC")
COLOR_DARK_TEXT  = colors.HexColor("#1A1A1A")
COLOR_GREY_TEXT  = colors.HexColor("#555555")
COLOR_WHITE      = colors.white

# ── 字体（一次注册）──
_FONT_REGISTERED = False

def _register_font():
    global _FONT_REGISTERED
    if not _FONT_REGISTERED:
        pdfmetrics.registerFont(TTFont("CN", '/System/Library/Fonts/STHeiti Light.ttc', subfontIndex=0))
        _FONT_REGISTERED = True

def make_styles():
    """返回全局样式字典（包含译者信息占位）。"""
    _register_font()
    base = ParagraphStyle("base", fontName="CN", fontSize=9, textColor=COLOR_DARK_TEXT)
    return {
        "Normal": base,
        "section": ParagraphStyle("section", parent=base, fontName="CN", fontSize=11,
                                  textColor=COLOR_WHITE, backColor=COLOR_MID_BLUE,
                                  leftIndent=5, rightIndent=5, spaceBefore=8, spaceAfter=4,
                                  leading=14),
        "field_label": ParagraphStyle("fl", parent=base, fontName="CN", fontSize=8.5,
                                      textColor=COLOR_DARK_TEXT),
        "field_value": ParagraphStyle("fv", parent=base, fontName="CN", fontSize=8.5,
                                      textColor=COLOR_DARK_TEXT),
        "translator": ParagraphStyle("tr", parent=base, fontName="CN", fontSize=7,
                                     textColor=COLOR_GREY_TEXT, alignment=TA_RIGHT),
        # 译者信息（由 gen_all.py 注入）
        "_show_translator": False,
        "_translator_name": "",
        "_translator_addr": "",
        "_translator_phone": "",
        "_translator_qual": "",
    }


# ── 图片加载 ──
def load_image(path, max_dim=1200):
    """加载图片，EXIF修正，压缩，返回 RLImage + (w_mm, h_mm)。"""
    pil = Image.open(path)
    pil = ImageOps.exif_transpose(pil)
    w, h = pil.size
    if max(w, h) > max_dim:
        ratio = max_dim / max(w, h)
        pil = pil.resize((int(w * ratio), int(h * ratio)), Image.LANCZOS)
        w, h = pil.size
    if pil.mode == 'RGBA':
        bg = Image.new('RGB', pil.size, (255, 255, 255))
        bg.paste(pil, pil)
        pil = bg
    elif pil.mode != 'RGB':
        pil = pil.convert('RGB')
    buf = io.BytesIO()
    pil.save(buf, format='JPEG', quality=85)
    buf.seek(0)
    return RLImage(buf, width=w, height=h), w, h


def _fit_image_to_page(pil_img, page_w, page_h, margin=12*mm):
    """将 PIL 图片适配到页面内，返回 RLImage + (w_pt, h_pt)。"""
    max_w = page_w - 2 * margin
    max_h = page_h - 2 * margin
    pw, ph = pil_img.size
    ratio = min(max_w / pw, max_h / ph, 1.0)
    w_pt = pw * ratio
    h_pt = ph * ratio
    # RLImage 需要 file-like object，不能直接传 PIL Image
    buf = io.BytesIO()
    pil_img.save(buf, format='JPEG', quality=92)
    buf.seek(0)
    return RLImage(buf, width=w_pt, height=h_pt), w_pt, h_pt


# ── 翻译表构建 ──
def _clean_field_en(text: str) -> str:
    """清洗 field_en：移除末尾中文括号注释（如 'Issuing Authority (签发机关)' → 'Issuing Authority'）。"""
    import re
    return re.sub(r'\s*\([^)]*[一-鿿][^)]*\)\s*$', '', text).strip()

def make_table(fields, styles, col_widths=None, translation_only=True):
    """fields: [{field_en, text_cn, text_en}]。单元格用 Paragraph 自动换行。

    translation_only=True:  2列（Field | English Translation），纯英文翻译件用
    translation_only=False: 3列（Field | 中文原文 | English Translation），合并参考件用
    """
    cell_style = ParagraphStyle(
        "cell", fontName="CN", fontSize=8.5, leading=11,
        textColor=COLOR_DARK_TEXT, alignment=TA_LEFT,
    )
    header_style = ParagraphStyle(
        "cell_h", fontName="CN", fontSize=8.5, leading=11,
        textColor=COLOR_WHITE, alignment=TA_CENTER,
    )

    if translation_only:
        if col_widths is None:
            col_widths = [55 * mm, 125 * mm]  # 180mm 可用宽
        data = [
            [Paragraph("Field", header_style),
             Paragraph("English Translation", header_style)]
        ]
        for f in fields:
            data.append([
                Paragraph(_clean_field_en(f["field_en"]), cell_style),
                Paragraph(f["text_en"], cell_style),
            ])
        col_align = [("ALIGN", (0, 1), (0, -1), "CENTER"),
                     ("ALIGN", (1, 1), (1, -1), "LEFT")]
    else:
        if col_widths is None:
            col_widths = [38 * mm, 58 * mm, 84 * mm]
        data = [
            [Paragraph("Field (English)", header_style),
             Paragraph("中文原文", header_style),
             Paragraph("English Translation", header_style)]
        ]
        for f in fields:
            data.append([
                Paragraph(f["field_en"], cell_style),
                Paragraph(f["text_cn"], cell_style),
                Paragraph(f["text_en"], cell_style),
            ])
        col_align = [("ALIGN", (0, 1), (0, -1), "CENTER"),
                     ("ALIGN", (1, 1), (-1, -1), "LEFT")]

    table = Table(data, colWidths=col_widths, repeatRows=1)
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), COLOR_MID_BLUE),
        ("TEXTCOLOR", (0, 0), (-1, 0), COLOR_WHITE),
        ("FONTNAME", (0, 0), (-1, 0), "CN"),
        ("FONTSIZE", (0, 0), (-1, 0), 8),
        ("ALIGN", (0, 0), (-1, 0), "CENTER"),
        ("FONTNAME", (0, 1), (-1, -1), "CN"),
        ("FONTSIZE", (0, 1), (-1, -1), 8),
        *col_align,
        ("GRID", (0, 0), (-1, -1), 0.4, COLOR_BORDER),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [COLOR_WHITE, COLOR_ALT_ROW]),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
    ]))
    return table


# ── 译者声明 ──
def _build_translator_declaration(styles):
    """生成符合 INZ 要求的译者声明段落列表。"""
    s = styles
    name = s.get("_translator_name", "")
    addr  = s.get("_translator_addr", "")
    phone = s.get("_translator_phone", "")
    qual  = s.get("_translator_qual", "")

    decl_style = ParagraphStyle(
        "decl", fontName="CN", fontSize=8, leading=12,
        textColor=COLOR_DARK_TEXT, alignment=TA_LEFT,
    )
    today = date.today().strftime("%d %B %Y")

    parts = [Spacer(1, 6 * mm)]

    if name:
        parts.append(Paragraph(
            f"I, {name}, of {addr}, certify that this is a true and correct "
            f"translation of the original document in Chinese to the best of my knowledge and ability.",
            decl_style))
        parts.append(Spacer(1, 4 * mm))
        parts.append(Paragraph(f"Translator Name: {name}", decl_style))
        if addr:
            parts.append(Paragraph(f"Address: {addr}", decl_style))
        if phone:
            parts.append(Paragraph(f"Phone: {phone}", decl_style))
        if qual:
            parts.append(Paragraph(f"Qualifications: {qual}", decl_style))
        parts.append(Spacer(1, 3 * mm))
        parts.append(Paragraph(f"Signature: _______________________", decl_style))
        parts.append(Paragraph(f"Date: {today}", decl_style))
    else:
        # 无译者信息时给出占位提示
        parts.append(Paragraph(
            "[Translator declaration — fill in translator name, address, phone, and qualifications per INZ requirements]",
            decl_style))

    return parts


# ══════════════════════════════════════════════
# 原件扫描 PDF — 竖版 A4，仅原图
# ══════════════════════════════════════════════
def generate_original(image_path, output_path):
    """
    生成原件扫描 PDF（竖版 A4，干净扫描件）。
    适配 INZ 在线系统「原件」上传位。
    """
    _register_font()
    pil = Image.open(image_path)
    pil = ImageOps.exif_transpose(pil)

    page_w, page_h = A4  # 595 × 842 pt
    img, iw, ih = _fit_image_to_page(pil, page_w, page_h)

    doc = SimpleDocTemplate(
        output_path, pagesize=A4,
        leftMargin=10 * mm, rightMargin=10 * mm,
        topMargin=10 * mm, bottomMargin=10 * mm,
    )
    story = []

    # 居中放置图片
    x_offset = (page_w - 2 * 10 * mm - iw) / 2
    img_table = Table([[img]], colWidths=[page_w - 2 * 10 * mm])
    img_table.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 0),
        ("TOPPADDING", (0, 0), (-1, -1), 0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
    ]))
    story.append(img_table)

    doc.build(story)

    size_kb = os.path.getsize(output_path) / 1024
    print(f"  [OK] 原件 → {os.path.basename(output_path)} ({size_kb:.1f} KB)")


# ══════════════════════════════════════════════
# 翻译件 PDF — 竖版 A4，翻译表 + 译者声明
# ══════════════════════════════════════════════
def generate_translation(json_data, output_path, title, styles=None):
    """
    生成翻译件 PDF（竖版 A4，纯翻译内容）。
    适配 INZ 在线系统「翻译件」上传位。

    json_data: Grok 返回的 {"fields": [...]} 或 dict
    styles:     make_styles() 返回的样式字典（含译者信息）
    """
    _register_font()
    if styles is None:
        styles = make_styles()

    fields = json_data.get("fields", json_data) if isinstance(json_data, dict) else json_data
    table = make_table(fields, styles)

    doc = SimpleDocTemplate(
        output_path, pagesize=A4,
        leftMargin=10 * mm, rightMargin=10 * mm,
        topMargin=12 * mm, bottomMargin=15 * mm,
    )
    story = []

    # 标题
    story.append(Paragraph(title, styles["section"]))
    story.append(Spacer(1, 4 * mm))

    # 翻译表
    story.append(table)

    # 译者声明（如果 styles 中有译者信息则生成完整声明）
    if styles.get("_show_translator") or styles.get("_translator_name"):
        for part in _build_translator_declaration(styles):
            story.append(part)
    else:
        # 默认提示
        story.append(Spacer(1, 6 * mm))
        story.append(Paragraph(
            "I certify that this is a true and correct translation of the original document.",
            ParagraphStyle("tmp", fontName="CN", fontSize=8, textColor=COLOR_GREY_TEXT)))
        story.append(Paragraph(
            f"Date: {date.today().strftime('%d %B %Y')}",
            ParagraphStyle("tmp2", fontName="CN", fontSize=8, textColor=COLOR_GREY_TEXT)))

    doc.build(story)

    size_kb = os.path.getsize(output_path) / 1024
    print(f"  [OK] 翻译 → {os.path.basename(output_path)} ({size_kb:.1f} KB)")


# ══════════════════════════════════════════════
# 兼容旧接口（左原/右译合并 PDF，不再用于提交流程）
# ══════════════════════════════════════════════
def generate_doc(image_path, json_data, output_path, title, translator=True):
    """
    [已弃用] 左原/右译合并 PDF。保留用于个人参考，提交请用 generate_original + generate_translation。
    """
    styles = make_styles()
    fields = json_data.get("fields", json_data) if isinstance(json_data, dict) else json_data

    table = make_table(fields, styles, translation_only=False)

    pil = Image.open(image_path)
    pil = ImageOps.exif_transpose(pil)
    img_w = 90 * mm
    img_h = img_w * pil.size[1] / pil.size[0]
    buf = io.BytesIO()
    pil_rgb = pil.convert('RGB') if pil.mode != 'RGB' else pil
    pil_rgb.save(buf, format='JPEG', quality=85)
    buf.seek(0)
    rl_img = RLImage(buf, width=img_w, height=img_h)

    doc = SimpleDocTemplate(
        output_path, pagesize=landscape(A4),
        leftMargin=10 * mm, rightMargin=10 * mm,
        topMargin=12 * mm, bottomMargin=15 * mm,
    )
    story = []

    img_cell = Table([[rl_img]], colWidths=[90 * mm])
    img_cell.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
    ]))

    trans_cell = Table([[table]], colWidths=[182 * mm])
    trans_cell.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 0),
    ]))

    layout = Table([[img_cell, trans_cell]], colWidths=[90 * mm, 182 * mm])
    layout.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP")]))

    story.append(Paragraph(title, styles["section"]))
    story.append(Spacer(1, 3 * mm))
    story.append(layout)

    if translator and styles.get("_show_translator"):
        story.append(Spacer(1, 3 * mm))
        story.append(Paragraph(
            f"Translated by: {styles.get('_translator_name', 'Professional Translation Services')} | "
            f"{styles.get('_translator_qual', 'Certified Translator')}",
            styles["translator"]
        ))

    doc.build(story)
    size_kb = os.path.getsize(output_path) / 1024
    print(f"  [OK] {os.path.basename(output_path)} ({size_kb:.1f} KB)")


# ── CLI（兼容旧用法）──
if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="签证材料生成器")
    parser.add_argument("--image", required=True, help="原件照片路径")
    parser.add_argument("--json", default=None, help="Grok返回的JSON文件路径(不传则从stdin读取)")
    parser.add_argument("--title", default="Document Translation", help="PDF标题")
    parser.add_argument("--output", default=None, help="输出PDF路径")
    parser.add_argument("--mode", default="combined", choices=["combined", "original", "translation"],
                        help="combined=左原右译 / original=仅原件 / translation=仅翻译")
    parser.add_argument("--translator-name", default="")
    parser.add_argument("--translator-addr", default="")
    parser.add_argument("--translator-phone", default="")
    parser.add_argument("--translator-qual", default="")
    args = parser.parse_args()

    if args.json:
        with open(args.json) as f:
            data = json.load(f)
    else:
        data = json.load(sys.stdin)

    base = args.output or os.path.splitext(args.image)[0]

    if args.mode == "original":
        generate_original(args.image, base + "_原件.pdf")
    elif args.mode == "translation":
        styles = make_styles()
        if args.translator_name:
            styles["_show_translator"] = True
            styles["_translator_name"] = args.translator_name
            styles["_translator_addr"] = args.translator_addr
            styles["_translator_phone"] = args.translator_phone
            styles["_translator_qual"] = args.translator_qual
        generate_translation(data, base + "_翻译.pdf", args.title, styles)
    else:
        generate_doc(args.image, data, base + ".pdf", args.title, bool(args.translator_name))
