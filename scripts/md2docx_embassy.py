#!/usr/bin/env python3
"""
md2docx_embassy.py — 驻华使馆版在职证明（中英对照）→ docx

用法:
    python md2docx_embassy.py

输出:
    /Users/zaoan/Documents/新新新新新/在职证明_驻华使馆最新版本.docx
    /Users/zaoan/Documents/新新新新新/在职证明_驻华使馆_英文版最新版本.docx

修改数据: 改 DATA 字典即可，中英两份同步生成。
"""

import os
from docx import Document
from docx.shared import Pt, Cm
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn

EAST = '宋体'
LATIN = 'Times New Roman'
OUT_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# ==================== 数据（以英文版为准） ====================
DATA = {
    'name': 'zs',                                # 姓名
    'passport': 'EN3987786',                     # 护照号
    'dob_zh': '1998年10月19日',
    'dob_en': '19 October 1998',
    'since_zh': '2025年6月12日',
    'since_en': '12 June 2025',
    'position_zh': '测试工程师',
    'position_en': 'Test Engineer',
    'salary_zh': '10000元（税前）',
    'salary_en': 'CNY 10,000',
    'leave_zh': '2026年9月25日至2026年10月6日',
    'leave_en': '25 September 2026 to 6 October 2026',
    'company_zh': '示例科技有限公司',
    'company_en': 'Example Technology Co., Ltd.',
    'address_zh': '北京市海淀区示例路1号',
    'address_en': 'No. 1 Example Road, Haidian District, Beijing, P.R. China',
    'tel_zh': '010- 12345678',
    'tel_en': '+86-10-12345678',
    'date_zh': '2026年8月17日',
    'date_en': '17 August 2026',
}


def set_font(run, size=12, bold=False):
    run.font.name = LATIN
    run.font.size = Pt(size)
    run.font.bold = bold
    run._element.rPr.rFonts.set(qn('w:eastAsia'), EAST)


def para(doc, text, size=12, bold=False, align=None, after=8):
    p = doc.add_paragraph()
    if align is not None:
        p.alignment = align
    p.paragraph_format.space_after = Pt(after)
    r = p.add_run(text)
    set_font(r, size, bold)
    return p


def setup_a4(doc):
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Cm(21.0), Cm(29.7)
    sec.left_margin = sec.right_margin = Cm(2.5)
    sec.top_margin = sec.bottom_margin = Cm(2.5)


def build_zh(doc):
    setup_a4(doc)
    d = DATA
    para(doc, '在 职 证 明', 16, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, after=16)
    para(doc, '新西兰驻中国大使馆/总领事馆签证处：', after=10)
    para(doc,
         f'兹证明 {d["name"]}（护照：{d["passport"]}，出生日期{d["dob_zh"]}），'
         f'自{d["since_zh"]}迄今在我公司工作，现任职务{d["position_zh"]}，'
         f'月薪为{d["salary_zh"]}，我公司同意其自{d["leave_zh"]}前往新西兰旅游出行，'
         f'所有旅行费用，包括机票、交通、住宿、医疗保险，将由其本人承担。')
    para(doc,
         '我公司保证该员工此次旅行期间遵守新西兰当地法律法规，旅行结束后将回到'
         '本公司继续任职，保留其原有岗位。', after=16)
    para(doc, f'单位名称：{d["company_zh"]}')
    para(doc, f'单位地址：{d["address_zh"]}')
    para(doc, f'联系电话：{d["tel_zh"]}')
    para(doc, f'日期　　：{d["date_zh"]}')


def build_en(doc):
    setup_a4(doc)
    d = DATA
    para(doc, 'EMPLOYMENT CERTIFICATE', 16, bold=True,
         align=WD_ALIGN_PARAGRAPH.CENTER, after=16)
    para(doc, 'To: Visa Section, Embassy/Consulate-General of New Zealand in China',
         after=10)
    para(doc,
         f'This is to certify that {d["name"]} (Passport No.: {d["passport"]}, '
         f'Date of Birth: {d["dob_en"]}) has been employed by our company since '
         f'{d["since_en"]} and currently holds the position of {d["position_en"]}, '
         f'with a gross monthly salary of {d["salary_en"]}.')
    para(doc,
         f'Our company approves his leave from {d["leave_en"]} for a holiday in '
         f'New Zealand. All expenses related to his trip, including airfare, '
         f'transportation, accommodation, and travel medical insurance, will be '
         f'borne by him personally.')
    para(doc,
         'We confirm that he will comply with all applicable laws and regulations '
         'of New Zealand during his stay. Upon completion of his trip, he will '
         'return to China and resume his duties with our company. His position '
         'will be retained during his absence.', after=16)
    para(doc, f'Company Name: {d["company_en"]}')
    para(doc, f'Company Address: {d["address_en"]}')
    para(doc, f'Telephone: {d["tel_en"]}')
    para(doc, f'Date: {d["date_en"]}')


def main():
    for fname, fn in [('在职证明_驻华使馆最新版本.docx', build_zh),
                      ('在职证明_驻华使馆_英文版最新版本.docx', build_en)]:
        doc = Document()
        fn(doc)
        out = os.path.join(OUT_DIR, fname)
        doc.save(out)
        print(f'OK: {out}')


if __name__ == '__main__':
    main()
