#!/usr/bin/env python3
"""
md2docx_hetong.py — 住房合同.md → 整理版 docx

用法:
    python md2docx_hetong.py

输出:
    /Users/zaoan/Documents/新新新新新/住房合同_整理版.docx
"""

import os
from docx import Document
from docx.shared import Pt, Cm
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_COLOR_INDEX
from docx.oxml.ns import qn

EAST = '宋体'
HEI = '黑体'
LATIN = 'Times New Roman'
OUT_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def set_font(run, size=12, bold=False, east=EAST):
    run.font.name = LATIN
    run.font.size = Pt(size)
    run.font.bold = bold
    run._element.rPr.rFonts.set(qn('w:eastAsia'), east)


def para(doc, text='', size=12, bold=False, align=None, after=6, before=0,
         indent=False, east=EAST):
    p = doc.add_paragraph()
    if align is not None:
        p.alignment = align
    p.paragraph_format.space_after = Pt(after)
    p.paragraph_format.space_before = Pt(before)
    if indent:
        p.paragraph_format.first_line_indent = Pt(size * 2)
    r = p.add_run(text)
    set_font(r, size, bold, east)
    return p


def highlight_para(doc, text, size=12, after=6):
    """黄色高亮段：原文无法解读、需用户核对处"""
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(after)
    r = p.add_run(text)
    set_font(r, size)
    r.font.highlight_color = WD_COLOR_INDEX.YELLOW
    return p


def blank(doc, n=8, size=12):
    """待填空白下划线"""
    p = doc.add_paragraph()
    r = p.add_run('＿' * n)
    set_font(r, size)
    r.font.underline = True
    return p


def setup_a4(doc):
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Cm(21.0), Cm(29.7)
    sec.left_margin = sec.right_margin = Cm(2.5)
    sec.top_margin = sec.bottom_margin = Cm(2.5)


