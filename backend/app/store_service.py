import re
from dataclasses import dataclass, field
from datetime import timedelta

from app.demo_data import DEMO_DATE, ORDERS, POLICIES, PRODUCTS, REFUND_DAYS, RETURN_DAYS, Order, Product
from app.models import Evidence

AFTER_SALES = "售后/退换货"
LOGISTICS = "订单/物流查询"
COMPLAINT = "投诉/不满"
PRODUCT_INQUIRY = "商品咨询"
POLICY_INQUIRY = "店铺政策"
ORDER_QUESTIONS = {
    AFTER_SALES: "请从模拟订单中选择一笔，或直接输入订单号，例如 1001，我会为您判断可办理的售后。",
    LOGISTICS: "请从模拟订单中选择一笔，或直接输入订单号，例如 1002，我会为您查询物流进度。",
}
ORDER_PATTERN = r"[A-Za-z0-9][A-Za-z0-9-]{2,31}"

PRODUCT_TOPICS = {
    "价格": r"多少钱|价格|售价|贵|便宜",
    "库存": r"库存|现货|缺货|有货|能买",
    "可选颜色": r"颜色|色号|配色|什么色|白色|黑色|蓝色|绿色",
}
SPEC_TERMS = {
    "容量": r"容量|多大|多少升|多少毫升|多少ml",
    "适用": r"适合|能放|能装|装得下|笔记本|电脑|用途|通勤",
    "重量": r"重量|多重|多少克|轻不轻",
    "尺寸": r"尺寸|多大|大小|长宽",
    "材质": r"材质|什么材料|不锈钢",
    "保温": r"保温|保冷|保热",
    "清洗": r"清洗|怎么洗|洗碗机",
    "续航": r"续航|用多久|几个小时",
    "供电": r"供电|电源|插电|电压|USB",
    "连接": r"蓝牙|连接|无线|有线|2\.4",
    "充电": r"充电|接口|快充",
    "防水": r"防水|防泼|防雨",
    "降噪": r"降噪|麦克风",
    "色温": r"色温|冷光|暖光",
    "亮度": r"亮度|调光|档",
    "功率": r"功率|瓦",
    "布局": r"布局|多少键|几键",
    "轴体": r"轴体|红轴|键轴",
    "系统": r"系统|Windows|macOS|兼容",
}


@dataclass
class BusinessAnswer:
    content: str
    evidence: list[Evidence] = field(default_factory=list)
    model_context: str | None = None


def find_order_id(message: str, allow_bare: bool = False) -> str | None:
    tagged = re.search(rf"订单(?:编号|号)?[是为：:#\s]*({ORDER_PATTERN})(?![A-Za-z0-9-])", message)
    known = re.search(r"(?<![A-Za-z0-9-])(" + "|".join(ORDERS) + r")(?![A-Za-z0-9-])", message)
    bare = re.fullmatch(rf"({ORDER_PATTERN})[。！.!]?", message.strip()) if allow_bare else None
    match = tagged or known or bare
    return match[1].upper() if match and re.search(r"[0-9]", match[1]) else None


def mentioned_products(message: str) -> list[Product]:
    normalized = message.casefold()
    aliases = {
        "P101": ("背包",), "P102": ("保温杯", "水杯"), "P103": ("台灯",),
        "P104": ("耳机",), "P105": ("键盘",), "P106": ("收纳包",),
    }
    return [item for item in PRODUCTS.values() if any(
        label.casefold() in normalized for label in (item.id, item.name, *aliases[item.id])
    )]


def rule_intent(message: str, order_id: str | None) -> str:
    if re.search(r"投诉|举报|人工|律师|曝光", message):
        return COMPLAINT
    if re.search(r"物流政策|发货政策|店铺政策", message):
        return POLICY_INQUIRY
    if re.search(r"政策|运费|多久到账|质量问题|几天.{0,3}(退|换)|支持.{0,4}(退换|退货)|免邮", message):
        return AFTER_SALES if order_id else POLICY_INQUIRY
    if re.search(r"退货|退款|退换|售后|换货|能退|想退|取消|拒收|还.{0,2}退|拆封.{0,3}退", message):
        return AFTER_SALES
    if re.search(r"发货|快递|物流|签收|配送|到哪|到货|订单进度|订单状态|查.{0,4}订单", message):
        if order_id or not re.search(r"多久发货|发货时间|几天发货|从哪发货", message):
            return LOGISTICS
        return POLICY_INQUIRY
    return PRODUCT_INQUIRY


def policy_evidence(*ids: str) -> list[Evidence]:
    return [Evidence(kind="policy", id=key, title=POLICIES[key].title, detail=POLICIES[key].text) for key in ids]


def policy_answer(message: str, product: Product | None) -> BusinessAnswer:
    if re.search(r"运费|多久到账|免邮", message):
        ids = ("EC-S04",)
    elif product and re.search(r"退|换|售后", message):
        rules = ("EC-S02", "EC-S03") if product.return_rule == "sealed" else ("EC-S02",)
        evidence = product_evidence([product]) + policy_evidence(*rules)
        clauses = "\n".join(f"• {item.title}：{item.detail}" for item in evidence[1:])
        return BusinessAnswer(f"{product.name}适用以下退换规则：\n{clauses}", evidence)
    elif re.search(r"发货|取消", message):
        ids = ("EC-S01",)
    elif re.search(r"物流|延迟|催办", message):
        ids = ("EC-S05",)
    elif re.search(r"质量问题|退|换|售后", message):
        ids = ("EC-S02", "EC-S03", "EC-S04")
    else:
        ids = tuple(POLICIES)
    evidence = policy_evidence(*ids)
    return BusinessAnswer("\n".join(f"• {item.title}：{item.detail}" for item in evidence), evidence)


