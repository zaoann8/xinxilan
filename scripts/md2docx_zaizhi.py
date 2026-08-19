#!/usr/bin/env python3
"""
md2docx_zaizhi.py — 在职证明模板 (zaizhi.md) → 可编辑 docx（男版：英文 + 中文）

用法:
    python md2docx_zaizhi.py

输出:
    /Users/zaoan/Documents/新新新新新/在职证明_男_英文版.docx
    /Users/zaoan/Documents/新新新新新/在职证明_男_中文版.docx
"""

import os
from docx import Document
from docx.shared import Pt, Cm
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn

EAST = '宋体'            # 中文字体
LATIN = 'Times New Roman'  # 西文字体
# zaizhi.md 所在目录（新新新新新/，与源模板 docx 放一起）
OUT_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def set_font(run, size=11, bold=False):
    run.font.name = LATIN
    run.font.size = Pt(size)
    run.font.bold = bold
    run._element.rPr.rFonts.set(qn('w:eastAsia'), EAST)


def para(doc, text, size=11, bold=False, align=None, after=6, before=0):
    p = doc.add_paragraph()
    if align is not None:
        p.alignment = align
    p.paragraph_format.space_after = Pt(after)
    p.paragraph_format.space_before = Pt(before)
    r = p.add_run(text)
    set_font(r, size, bold)
    return p


def setup_a4(doc):
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Cm(21.0), Cm(29.7)
    sec.left_margin = sec.right_margin = Cm(2.5)
    sec.top_margin = sec.bottom_margin = Cm(2.5)


def add_kv_table(doc, rows, col_widths_cm=(5.0, 10.8)):
    """纵向键值表：rows = [(label, value), ...]"""
    t = doc.add_table(rows=len(rows), cols=2)
    t.style = 'Table Grid'
    for i, (label, value) in enumerate(rows):
        c0, c1 = t.cell(i, 0), t.cell(i, 1)
        set_font(c0.paragraphs[0].add_run(label), 10, bold=True)
        set_font(c1.paragraphs[0].add_run(value), 10)
        c0.width = Cm(col_widths_cm[0])
        c1.width = Cm(col_widths_cm[1])
    return t


def build_en(doc):
    setup_a4(doc)
    para(doc, '[COMPANY LETTERHEAD]', 11, align=WD_ALIGN_PARAGRAPH.CENTER, after=18)
    para(doc, 'Employment Verification Letter', 16, bold=True,
         align=WD_ALIGN_PARAGRAPH.CENTER, after=18)
    para(doc, 'Date: [DD Month YYYY]')
    para(doc, 'To: Immigration New Zealand', after=10)
    para(doc, 'Dear Sir or Madam,', after=10)
    para(doc,
         'This letter is to certify that Mr. [FULL NAME AS IN PASSPORT] has '
         'been a full-time employee of our company since June 2025, with '
         'over one year of continuous employment to date.')
    para(doc, "The employee's details are as follows:", after=8)
    add_kv_table(doc, [
        ('Name', '[FULL NAME AS IN PASSPORT]'),
        ('Passport Number', '[PASSPORT NUMBER]'),
        ('Sex', 'Male'),
        ('Date of Birth', '[DD Month YYYY]'),
        ('Position', '[JOB TITLE]'),
        ('Gross Monthly Salary', 'CNY [AMOUNT] (before tax)'),
    ])
    para(doc, '', after=6)
    para(doc,
         'We have approved his annual leave from 25 September 2026 to '
         '7 October 2026 to travel to New Zealand for tourism purposes. All '
         'costs associated with this trip, including international airfares, '
         'accommodation, local transport and travel insurance, will be borne '
         'by him personally.')
    para(doc,
         'We confirm that he is expected to return to China upon completion '
         'of the trip and resume his duties with our company on 8 October '
         '2026.', after=14)
    para(doc, 'Yours faithfully,', after=14)
    para(doc, '[手写中文签名]')
    para(doc, '[拼音姓名]（机打，如 ZHANG SAN）')
    para(doc, '[联系人职位]')
    para(doc, '[公司全称]', after=10)
    para(doc, '联系电话：    [公司电话]')
    para(doc, '电子邮箱：    [公司邮箱]')
    para(doc, '公司地址：    [公司详细地址]', after=24)
    para(doc, '[公司公章]', align=WD_ALIGN_PARAGRAPH.RIGHT)


def build_zh(doc):
    setup_a4(doc)
    para(doc, '[公司全称]（此处需要加公司的正规抬头纸）', 11,
         align=WD_ALIGN_PARAGRAPH.CENTER, after=18)
    para(doc, '在 职 证 明', 16, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, after=18)
    para(doc, '日期：[YYYY 年 MM 月 DD 日]')
    para(doc, '致：新西兰移民局', after=10)
    para(doc,
         '兹证明 [中文姓名] 先生自 2025 年 6 月起为我公司全职员工，至今'
         '已连续工作一年多。')
    para(doc, '具体信息如下：', after=8)
    add_kv_table(doc, [
        ('姓名', '[中文姓名]（护照英文拼写：[护照英文拼写]）'),
        ('护照号码', '[EXXXXXXXX]'),
        ('性别', '男'),
        ('出生日期', '[YYYY 年 MM 月 DD 日]'),
        ('职位', '[职位名称]'),
        ('税前月薪', '人民币 [金额] 元'),
    ])
    para(doc, '', after=6)
    para(doc,
         '我公司已批准其于 2026 年 9 月 25 日至 2026 年 10 月 7 日期间年假，'
         '前往新西兰旅游。其旅行期间所有费用（含国际机票、住宿、当地交通及'
         '旅行保险）均由本人承担。')
    para(doc,
         '我公司确认其将于行程结束后返回中国，并于 2026 年 10 月 8 日返岗。',
         after=14)
    para(doc, '此致', after=14)
    para(doc, '[手写中文签名]（负责人/领导签字，不能是本人，手写）')
    para(doc, '[拼音姓名]（机打，如 ZHANG SAN）')
    para(doc, '[联系人职位]（如 人力资源经理）')
    para(doc, '[公司全称]', after=10)
    para(doc, '联系电话：    [公司电话]')
    para(doc, '电子邮箱：    [公司邮箱]')
    para(doc, '公司地址：    [公司详细地址]', after=24)
    para(doc, '[公司公章]', align=WD_ALIGN_PARAGRAPH.RIGHT)


def main():
    doc_en = Document()
    build_en(doc_en)
    en_path = os.path.join(OUT_DIR, '在职证明_男_英文版.docx')
    doc_en.save(en_path)
    print(f'OK: {en_path}')

    doc_zh = Document()
    build_zh(doc_zh)
    zh_path = os.path.join(OUT_DIR, '在职证明_男_中文版.docx')
    doc_zh.save(zh_path)
    print(f'OK: {zh_path}')


if __name__ == '__main__':
    main()
