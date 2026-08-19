#!/usr/bin/env python3
"""
gen_all.py — Grok 翻译 + Python 排版的统一签证材料生成器

输出格式（适配 INZ 在线系统双上传位）:
  - XX_doctype_原件.pdf  → 干净的原始证件扫描件
  - XX_doctype_翻译.pdf  → 英文翻译件 + 译者声明

用法:
  .venv/bin/python gen_all.py --dir ~/签证材料/ --config config.json

config.json 示例:
{
  "country": "nz",
  "trip_type": "multiple",
  "island": "both",
  "phone": "+86 138xxxx",
  "email": "xxx@xxx.com",
  "translator_name": "Zhang San",
  "translator_addr": "Room 101, No.88 XX Road, Shanghai, China",
  "translator_phone": "+86 138xxxx",
  "translator_qual": "TEM-8 Certificate, 5 years translation experience",
  "travel_start": "2026-10-01",
  "travel_days": 8,
  "departure_city": "Shanghai"
}
"""

import os, sys, io, json, base64, urllib.request, argparse, ssl
from pathlib import Path

# Grok API 配置
GROK_API_KEY = os.environ.get("GROK_API_KEY", "")
GROK_BASE = os.environ.get("GROK_BASE_URL", "https://api.openai.com/v1")
GROK_VISION = "grok-4.3-vision"
GROK_TEXT = "grok-4.20-fast"
UA = "Mozilla/5.0 Chrome/136.0.0.0 Safari/537.36"

# keep-alive opener（避免 Cloudflare 403）
_HTTPS_HANDLER = urllib.request.HTTPSHandler(context=ssl.create_default_context())
_HTTP_OPENER = urllib.request.build_opener(_HTTPS_HANDLER)
_HTTP_OPENER.addheaders = [("Connection", "keep-alive")]

# 项目根目录
ROOT = Path(__file__).resolve().parent  # visa-material/
sys.path.insert(0, str(ROOT / "scripts"))

from grok_gen import generate_original, generate_translation, make_styles  # noqa: E402


# ──────────────────────────────────────────
# Grok API 调用
# ──────────────────────────────────────────
def call_grok_vision(image_path: str, prompt: str) -> dict:
    """发送图片给 Grok 视觉模型，返回解析后的 JSON。"""
    from PIL import Image

    img = Image.open(image_path).convert("RGB")
    img.thumbnail((1200, 900), Image.LANCZOS)
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=85)
    b64 = base64.b64encode(buf.getvalue()).decode()

    payload = {
        "model": GROK_VISION,
        "stream": False,
        "messages": [{
            "role": "user",
            "content": [
                {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{b64}"}},
                {"type": "text", "text": prompt},
            ],
        }],
        "max_tokens": 4096,
    }

    req = urllib.request.Request(
        f"{GROK_BASE}/chat/completions",
        data=json.dumps(payload).encode(),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {GROK_API_KEY}",
            "User-Agent": UA,
        },
        method="POST",
    )

    try:
        with _HTTP_OPENER.open(req, timeout=120) as resp:
            result = json.loads(resp.read())
            text = result["choices"][0]["message"]["content"]
            text = text.strip()
            if text.startswith("```"):
                text = text.split("\n", 1)[1] if "\n" in text else text[3:]
                if text.endswith("```"):
                    text = text[:-3]
            return json.loads(text)
    except urllib.error.HTTPError as e:
        body = e.read().decode() if e.fp else ""
        print(f"  ❌ Grok API error (HTTP {e.code}): {body[:200]}")
        return None
    except json.JSONDecodeError as e:
        print(f"  ❌ Grok 返回非 JSON: {e}")
        return None
    except Exception as e:
        print(f"  ❌ Grok 调用失败: {e}")
        return None