def order_answer(order: Order, intent: str, message: str) -> BusinessAnswer:
    product = PRODUCTS[order.product_id]
    latest = order.events[-1]
    evidence = [Evidence(kind="order", id=order.id, title=f"{product.name} · {order.status}",
                         detail=f"{latest.date} · {latest.description}")]
    lead = f"订单 {order.id}（{product.name}，{order.color}）"
    if intent == COMPLAINT:
        content = f"{lead}当前为{order.status}，最近进度：{latest.date} {latest.description}。建议从订单详情联系人工客服并提供订单号。"
    elif intent == LOGISTICS:
        content = f"{lead}当前为{order.status}。\n最近进度：{latest.date} · {latest.description}。"
        if order.carrier:
            content += f"\n承运方：{order.carrier}，快递单号：{order.tracking_no}。"
        if order.status == "物流延迟":
            content += f"\n已超过原预计送达日期 {order.expected_on}，可以在订单详情提交物流催办。"
            evidence += policy_evidence("EC-S05")
        elif order.expected_on:
            content += f"\n预计 {order.expected_on} 送达。"
        if re.search(r"轨迹|记录|明细|过程|详细", message):
            content += "\n物流记录：\n" + "\n".join(f"• {item.date} · {item.description}" for item in order.events)
        if order.status == "待发货":
            deadline = order.placed_on + timedelta(days=2)
            content += f"\n按付款后 48 小时内发货的政策，预计最迟 {deadline} 发货。"
            evidence += policy_evidence("EC-S01")
    else:
        content, ids = after_sales_answer(order, product, message)
        content = f"{lead}：{content}"
        evidence += policy_evidence(*ids)
    return BusinessAnswer(content, evidence)


def after_sales_answer(order: Order, product: Product, message: str) -> tuple[str, tuple[str, ...]]:
    if order.status == "待发货":
        return f"可以直接在订单详情取消并全额退款，取消成功后预计 {REFUND_DAYS} 个工作日原路到账。", ("EC-S01", "EC-S04")
    if order.status == "已取消":
        return f"订单已取消，退款已提交，预计 {REFUND_DAYS} 个工作日原路到账。", ("EC-S04",)
    if not order.signed_on:
        return "商品已发货，可以拒收。商品退回并验收通过后原路退款。", ("EC-S01", "EC-S04")
    if re.search(r"运费|多久到账", message):
        return POLICIES["EC-S04"].text, ("EC-S04",)
    if re.search(r"质量问题|有故障|坏了|破损", message):
        return "可以在订单详情提交质量售后，附上照片或视频。确认质量问题后，退回运费由店铺承担。", ("EC-S02", "EC-S04")
    deadline = order.signed_on + timedelta(days=RETURN_DAYS)
    if DEMO_DATE > deadline:
        return f"无理由退换已过期。订单于 {order.signed_on} 签收，申请截止日是 {deadline}。如有质量问题，可在订单详情提交凭证申请质量售后。", ("EC-S02",)
    if product.return_rule == "sealed" and (order.opened or re.search(r"我.{0,3}拆|已经拆|已拆|拆封了", message)):
        return "订单商品已拆封，依封签政策无法办理无理由退换。如有质量问题，可上传照片或视频申请质量售后。", ("EC-S03",)
    seal = "。该商品须保留完好封签" if product.return_rule == "sealed" else ""
    ids = ("EC-S02", "EC-S03", "EC-S04") if seal else ("EC-S02", "EC-S04")
    return f"可以申请无理由退换，截止日为 {deadline}{seal}。请保持商品和配件完好，在订单详情选择「申请售后」；退回运费由买家承担。", ids


def product_evidence(products: list[Product]) -> list[Evidence]:
    return [Evidence(kind="product", id=item.id, title=item.name,
                     detail=f"¥{item.price} · " + (f"库存 {item.stock} 件" if item.stock else "当前缺货"))
            for item in products]


def product_answer(products: list[Product], message: str) -> BusinessAnswer:
    if not products:
        if re.search(r"有哪些|有什么商品|推荐|目录|商品列表", message):
            names = "、".join(f"{item.name}（¥{item.price}）" for item in PRODUCTS.values())
            return BusinessAnswer(f"当前目录：{names}。选中商品后可以继续问规格、库存或售后政策。", product_evidence(list(PRODUCTS.values())))
        return BusinessAnswer("您想了解哪件商品？可以在左侧选择商品，也可以直接告诉我商品名称，例如「远山保温杯」。")
    if len(products) > 1 and re.search(r"对比|区别|比较|哪款|哪个", message):
        lines = [f"• {item.name}：¥{item.price}，" + "；".join(f"{key} {value}" for key, value in item.specs.items())
                 for item in products]
    else:
        lines = []
        for item in products:
            facts = {
                "价格": f"¥{item.price}", "库存": f"{item.stock} 件" if item.stock else "当前缺货",
                "可选颜色": "、".join(item.colors), **item.specs,
            }
            terms = {**PRODUCT_TOPICS, **SPEC_TERMS}
            requested = {key: value for key, value in facts.items() if re.search(terms.get(key, r"(?!)"), message, re.I)}
            if not requested and any(re.search(pattern, message, re.I) for pattern in SPEC_TERMS.values()):
                lines.append(f"{item.name}的商品档案没有记录您问的这项规格。已知规格："
                             + "；".join(f"{key} {value}" for key, value in item.specs.items()) + "。")
                continue
            lines.append(f"{item.name}：" + "；".join(f"{key} {value}" for key, value in (requested or facts).items()) + "。")
    return BusinessAnswer("\n".join(lines), product_evidence(products),
                          "\n".join(item.model_dump_json() for item in products))
