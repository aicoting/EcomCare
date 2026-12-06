import json
import logging
import os
import re
from functools import lru_cache
from pathlib import Path
from threading import Lock
from time import perf_counter
from typing import Callable

from dotenv import load_dotenv

from app.demo_data import ORDERS, PRODUCTS
from app.models import (
    BotResponse, EmotionRiskAnalysis, IntentAnalysis, ModelStatus,
    OrderContext, StageTrace, StrategyDecision, UserInput,
)
from app.prompts import prompt_manager
from app.store_service import (
    AFTER_SALES, COMPLAINT, LOGISTICS, ORDER_QUESTIONS, POLICY_INQUIRY, PRODUCT_INQUIRY,
    BusinessAnswer, find_order_id, mentioned_products, order_answer, policy_answer, product_answer, rule_intent,
)

load_dotenv(Path(__file__).resolve().parents[1] / ".env")
logger = logging.getLogger(__name__)

LLM_PROVIDER = os.getenv("LLM_PROVIDER", "mock").strip().lower()
LOCAL_MODEL_PATH = os.getenv("LOCAL_MODEL_PATH", "").strip()
API_SETTINGS = {
    "openai": (os.getenv("OPENAI_API_KEY", "").strip(), os.getenv("OPENAI_MODEL_ID", "gpt-3.5-turbo").strip(), None),
    "aliyun": (
        os.getenv("DASHSCOPE_API_KEY", "").strip(),
        os.getenv("ALI_MODEL_ID", "qwen-turbo").strip(),
        "https://dashscope.aliyuncs.com/compatible-mode/v1",
    ),
    "compatible": (
        os.getenv("LLM_API_KEY", "").strip() or "local",
        os.getenv("LLM_MODEL_ID", "").strip(),
        os.getenv("LLM_BASE_URL", "").strip(),
    ),
}
local_lock = Lock()


def model_status() -> ModelStatus:
    active = "mock"
    model_id = None
    if LLM_PROVIDER == "local" and LOCAL_MODEL_PATH and Path(LOCAL_MODEL_PATH).is_dir():
        active, model_id = "local", Path(LOCAL_MODEL_PATH).name
    elif LLM_PROVIDER in API_SETTINGS:
        key, model, base_url = API_SETTINGS[LLM_PROVIDER]
        if key and model and (LLM_PROVIDER != "compatible" or base_url.startswith(("http://", "https://"))):
            active, model_id = LLM_PROVIDER, model
    return ModelStatus(configured_mode=LLM_PROVIDER, active_mode=active,
                       fallback=active != LLM_PROVIDER, model_id=model_id)


@lru_cache(maxsize=3)
def api_client(mode: str):
    from openai import OpenAI

    key, _, base_url = API_SETTINGS[mode]
    return OpenAI(api_key=key, base_url=base_url, timeout=45.0, max_retries=0)


def generate_llm_response(mode: str, system_prompt: str, user_prompt: str, temperature: float) -> str:
    if mode == "local":
        with local_lock:
            from app.local_llm import generate_local_response

            return generate_local_response(f"{system_prompt}\n\n{user_prompt}", temperature=temperature)

    sampling = {} if mode == "openai" else {"temperature": temperature}
    completion = api_client(mode).chat.completions.create(
        model=API_SETTINGS[mode][1],
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        **sampling,
    )
    return (completion.choices[0].message.content or "").strip()


def check_model() -> dict:
    status = model_status()
    if status.active_mode == "mock":
        raise ValueError("No model configured")
    reply = generate_llm_response(status.active_mode, "你是模型连接测试助手。", "请回复：连接成功", 0.1)
    if not reply:
        raise RuntimeError("Provider returned no text")
    return {"model_id": status.model_id, "provider": status.active_mode}


def clean_json_response(content: str) -> dict:
    start, end = content.find("{"), content.rfind("}")
    if start < 0 or end < start:
        raise ValueError("Missing JSON object")
    return json.loads(content[start:end + 1])


