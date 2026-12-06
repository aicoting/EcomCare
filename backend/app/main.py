import logging

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from app.demo_data import DemoStore, demo_store
from app.models import UserInput, BotResponse
from app.services import process_chat, model_status, check_model
from starlette.concurrency import run_in_threadpool
from app.prompts import prompt_manager

app = FastAPI(title="EcomCare API", version="1.0.0")
logger = logging.getLogger(__name__)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.post("/api/chat", response_model=BotResponse)
async def chat_endpoint(user_input: UserInput):
    try:
        response = await run_in_threadpool(process_chat, user_input)
        return response
    except Exception:
        logger.exception("Chat processing failed")
        raise HTTPException(status_code=500, detail="对话处理失败，请重试")

@app.get("/api/model-status")
async def get_model_status():
    return model_status()

@app.post("/api/model-check")
async def model_check():
    try:
        return await run_in_threadpool(check_model)
    except ValueError:
        raise HTTPException(status_code=409, detail="请先在后端配置真实模型")
    except Exception:
        raise HTTPException(status_code=502, detail="模型请求失败，请检查服务地址、模型 ID 和密钥")

@app.get("/api/demo-store", response_model=DemoStore)
async def get_demo_store():
    return demo_store()

@app.get("/api/prompts")
async def get_prompts():
    return {
        "system_role": prompt_manager.system_role,
        "intent_detection": prompt_manager.intent_detection,
        "emotion_risk": prompt_manager.emotion_risk,
        "strategy_routing": prompt_manager.strategy_routing,
        "response_generation": prompt_manager.response_generation
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