def main():
    doc = Document()
    setup_a4(doc)

    # 标题
    para(doc, '北京市房屋租赁合同', 18, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER,
         after=14, east=HEI)

    # 双方信息
    para(doc, '出租方（甲方）：何淑清　　电话：13800000000')
    para(doc, '承租方（乙方）：www　　电话：111111111111　　身份证号：123123123123',
         after=12)

    para(doc, '依据《中华人民共和国合同法》及有关法律、法规的规定，甲乙双方在平等、自愿的'
              '基础上，就房屋租赁的有关事宜达成协议如下：', after=10)

    # 第一条
    para(doc, '第一条　房屋基本情况', bold=True)
    para(doc, '房屋坐落于北京市朝阳区，出租给乙方。', indent=True)
    para(doc, '租赁用途：民宅非商用。', indent=True)
    para(doc, '最多居住人数：2人。', indent=True, after=10)

    # 第二条
    para(doc, '第二条　租赁期限', bold=True)
    para(doc, '1. 房屋租赁期自2026年5月2日至2027年5月1日止。', indent=True)
    para(doc, '2. 租赁期满，甲方有权收回该房屋。乙方有意继续承租的，应提前30天向甲方提出'
              '书面续租要求，征得同意后，甲乙双方应重新签署房屋租赁/变更合同；如乙方不续租'
              '的，应提前30天告知甲方，并打扫好房屋卫生，结清杂费退出房屋。', indent=True)
    para(doc, '3. 办理房屋交接手续时乙方不得在房屋中存放物品，甲方对未经同意的留置物品有权'
              '按丢弃物处理，不承担任何责任。', indent=True, after=10)

    # 第三条
    para(doc, '第三条　租金及押金', bold=True)
    para(doc, '1. 租金每月人民币贰仟壹佰元整（¥2100）。', indent=True)
    para(doc, '2. 押金：租金押金人民币贰仟壹佰元整（¥2100），钥匙押金人民币壹佰元整'
              '（¥100），合计人民币贰仟贰佰元整（¥2200）。', indent=True)
    para(doc, '3. 租金按（月/季/半年/年）支付，各期租金支付日：', indent=True)
    blank(doc)
    para(doc, '4. 租金支付方式：现金/银行卡/支付宝/微信。', indent=True)
    para(doc, '5. 收款银行名称：建设银行；开户人：何淑清；银行账号：6222 0000 0000 '
              '0000 000。', indent=True)
    para(doc, '6. 租赁期间的水费＿＿＿＿元每月，电费按电表1.50元/度，收视费＿＿＿＿，'
              '上网费＿＿＿＿，卫生费＿＿＿＿，灭火器＿＿＿＿，取暖费2000元每年等由乙方支付，'
              '甲乙双方另有约定的除外。', indent=True, after=10)
    highlight_para(doc, '【待核对】原文第三条中夹注："2026.4.4收定金300元王2026.4.2"'
                        '——含义不清，请确认定金金额、收款日期及收款人。')

    # 第四条
    para(doc, '第四条　甲方义务', bold=True)
    para(doc, '1. 保证出租房屋的上下主管道、供水、供电等设施能正常使用；水表、电表、燃气表、'
              '燃气入户管道、改变主体结构、改暖气及管道、防水等为甲方负责维修。', indent=True)
    para(doc, '2. 因国家拆迁等不可抗力因素导致本合同无法继续履行，甲方应退还所收剩余租金'
              '（按天），本合同自行解除，乙方应无条件搬出。如果甲方更换承包人，甲方应提前30天'
              '通知乙方，乙方因此要退租的，甲方应退还所收多余租金（按天）。', indent=True,
         after=10)

    # 第五条
    para(doc, '第五条　乙方义务', bold=True)
    para(doc, '1. 租赁期内乙方不得改变房屋用途，不得转租、转借等；如违反上述约定，按违约'
              '处理，承担违约责任。', indent=True)
    para(doc, '2. 不得改变房屋结构，如装修装饰须经过甲方同意。爱护房屋内的装饰、家具、电器'
              '等物品，包括门窗玻璃、水龙头、马桶、水管、闸门、沐浴设施、喷头、门锁、电视、'
              '冰箱、洗衣机、热水器、抽油烟机、换气扇、上下水管道疏通等；如因使用不当或人多'
              '原因造成损坏，乙方进行修复，并承担因修复发生的费用，否则照价赔偿。', indent=True)
    para(doc, '3. 不得在承租的房屋内进行违法活动或者储存违法物品、危险物品，不得打架斗殴；'
              '如因此造成一切问题及经济损失由乙方承担，合同解除，押金租金一律不退，三日内'
              '搬出房屋。', indent=True)
    para(doc, '4. 乙方入住时，应做好防火、防盗、防触电、防漏水和阳台或窗台摆放花盆的安全。'
              '乙方在租赁期间内的人身和财产安全由乙方自行负责。乙方在租赁期内为该房屋的实际'
              '管理人，该房屋内发生的所有安全事故都由乙方来承担，与甲方无关，包括但不限于高空'
              '坠物、水电使用不当造成的伤害、因不慎或者使用不当而引起的火灾、触电、毒气灾害，'
              '乙方及同住人员的人身伤亡或事故，甲方都不承担任何责任。', indent=True)
    para(doc, '5. 在合同期内，乙方提前退租的，甲方有权对其押金、租金一律不退还。', indent=True)
    para(doc, '6. 租金按时交纳，如特殊情况可延续1至2天，否则每延迟一天，须多缴纳每天100元'
              '滞纳金。', indent=True)
    para(doc, '7. 租赁期内不得在屋内饲养宠物，如有发现合同解除，押金不退，3天内搬出房屋。',
         indent=True)
    para(doc, '8. 因乙方保管不当或不合理使用，导致房屋及附属物品、设施、设备发生故障或损坏，'
              '乙方应负责维修或承担赔偿责任。', indent=True)
    para(doc, '9. 在签订合同30天内，请检查室内物品设施正常使用，设施出现非人为原因导致无法'
              '正常使用的，免费提供维修；超过30天后，房间内的物品及设施出现损坏，不再提供'
              '免费维修。', indent=True)
    para(doc, '10. 合同期满前15天内，甲方有权带人看房，乙方应积极配合。', indent=True, after=10)

    # 第六条
    para(doc, '第六条　合同争议的解决办法', bold=True)
    para(doc, '本合同项下发生的争议，由双方当事人协商解决；协商不成的，依法向有管辖权的人民'
              '法院起诉，或按照仲裁条款或仲裁协议申请仲裁。', indent=True, after=10)

    # 第七条
    para(doc, '第七条　其他约定事项', bold=True)
    para(doc, '1. 电动自行车只能在室外小院内充电，不可以在楼内任何地方充电。电动自行车或者'
              '其充电电池禁止入楼。使用室外小院里公共电源充电，须缴费，费用可协商。未缴费使用'
              '公共电源充电后果自负。', indent=True)
    para(doc, '2. 使用电热水器洗澡时，必须先将电源拔掉再使用，防止触电。不要同时使用多个'
              '大功率电器。', indent=True)
    para(doc, '3. 甲方不提供燃气/煤气，不可以私自搭接屋内已有的燃气管线。禁止群居，禁止'
              '易燃易爆品、危险品存放，禁止商业用途，爱惜公共设施，保持邻里和谐，楼道内禁止'
              '存放个人物品。', indent=True, after=10)

    # 生效条款
    para(doc, '本合同经双方签字后生效。本合同（及附件）一式2份，其中甲方执1份，乙方执1份。')
    para(doc, '本合同生效后，双方对合同内容的变更或补充应采取书面形式，作为本合同的附件。'
              '附件与本合同具有同等的法律效力。', after=16)

    # 签字区
    para(doc, '出租人（甲方）签章：＿＿＿＿＿＿＿＿（何淑清）')
    para(doc, '承租人（乙方）签章：＿＿＿＿＿＿＿＿（www）')
    para(doc, '2026年4月20日　　　　　　2026年4月20日', after=20)

    # 室内附属设施
    para(doc, '室内附属设施清单', bold=True)
    para(doc, '冰箱、路由器、空调×1、空调遥控器×1、电热水器×1、抽油烟机×1、双人床、床垫、'
              '书桌、衣柜×2（第2个衣柜一个合页损坏）、橱柜×1【原文"五轮将T"无法辨认，请核对】、'
              '窗户、纱窗、钥匙、大门禁卡＋1、进屋钥匙＋1。')
    para(doc, '备注：一侧门下边裂缝。', after=20)

    # 重要提示
    para(doc, '重要提示', bold=True)
    para(doc, '一、消防器材共叁件：多功能灭火器1、灭火毯1、自救呼吸器1。三件消防器材无紧急'
              '情况不得打开。', indent=True)
    para(doc, '二、淋浴前拔掉电热水器插头，要彻底断电再淋浴。', indent=True)
    para(doc, '以上两项本人已知晓，签名：＿＿＿＿＿＿　　日期：＿＿＿＿＿＿', before=8)

    out = os.path.join(OUT_DIR, '住房合同_整理版.docx')
    doc.save(out)
    print(f'OK: {out}')


if __name__ == '__main__':
    main()