def mock_emotion(message: str) -> EmotionRiskAnalysis:
    level = 2 if re.search(r"[!！]|愤怒|垃圾|太慢|气死", message) else 0
    tags = [tag for pattern, tag in (
        (r"投诉|举报", "平台投诉"),
        (r"律师|起诉", "法律威胁"),
        (r"曝光", "媒体曝光"),
        (r"人工", "请求人工"),
    ) if re.search(pattern, message)]
    return EmotionRiskAnalysis(emotion_level=level, risk_tags=tags, risk_score=max(level * 25, 70 if tags else 0))


def mock_strategy(intent: IntentAnalysis, emotion: EmotionRiskAnalysis) -> StrategyDecision:
    if emotion.risk_tags or intent.intent == COMPLAINT:
        values = ("升级专员", "escalate", "需要人工跟进投诉或风险事项")
    elif intent.intent == AFTER_SALES:
        values = ("标准售后", "after_sales", "按订单状态和店铺条款判断可办理的售后")
    elif intent.intent == LOGISTICS:
        values = ("物流协助", "logistics", "查找订单进度和预计送达日期")
    elif intent.intent == POLICY_INQUIRY:
        values = ("政策解答", "store_policy", "查找适用的店铺条款")
    else:
        values = ("商品解答", "catalog", "依据商品档案回答")
    strategy, template, reasoning = values
    return StrategyDecision(strategy=strategy, prompt_template_name=template, reasoning=reasoning)