# ──────────────────────────────────────────
# 目录扫描：按文件名匹配文档类型
# ──────────────────────────────────────────
def scan_dir(input_dir: str) -> dict:
    """扫描目录，返回 {doc_type: [image_paths]}。"""
    dirpath = Path(input_dir)
    if not dirpath.is_dir():
        print(f"❌ 目录不存在: {input_dir}")
        sys.exit(1)

    files = {}

    def add(key, p):
        files.setdefault(key, []).append(str(p))

    for p in sorted(dirpath.iterdir()):
        name = p.name.lower()
        if p.is_dir():
            if "passport" in name or "护照" in name:
                for f in sorted(p.iterdir()):
                    if f.suffix.lower() in (".jpg", ".jpeg", ".png", ".heic"):
                        add("passport", f)
            elif "household" in name or "户口" in name:
                for f in sorted(p.iterdir()):
                    if f.suffix.lower() in (".jpg", ".jpeg", ".png", ".heic"):
                        add("household", f)
            elif "bank" in name or "流水" in name or "银行" in name:
                for f in sorted(p.iterdir()):
                    if f.suffix.lower() in (".jpg", ".jpeg", ".png", ".heic", ".pdf"):
                        add("bank", f)
            elif "asset" in name or "资产" in name or "property" in name or "vehicle" in name:
                for f in sorted(p.iterdir()):
                    if f.suffix.lower() in (".jpg", ".jpeg", ".png", ".heic"):
                        add("assets", f)
        elif p.suffix.lower() in (".jpg", ".jpeg", ".png", ".heic"):
            if "id_front" in name or "身份证正" in name or "id-card-front" in name:
                add("id_front", p)
            elif "id_back" in name or "身份证背" in name or "id-card-back" in name:
                add("id_back", p)
            elif "passport" in name or "护照" in name:
                add("passport", p)
            elif "employ" in name or "在职" in name or "工作" in name:
                add("employment", p)
            elif "biz" in name or "执照" in name or "营业" in name:
                add("biz_license", p)
            elif "property" in name or "房产" in name:
                add("assets", p)
            elif "vehicle" in name or "车辆" in name or "行驶" in name:
                add("assets", p)

    return files


