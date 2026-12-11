<p align="center">
  <img src="./imgs/EcomCare-logo.png" alt="EcomCare Logo" width="640" />
</p>

<p align="center">
  <h2 align="center">🎯 EcomCare</h2>
  <p align="center">
    面向具体场景的AI落地实战项目！
    <br/>
    <br/>
    <a href="https://aicoting.cn/planet/%E4%BA%8C%E3%80%81%E9%A1%B9%E7%9B%AE%E4%BB%8B%E7%BB%8D/2.2%20EcomCare%E5%AE%9E%E6%88%98%E9%A1%B9%E7%9B%AE"><strong>» 查看项目手册 »</strong></a>
    <br/>
  </p>
</p>


<p align="center">
  <a href="https://www.zhihu.com/people/wu-wang-wo-24-38"><img src="https://img.shields.io/badge/ZhiHu-知乎-8c36db" /></a>&emsp;
  <a href="https://space.bilibili.com/3546955336649590?spm_id_from=333.1387.0.0"><img src="https://img.shields.io/badge/Bilibili-B站-ff69b4" /></a>&emsp;
  <a href="https://juejin.cn/user/933911964427818"><img src="https://img.shields.io/badge/Juejin-掘金-FF6600?style=flat&logo=juejin&logoColor=white" /></a>&emsp;
  <a href="https://blog.csdn.net/weixin_53004531?spm=1000.2115.3001.5343"><img src="https://img.shields.io/badge/CSDN-博客-0066B3?style=flat&logo=csdn&logoColor=white" /></a>&emsp;
  <a href="https://www.youtube.com/channel/UCZFnqiae-NLdu-4uJJZscQg"><img src="https://img.shields.io/badge/YouTube-油管-c32136" /></a>&emsp;
  <!-- visitor -->
  <img src="https://komarev.com/ghpvc/?username=zhangting-hit&label=Views&color=orange&style=flat" alt="访问量统计" />&emsp;
  <!-- wakatime -->    
  <a href="https://wakatime.com/@zhangting-hit"><img src="https://wakatime.com/badge/user/42d0678c-368b-448b-9a77-5d21c5b55352.svg" /></a>
</p>

**EcomCare** 是一个电商 AI 客服实战项目，覆盖退换货、物流延迟和投诉场景。系统通过意图识别、情绪风险评估、策略路由和回复生成四个阶段处理对话，并在分析面板展示每个阶段的结果。

下图展示客服工作台的操作界面。左侧选择商品或订单，中间查看对话，右侧查看本轮的回复依据、阶段输出和模型调用耗时。

<div align="center">

![EcomCare Web 界面](./imgs/EcomCare%20web界面.png)

</div>

## 项目架构

React 工作台负责选择商品和订单、发送消息，以及展示答复和分析。FastAPI 提供对话与模拟数据接口。对话编排层从业务规则模块取得商品、订单和政策依据，再根据阶段与模型配置决定是否调用模型。

![EcomCare 分层架构：应用层、接口层、编排层、能力层、模型层与数据层](./imgs/ecomcare-layered-architecture.png)

## 技术栈

前端用 React 和 TypeScript 实现交互，Vite 负责开发与构建，Axios 发送请求。后端用 FastAPI 提供接口，Pydantic 校验数据，python-dotenv 读取模型配置。默认可直接使用规则演示，也可切换到本地 Transformers 推理或通过 OpenAI Python SDK 调用远程模型。

![EcomCare 技术栈图：前端、后端和推理所用的技术](./imgs/ecomcare-tech-stack.png)

## 核心对话流程

每轮对话先结合消息、历史和已选商品或订单，依次进行意图识别、情绪风险评估、策略路由和回复生成。订单进度、退换资格和店铺政策按模拟数据计算。有商品档案且启用模型时，模型可以基于档案组织回答。模型调用失败或返回空答复时，系统使用业务答复，并在分析面板显示各阶段的来源和耗时。

![EcomCare 四阶段主流程：规则负责事实，模型按需参与](./imgs/ecomcare-agent-flow.png)

## 四阶段处理

四个阶段依次执行，每一阶段都会记录输入摘要、输出、耗时和来源，前端分析面板直接回放这些记录。

![四阶段流水线：意图识别、情绪与风险评估、策略路由、回复生成](./imgs/ecomcare-stage-trace.png)

## 一次请求的时序

前端提交消息、历史和已选商品或订单后，后端先补全上下文，再由规则引擎读取模拟数据并计算售后资格。只有需要语义判断或商品表达时才调用模型；模型超时或报错会回落到规则答复。