def process_chat(user_input: UserInput) -> BotResponse:
    message = user_input.message.strip()
    history = user_input.history or []
    latest = history[-1] if history else {}
    pending_intent = next(
        (intent for intent, question in ORDER_QUESTIONS.items()
         if latest.get("role") == "assistant" and latest.get("content") == question),
        None,
    )
    status = model_status()
    stages = []
    provider_failed = False

    def request_model(system: str, prompt: str, temperature: float) -> str:
        nonlocal provider_failed
        if provider_failed:
            raise RuntimeError("Model unavailable for this turn")
        try:
            return generate_llm_response(status.active_mode, system, prompt, temperature)
        except Exception:
            provider_failed = True
            raise

    def run_stage(summary: str, fallback: Callable, model_call: Callable, *, rule: bool = False):
        started = perf_counter()
        source = "rule" if rule else ("fallback" if status.fallback else status.active_mode)
        if rule or status.active_mode == "mock":
            result = fallback()
        else:
            try:
                result = model_call()
            except Exception as exc:
                logger.warning("Model stage failed using %s (%s)", status.active_mode, type(exc).__name__)
                source = "fallback"
                result = fallback()
        output = {"content": result} if isinstance(result, str) else result.model_dump()
        stages.append(StageTrace(
            input_summary=summary, output=output,
            elapsed_ms=round((perf_counter() - started) * 1000, 2), source=source,
        ))
        return result

    def structured(schema, prompt, context):
        raw = request_model(prompt, f"{context}\n请仅输出 JSON。", 0.1)
        return schema(**clean_json_response(raw))

    explicit_order_id = find_order_id(message, allow_bare=bool(pending_intent))
    named_products = mentioned_products(message)
    selected_order = ORDERS.get(user_input.order_id or "")
    different_product = selected_order and named_products and all(
        item.id != selected_order.product_id for item in named_products
    )
    order_id = explicit_order_id or (None if different_product else user_input.order_id)
    order = ORDERS.get(order_id or "")
    selected_product = PRODUCTS.get(user_input.product_id or "")
    product = selected_product or (PRODUCTS[order.product_id] if order else None)
    products = named_products or ([product] if product else [])
    fallback_intent = rule_intent(message, order_id)
    if fallback_intent == PRODUCT_INQUIRY and (explicit_order_id or pending_intent and order_id and not named_products):
        fallback_intent = pending_intent or LOGISTICS
    elif fallback_intent == PRODUCT_INQUIRY and pending_intent and re.search(r"订单号|订单编号|找不到|不知道|没找到|没有", message):
        fallback_intent = pending_intent
    if fallback_intent == AFTER_SALES and products and not order_id:
        fallback_intent = POLICY_INQUIRY

    resolved_intent = fallback_intent != PRODUCT_INQUIRY or bool(products)
    tail = json.dumps(history[-6:], ensure_ascii=False)
    intent_input = f"当前消息：{message}"
    if order_id:
        intent_input += f"\n订单：{order_id}"
    if products:
        intent_input += f"\n商品：{'、'.join(item.name for item in products)}"
    intent = run_stage(
        f"{intent_input[:220]}（最近 {min(len(history), 6)} 条历史）",
        lambda: IntentAnalysis(intent=fallback_intent, confidence=0.9 if resolved_intent else 0.6,
                               reasoning="根据当前消息和已选业务上下文判断"),
        lambda: structured(IntentAnalysis, prompt_manager.intent_detection, f"{intent_input}\n历史：{tail}"),
        rule=resolved_intent,
    )
    emotion = run_stage(
        f"当前消息：{message[:180]}",
        lambda: mock_emotion(message),
        lambda: structured(EmotionRiskAnalysis, prompt_manager.emotion_risk, f"当前消息：{message}"),
    )
    risk_summary = f"意图：{intent.intent}，情绪等级：{emotion.emotion_level}，风险标签：{emotion.risk_tags}"
    strategy = run_stage(
        risk_summary,
        lambda: mock_strategy(intent, emotion),
        lambda: structured(StrategyDecision, prompt_manager.strategy_routing, risk_summary),
        rule=intent.intent in {AFTER_SALES, LOGISTICS, POLICY_INQUIRY, PRODUCT_INQUIRY, COMPLAINT},
    )

    order_context = None
    if intent.intent in ORDER_QUESTIONS or intent.intent == COMPLAINT and order_id:
        order_context = OrderContext(intent=intent.intent, order_id=order_id)
        if order:
            answer = order_answer(order, intent.intent, message)
        elif order_id:
            answer = BusinessAnswer(f"模拟订单中找不到 {order_id}。请核对订单号，或直接从左侧订单列表选择。")
        else:
            answer = BusinessAnswer(ORDER_QUESTIONS[intent.intent])
    elif intent.intent == POLICY_INQUIRY:
        answer = policy_answer(message, products[0] if len(products) == 1 else None)
    elif intent.intent == COMPLAINT:
        answer = BusinessAnswer("很抱歉影响了您的购物体验。建议从订单详情联系人工客服，并提供订单号和问题说明。")
    else:
        answer = product_answer(products, message)

    reply_summary = f"策略：{strategy.strategy}"
    if answer.evidence:
        reply_summary += "；依据：" + "、".join(f"{item.id} {item.title}" for item in answer.evidence)
    elif order_context:
        reply_summary += f"；订单号：{order_context.order_id or '待补充'}"

    def generate_reply():
        model_prompt = (
            "你是电商客服。只根据本轮商品档案回答，先直接回答问题。"
            "档案没有记录的属性请说明未知。不得修改价格、库存、规格和颜色，"
            "不得承诺折扣、退换或实际办理操作。"
        )
        user_prompt = f"商品档案：\n{answer.model_context}\n参考答复：{answer.content}\n用户问题：{message}"
        reply = request_model(model_prompt, user_prompt, 0.3)
        if not reply:
            raise ValueError("Empty response")
        return reply

    reply = run_stage(reply_summary, lambda: answer.content, generate_reply,
                      rule=answer.model_context is None and status.active_mode != "mock")
    sources = {stage.source for stage in stages}
    status.fallback = status.fallback or "fallback" in sources
    if status.fallback:
        status.active_mode = "mixed" if status.active_mode in sources else "mock"
    return BotResponse(
        content=reply, intent_analysis=intent, emotion_analysis=emotion, strategy_decision=strategy,
        model_status=status, stages=stages, order_context=order_context, evidence=answer.evidence,
    )