# ──────────────────────────────────────────
# 各文档类型提示词
# ──────────────────────────────────────────
def prompt_for(doc_type: str) -> str:
    """返回文档类型对应的 Grok 提示词。"""
    prompts = {
        "id_front": """你是持证翻译,翻译中国居民身份证正面。遵循中国证件英译标准。

输出纯JSON:
{"doc_type":"id_front","fields":[{"field_en":"标准英文字段名","text_cn":"中文原文","text_en":"英文翻译"}]}

提取字段及规范:
- Name(姓名): 全大写拼音,姓在前,双字名连写(例:杨朋朋→YANG PENGPENG)
- Sex(性别): M 或 F
- Ethnicity(民族): 汉族→Han
- Date of Birth(出生日期): DD Month YYYY
- Residential Address(住址): 英文从小到大,加 P.R. China
- Citizen ID Number(公民身份号码): 保留原号

只输出JSON,不要markdown。""",

        "id_back": """你是持证翻译,翻译中国居民身份证背面。

输出纯JSON:
{"doc_type":"id_back","fields":[{"field_en":"标准英文字段名","text_cn":"中文原文","text_en":"英文翻译"}]}

提取字段:
- Issuing Authority(签发机关): 标准英文名,加 (原中文)
- Period of Validity(有效期限): 如 03.04.2019–03.04.2029

只输出JSON。""",

        "passport": """你是持证翻译,翻译中国护照信息页。

输出纯JSON:
{"doc_type":"passport","fields":[{"field_en":"标准英文字段名","text_cn":"中文原文","text_en":"英文翻译"}]}

提取字段:
- Surname(姓): 全大写拼音
- Given Names(名): 全大写拼音
- Passport Number(护照号): 保留
- Nationality(国籍): CHINESE
- Date of Birth(出生日期): DD Month YYYY
- Place of Birth(出生地): 英文,省/市
- Sex(性别): M 或 F
- Date of Issue(签发日期): DD Month YYYY
- Date of Expiry(有效期至): DD Month YYYY
- Issuing Authority(签发机关): 如 National Immigration Administration, PRC (原中文)

只输出JSON。""",

        "employment": """你是持证翻译,翻译在职证明(申请签证用)。

输出纯JSON:
{"doc_type":"employment","fields":[{"field_en":"标准英文字段名","text_cn":"中文原文","text_en":"英文翻译"}]}

提取字段:
- Employee Name(员工姓名): 全大写拼音
- Sex(性别): M 或 F
- Date of Birth(出生日期): DD Month YYYY
- Citizen ID Number(身份证号): 保留
- Employer(工作单位): 官方英文名,加 (公司中文名)
- Department(部门): 英文
- Position(职位): 标准职位英译
- Employment Start Date(入职日期): DD Month YYYY
- Monthly/Annual Salary(月薪/年薪): 保留数字+CNY
- Leave Approved(是否批准请假): Yes/No + 完整翻译批准内容
- Employer Contact(单位联系电话): 保留号码
- Date of Issue(开具日期): DD Month YYYY

只输出JSON。""",

        "household": """你是持证翻译,翻译中国居民户口本内页。

输出纯JSON:
{"doc_type":"household","fields":[{"field_en":"标准英文字段名","text_cn":"中文原文","text_en":"英文翻译"}]}

提取字段及标准:
- Name(姓名): 全大写拼音
- Head of Household(户主或与户主关系): 如本人→Self, 妻子→Wife
- Place of Birth(出生地): 英文
- Sex(性别): M 或 F
- Native Place(籍贯): 英文
- Ethnicity(民族): Han
- Date of Birth(出生日期): DD Month YYYY
- Religion(宗教信仰): 英文,无→None
- Citizen ID Number(公民身份号码): 保留
- Height(身高): 保留 cm
- Education Level(文化程度): 英译
- Marital Status(婚姻状况): 英译
- Military Service Status(兵役状况): 英译
- Employer(服务处所): 英文+ (中文)
- Occupation(职业): 英译
- Blood Type(血型): Type A/B/O/AB
- Household Type(户别): 如 Non-agricultural Family Household
- Residential Address(住址): 英文+ P.R. China

只输出JSON。""",

        "bank": """你是持证翻译,翻译银行流水/交易明细(申请签证用)。

输出纯JSON:
{"doc_type":"bank","fields":[{"field_en":"标准英文字段名","text_cn":"中文原文","text_en":"英文翻译"}]}

提取字段:
- Bank Name(开户银行): 银行标准英文名,加 (中文)
- Account Holder(账户持有人): 全大写拼音
- Account Number(账号): 保留
- Statement Period(账单周期): DD Month YYYY – DD Month YYYY
- Currency(币种): CNY
- Opening Balance(期初余额): 保留数字 CNY
- Closing Balance(期末余额): 保留数字 CNY
- Total Income(期间总收入): 保留数字 CNY
- Total Expenses(期间总支出): 保留数字 CNY
若看不清具体数字,标 unclear。

只输出JSON。""",

        "assets": """你是持证翻译,翻译资产证明文件(房产证/车辆登记证等)。

输出纯JSON,先判断文档类型:
若是房产证:doc_type=property,提取:
- Property Owner(权利人): 全大写拼音
- Certificate Number(不动产权证书号): 保留
- Property Location(坐落): 英文从小到大+ P.R. China
- Gross Floor Area(建筑面积): 保留 ㎡
- Usage(用途): 住宅→Residential
- Type of Right(权利类型): 国有建设用地使用权/房屋所有权→State-owned Construction Land Use Right / Building Ownership
- Issuing Authority(签发机关): 标准英文+ (原中文)
- Registration Date(登记日期): DD Month YYYY

若是车辆登记证:doc_type=vehicle,提取:
- Vehicle Plate Number(号牌号码): 保留
- Owner(所有人): 全大写拼音
- Vehicle Type(车辆类型): 英译
- Vehicle Identification Number(车辆识别代号): 保留
- Engine Number(发动机号码): 保留
- Registration Date(注册日期): DD Month YYYY
- Issuing Authority(签发机关): 标准英文+ (原中文)

只输出JSON。""",

        "biz_license": """你是持证翻译,翻译营业执照。

输出纯JSON:
{"doc_type":"biz_license","fields":[{"field_en":"标准英文字段名","text_cn":"中文原文","text_en":"英文翻译"}]}

提取字段:
- Unified Social Credit Code(统一社会信用代码): 保留
- Enterprise Name(企业名称): 英文+ (中文)
- Enterprise Type(类型): 如有限责任公司→Limited Liability Company
- Legal Representative(法定代表人): 全大写拼音
- Registered Capital(注册资本): 保留数字+CNY
- Date of Establishment(成立日期): DD Month YYYY
- Business Scope(经营范围): 英文概括
- Address(企业住所): 英文从小到大
- Registration Authority(登记机关): 标准英文+ (原中文)
- Date of Issue(签发日期): DD Month YYYY

只输出JSON。""",
    }
    return prompts.get(doc_type, prompts["id_front"])