![一次请求的时序：前端、后端、规则引擎、模拟数据与模型服务](./imgs/ecomcare-sequence.png)

## 售后资格判断

售后结论由订单状态、签收时效和封签规则共同决定：待发货可直接取消，已发货未签收可拒收，签收 7 天内支持无理由退换，封签商品拆封后只能走质量售后。

![售后资格决策树：订单状态、7 天时效与封签规则](./imgs/ecomcare-aftersales-tree.png)

## 本地启动

需要 Python 3.10+ 和 Node.js 18+。默认规则演示无需 API Key 或下载模型。

在第一个 PowerShell 终端，从项目根目录启动 API。先运行 `python --version` 确认 Python 可用。若命令无法识别，可试用 `py -3 --version`。如果它能显示 Python 版本，将下面创建虚拟环境那一行的 `python` 换成 `py -3`。如果两条命令均失败，请先安装 Python 并重新打开 PowerShell。

```powershell
cd backend
python -m venv .venv
& './.venv/Scripts/python.exe' -m pip install -r requirements.txt
& './.venv/Scripts/python.exe' -m uvicorn app.main:app --reload
```

在第二个终端从项目根目录启动网页：

```powershell
cd frontend
npm ci
npm run dev
```

打开 http://localhost:5173。开发服务器会将 `/api` 请求转发到本机 8000 端口。

## 体验客服工作台

1. 左侧选中「远山保温杯」，问「容量是多少，保温多久？」。也可以直接说出商品名称，查询规格、库存、颜色和价格。
2. 选择订单 `1002` 或 `1003`，点击「查物流」。前者有预计送达日，后者已延迟并给出催办入口。问「完整物流轨迹」可以查看全部模拟节点。
3. 分别选择 `1001`、`1004`、`1005` 和 `1006`，点击「查售后资格」，对比可退、拆封限制、未发货可取消和逾期四种结论。签收日期、退换截止日和运费按模拟政策计算。演示日期固定，`1008` 用于验证第七天仍可提交申请。
4. 未选择订单时也可以先问「我想退货」，再输入 `1001`。右侧显示命中的记录和政策条款，点击历史回复可回看四阶段分析。顶栏的「店铺政策」可浏览全部条款。

模拟事实来自 `backend/app/demo_data.py`。客服可以判断资格并指引办理入口。退款、取消和人工工单不会写入订单数据。

## 可选模型配置

在 `backend/` 中将 `.env.example` 复制为 `.env`，选择一组配置并重启后端。已有环境变量优先于该文件。

| 模式 | 配置 |
| --- | --- |
| `mock` | 默认模式，无需额外配置。 |
| `local` | 通过 `requirements-local.txt` 安装本地推理依赖，再将 `LOCAL_MODEL_PATH` 指向已下载的 Transformers 模型目录，例如 TinyLlama。 |
| `openai` | 设置 `OPENAI_API_KEY`，可用 `OPENAI_MODEL_ID` 指定账号可用的模型。 |
| `aliyun` | 设置 `DASHSCOPE_API_KEY`，可用 `ALI_MODEL_ID` 指定模型。 |
| `compatible` | 设置 `LLM_BASE_URL` 和 `LLM_MODEL_ID`。远程服务需要密钥时填写 `LLM_API_KEY`。适用于 Ollama、vLLM 等 OpenAI 兼容服务。 |

例如，已有 Ollama 服务且已拉取 `qwen2.5:7b` 时，在 `backend/.env` 设置：

```dotenv
LLM_PROVIDER=compatible
LLM_BASE_URL=http://127.0.0.1:11434/v1
LLM_MODEL_ID=qwen2.5:7b
```

重启后端后，点击顶栏「测试模型」发起一次真实推理请求。商品问答会将商品档案交给模型生成自然语言回复；订单进度与售后资格从模拟数据和政策计算。模型调用或解析失败时，对应阶段走规则兜底，右侧面板会标记来源。

## 项目结构

- `backend/app/main.py` 提供对话、演示数据、模型状态和连接测试 API。
- `backend/app/demo_data.py` 定义商品、订单、物流轨迹和政策，`backend/app/store_service.py` 实现业务查询与售后判断。
- `backend/app/services.py` 编排四阶段流水线、模型调用和规则兜底。
- `frontend/src/App.tsx` 实现数据选择、对话和分析工作台。
- `prompts/` 存放模型提示词。
