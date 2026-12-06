from datetime import date
from typing import Literal

from pydantic import BaseModel


class Product(BaseModel):
    id: str
    name: str
    category: str
    price: int
    stock: int
    colors: list[str]
    specs: dict[str, str]
    return_rule: Literal["standard", "sealed"] = "standard"


class TrackingEvent(BaseModel):
    date: date
    description: str


class Order(BaseModel):
    id: str
    product_id: str
    color: str
    status: Literal["待发货", "运输中", "物流延迟", "已签收", "已取消"]
    placed_on: date
    events: list[TrackingEvent]
    carrier: str | None = None
    tracking_no: str | None = None
    expected_on: date | None = None
    signed_on: date | None = None
    opened: bool = False


class Policy(BaseModel):
    id: str
    title: str
    text: str


# Use a fixed date so learners see the same eligibility decisions every time.
DEMO_DATE = date(2026, 12, 5)
RETURN_DAYS = 7
REFUND_DAYS = 3

PRODUCTS = {product.id: product for product in [
    Product(id="P101", name="轻行通勤背包", category="箱包", price=199, stock=36,
            colors=["雾蓝", "岩灰"], specs={"容量": "18 L", "重量": "560 g", "尺寸": "43 × 29 × 14 cm",
            "材质": "防泼水尼龙", "适用": "可放 15.6 英寸笔记本，适合日常通勤和短途出行"}),
    Product(id="P102", name="远山保温杯", category="杯壶", price=89, stock=52,
            colors=["奶白", "松绿"], specs={"容量": "500 mL", "重量": "285 g", "材质": "316 不锈钢内胆",
            "保温": "室温 20°C、95°C 注水条件下，6 小时后约 60°C", "清洗": "建议手洗，杯盖可拆洗"}),
    Product(id="P103", name="夜航护眼台灯", category="照明", price=159, stock=18,
            colors=["暖白"], specs={"功率": "8 W", "色温": "3000 / 4000 / 5000 K 三档", "亮度": "五档调光",
            "供电": "USB-C 5 V / 2 A，附电源线", "适用": "阅读、书桌学习和办公"}),
    Product(id="P104", name="微风无线耳机", category="数码", price=249, stock=23, return_rule="sealed",
            colors=["曜黑", "云白"], specs={"连接": "蓝牙 5.3", "续航": "单次约 7 小时，搭配充电盒约 28 小时",
            "防水": "耳机 IPX4 防泼溅", "降噪": "双麦克风通话降噪", "充电": "USB-C"}),
    Product(id="P105", name="松屿机械键盘", category="数码", price=329, stock=0,
            colors=["米灰", "深蓝"], specs={"布局": "87 键", "轴体": "红轴，支持热插拔",
            "连接": "有线 USB-C / 蓝牙 / 2.4 GHz", "系统": "Windows、macOS"}),
    Product(id="P106", name="云朵旅行收纳包", category="箱包", price=49, stock=44,
            colors=["浅杏", "雾粉"], specs={"尺寸": "24 × 16 × 8 cm", "重量": "120 g",
            "材质": "聚酯纤维", "适用": "收纳充电器、洗漱用品和旅行小件"}),
]}

POLICIES = {policy.id: policy for policy in [
    Policy(id="EC-S01", title="发货与取消", text="付款后 48 小时内发货。待发货订单可在订单详情取消并全额退款；发货后可拒收，商品退回并验收后退款。"),
    Policy(id="EC-S02", title="七天无理由退换", text=f"签收后 {RETURN_DAYS} 天内（含第 {RETURN_DAYS} 天），商品完好、配件齐全时，可以在订单详情申请退换。逾期不受理无理由退换，质量问题可提交凭证走质量售后。"),
    Policy(id="EC-S03", title="特殊商品封签", text="微风无线耳机签收后仅支持封签完好时申请无理由退换；已拆封的质量问题可提交照片或视频走质量售后。"),
    Policy(id="EC-S04", title="运费与退款", text=f"无理由退换的退回运费由买家承担；确认商品质量问题后由店铺承担。取消成功或退货验收通过后，原路退款预计 {REFUND_DAYS} 个工作日到账。"),
    Policy(id="EC-S05", title="物流异常", text="超过预计送达时间仍未签收，可在订单详情提交物流催办。连续 48 小时无物流更新，可联系人工协助核实。"),
]}


def event(day: str, description: str) -> TrackingEvent:
    return TrackingEvent(date=date.fromisoformat(day), description=description)


def demo_order(order_id: str, product_id: str, color: str, status: str, placed: str,
               events: list[TrackingEvent], expected: str | None = None,
               signed: str | None = None, opened: bool = False) -> Order:
    in_logistics = status in {"运输中", "物流延迟", "已签收"}
    return Order(
        id=order_id, product_id=product_id, color=color, status=status,
        placed_on=date.fromisoformat(placed), events=events,
        carrier="顺丰速运" if in_logistics else None,
        tracking_no=f"SF0123400{order_id}" if in_logistics else None,
        expected_on=date.fromisoformat(expected) if expected else None,
        signed_on=date.fromisoformat(signed) if signed else None, opened=opened,
    )


ORDERS = {order.id: order for order in [
    demo_order("1001", "P101", "雾蓝", "已签收", "2026-11-29", [
        event("2026-11-30", "上海仓已交接快递"), event("2026-12-02", "杭州西湖区已签收"),
    ], signed="2026-12-02"),
    demo_order("1002", "P102", "奶白", "运输中", "2026-12-03", [
        event("2026-12-04", "上海仓已发货"), event("2026-12-05", "已到达南京转运中心"),
    ], expected="2026-12-06"),
    demo_order("1003", "P103", "暖白", "物流延迟", "2026-11-30", [
        event("2026-12-01", "上海仓已发货"), event("2026-12-03", "武汉转运中心积压，等待分拣"),
    ], expected="2026-12-04"),
    demo_order("1004", "P104", "曜黑", "已签收", "2026-11-30", [
        event("2026-12-01", "上海仓已发货"), event("2026-12-02", "苏州工业园区已签收"),
    ], signed="2026-12-02", opened=True),
    demo_order("1005", "P106", "浅杏", "待发货", "2026-12-05", [
        event("2026-12-05", "付款成功，仓库备货中"),
    ]),
    demo_order("1006", "P101", "岩灰", "已签收", "2026-11-20", [
        event("2026-11-21", "上海仓已发货"), event("2026-11-24", "合肥包河区已签收"),
    ], signed="2026-11-24"),
    demo_order("1007", "P102", "松绿", "已取消", "2026-12-04", [
        event("2026-12-04", "付款成功"), event("2026-12-04", "订单已取消，已提交原路退款"),
    ]),
    demo_order("1008", "P104", "云白", "已签收", "2026-11-25", [
        event("2026-11-26", "上海仓已发货"), event("2026-11-28", "杭州滨江区已签收，封签完好"),
    ], signed="2026-11-28"),
]}


class DemoStore(BaseModel):
    as_of: date
    products: list[Product]
    orders: list[Order]
    policies: list[Policy]


def demo_store() -> DemoStore:
    return DemoStore(as_of=DEMO_DATE, products=list(PRODUCTS.values()),
                     orders=list(ORDERS.values()), policies=list(POLICIES.values()))