# ──────────────────────────────────────────
# 行程计划生成
# ──────────────────────────────────────────
def gen_itinerary(config: dict, styles: dict, output_dir: str):
    """调用 Grok 文本模型生成旅行计划。"""
    island = config.get("island", "south")
    days = config.get("travel_days", 8)
    city = config.get("departure_city", "Shanghai")
    start = config.get("travel_start", "2026-10-01")

    prompt = f"""你是新西兰旅行规划师。为{days}天{island}岛行程生成表格(中文机场出发)。

出发城市:{city}, 日期: {start}
要求:每天一行,含Day编号,日期(MMM DD),时间,城市路线,活动景点(具体,不要泛泛),住宿(酒店名+星级),交通方式。
以香港/上海出发真实航班号(CX/MU/CZ/NZ开头)开始和结束。

输出纯JSON数组(不要markdown):
[["Day","Date","Time","City / Route","Activities & Sightseeing","Accommodation","Transport"], [...], ...]
共{days+1}行(含表头)。
只输出JSON数组。"""

    resp_text = call_grok_text(prompt)
    if not resp_text:
        return False

    try:
        itinerary = json.loads(resp_text)
    except json.JSONDecodeError:
        print("  ❌ 行程JSON解析失败")
        return False

    from reportlab.lib.pagesizes import landscape
    from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer

    doc = SimpleDocTemplate(
        os.path.join(output_dir, "06_travel_itinerary_旅行计划.pdf"),
        pagesize=landscape(A4), leftMargin=10 * mm, rightMargin=10 * mm,
        topMargin=12 * mm, bottomMargin=12 * mm,
    )
    story = [Paragraph("Travel Itinerary — New Zealand", styles["section"])]
    story.append(Spacer(1, 3 * mm))

    col_w = [10 * mm, 18 * mm, 12 * mm, 38 * mm, 105 * mm, 48 * mm, 30 * mm]
    table = Table(itinerary, colWidths=col_w, repeatRows=1)
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1A3A5C")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, -1), "CN"),
        ("FONTSIZE", (0, 0), (-1, 0), 7.5),
        ("FONTSIZE", (0, 1), (-1, -1), 7),
        ("ALIGN", (0, 0), (2, -1), "CENTER"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CCCCCC")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F5F7FA")]),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]))
    story.append(table)
    doc.build(story)
    print(f"  [OK] 06_travel_itinerary_旅行计划.pdf")
    return True


def call_grok_text(prompt: str) -> str:
    """调用 Grok 文本模型。"""
    payload = {
        "model": GROK_TEXT,
        "stream": False,
        "messages": [{"role": "user", "content": prompt}],
        "max_tokens": 4096,
    }
    req = urllib.request.Request(
        f"{GROK_BASE}/chat/completions",
        data=json.dumps(payload).encode(),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {GROK_API_KEY}",
            "User-Agent": UA,
        },
        method="POST",
    )
    try:
        with _HTTP_OPENER.open(req, timeout=120) as resp:
            result = json.loads(resp.read())
            text = result["choices"][0]["message"]["content"].strip()
            if text.startswith("```"):
                text = text.split("\n", 1)[1] if "\n" in text else text[3:]
                if text.endswith("```"):
                    text = text[:-3]
            return text
    except Exception as e:
        print(f"  ❌ Grok text error: {e}")
        return None


# ──────────────────────────────────────────
# 多页合并（原件和翻译分别合并）
# ──────────────────────────────────────────
def _merge_split_files(orig_files: dict, trans_files: dict, output_dir: str):
    """对多页文档，原件和翻译各自合并为一个 PDF。"""
    import fitz

    for doc_type in orig_files:
        o_paths = orig_files[doc_type]
        t_paths = trans_files.get(doc_type, [])

        if len(o_paths) <= 1 and len(t_paths) <= 1:
            continue

        # 合并原件
        if len(o_paths) > 1:
            merged = fitz.open()
            for p in o_paths:
                with fitz.open(p) as d:
                    merged.insert_pdf(d)
            merged.save(o_paths[0])
            merged.close()
            for p in o_paths[1:]:
                os.remove(p)
            print(f"  📎 合并原件 {doc_type}: {len(o_paths)}页")

        # 合并翻译
        if len(t_paths) > 1:
            merged = fitz.open()
            for p in t_paths:
                with fitz.open(p) as d:
                    merged.insert_pdf(d)
            merged.save(t_paths[0])
            merged.close()
            for p in t_paths[1:]:
                os.remove(p)
            print(f"  📎 合并翻译 {doc_type}: {len(t_paths)}页")


# ──────────────────────────────────────────
# 主流程
# ──────────────────────────────────────────
def main():
    parser = argparse.ArgumentParser(description="Grok 翻译 + Python 排版 签证材料生成器")
    parser.add_argument("--dir", required=True, help="材料文件夹路径")
    parser.add_argument("--config", default=None, help="JSON配置文件")
    parser.add_argument("--output", default=None, help="输出目录(默认 材料文件夹/output)")
    parser.add_argument("--no-travel", action="store_true", help="不生成旅行计划")
    args = parser.parse_args()

    if not GROK_API_KEY:
        print("❌ 请设置环境变量 GROK_API_KEY")
        sys.exit(1)

    input_dir = Path(args.dir)
    output_dir = args.output or str(input_dir / "output")
    os.makedirs(output_dir, exist_ok=True)

    # 加载配置
    config = {}
    if args.config and os.path.isfile(args.config):
        with open(args.config) as f:
            config = json.load(f)

    # 扫描目录
    print(f"\n📂 扫描目录: {input_dir}")
    docs = scan_dir(str(input_dir))
    if not docs:
        print("❌ 未找到任何材料文件")
        print("   文件命名提示: id_front.jpg, passport.jpg, employment.jpg 等")
        sys.exit(1)

    for k, v in docs.items():
        print(f"   {k}: {len(v)} 个文件")
    print()

    # 加载样式 + 注入译者信息
    styles = make_styles()
    if config.get("translator_name"):
        styles["_show_translator"] = True
        styles["_translator_name"] = config["translator_name"]
        styles["_translator_addr"] = config.get("translator_addr", "")
        styles["_translator_phone"] = config.get("translator_phone", config.get("phone", ""))
        styles["_translator_qual"] = config.get("translator_qual", "")
        print(f"  译者: {config['translator_name']} ({config.get('translator_qual', 'N/A')})")
    else:
        styles["_show_translator"] = False
        print("  ⚠️ 未配置译者信息（翻译件将不含完整译者声明）")

    # ── 文档类型 → (编号前缀, 英文标题) ──
    doc_map = {
        "passport":    ("01_passport_护照", "Passport"),
        "id_front":    ("02_national_id_front_身份证", "National ID Card — Front"),
        "id_back":     ("02_national_id_back_身份证", "National ID Card — Back"),
        "employment":  ("03_employment_verification_在职证明", "Employment Verification"),
        "household":   ("04_household_register_户口本", "Household Register"),
        "bank":        ("05_bank_statements_银行流水", "Bank Statement"),
        "assets":      ("10_proof_of_assets_资产证明", "Proof of Assets"),
        "biz_license": ("11_business_license_营业执照", "Business License"),
    }

    doc_order = ["passport", "id_front", "id_back", "employment",
                 "biz_license", "household", "bank", "assets"]

    orig_files = {}   # {doc_type: [path]}
    trans_files = {}  # {doc_type: [path]}

    for doc_type in doc_order:
        if doc_type not in docs:
            continue

        images = docs[doc_type]
        prompt = prompt_for(doc_type)
        prefix, title = doc_map.get(doc_type, (f"doc_{doc_type}", doc_type))

        for idx, img_path in enumerate(images):
            print(f"🔍 Grok OCR: {doc_type} ({os.path.basename(img_path)})")
            data = call_grok_vision(img_path, prompt)

            if not data or "fields" not in data:
                print(f"  ⚠️ 跳过 (OCR失败)")
                continue

            # 打印提取结果
            for f in data.get("fields", [])[:5]:
                print(f"   {f['field_en']}: {f['text_en'][:50]}")
            if len(data.get("fields", [])) > 5:
                print(f"   ... (+{len(data['fields'])-5} fields)")

            # 多页时加序号
            suffix = f"_p{idx+1}" if len(images) > 1 else ""
            orig_path = os.path.join(output_dir, f"{prefix}{suffix}_原件.pdf")
            trans_path = os.path.join(output_dir, f"{prefix}{suffix}_翻译.pdf")

            # 生成原件扫描件
            generate_original(img_path, orig_path)
            # 生成翻译件
            generate_translation(data, trans_path, title, styles)

            orig_files.setdefault(doc_type, []).append(orig_path)
            trans_files.setdefault(doc_type, []).append(trans_path)

    # 多页文档合并（护照、户口本等）
    _merge_split_files(orig_files, trans_files, output_dir)

    # 生成旅行计划
    if not args.no_travel and config.get("travel_days"):
        print(f"\n✈️  生成旅行计划...")
        gen_itinerary(config, styles, output_dir)

    # 汇总输出
    print(f"\n✅ 完成! 输出目录: {output_dir}")
    for f in sorted(os.listdir(output_dir)):
        if f.endswith(".pdf"):
            size_kb = os.path.getsize(os.path.join(output_dir, f)) / 1024
            print(f"   {f} ({size_kb:.1f} KB)")


if __name__ == "__main__":
    # 允许直接 import 而不执行 main
    main()
