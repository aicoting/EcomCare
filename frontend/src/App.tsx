import { useEffect, useRef, useState } from 'react';
import { Alert, Modal } from 'antd';
import axios from 'axios';
import {
  ArrowDownRight, ArrowRight, AudioLines, Backpack, BookOpen, Box, CircleHelp, ClipboardList,
  Coffee, Headphones, Keyboard, LampDesk, Layers3, MessageSquareText, PackageCheck, Plus,
  Send, ShoppingBag, Truck, X, Zap,
} from 'lucide-react';

interface Product {
  id: string; name: string; category: string; price: number; stock: number; colors: string[];
}
interface Order {
  id: string; product_id: string; color: string; status: string;
  events: { date: string; description: string }[];
}
interface Policy { id: string; title: string; text: string }
interface Store { as_of: string; products: Product[]; orders: Order[]; policies: Policy[] }
interface Evidence { kind: string; id: string; title: string; detail: string }
interface ModelStatus {
  configured_mode: string; active_mode: string; fallback: boolean; model_id: string | null;
}
interface StageTrace {
  input_summary: string; output: Record<string, unknown>; elapsed_ms: number; source: string;
}
interface BotResponse {
  content: string;
  intent_analysis: { intent: string };
  emotion_analysis: { risk_score: number; risk_tags: string[] };
  strategy_decision: { strategy: string };
  model_status: ModelStatus;
  stages: StageTrace[];
  evidence: Evidence[];
}
interface Message { role: 'user' | 'assistant'; content: string; debug?: BotResponse }
type Selection = { kind: 'product' | 'order'; id: string };
type Tab = Selection['kind'];

const sourceLabels: Record<string, string> = {
  mock: '规则演示', rule: '业务规则', fallback: '规则兜底', local: '本地模型',
  openai: 'OpenAI', aliyun: '通义千问', compatible: '兼容模型', mixed: '混合模式',
};
const stageNames = ['意图识别', '情绪与风险', '策略路由', '回复生成'];
const productIcons: Record<string, typeof Box> = {
  P101: Backpack, P102: Coffee, P103: LampDesk, P104: Headphones, P105: Keyboard, P106: Box,
};
const orderStyles: Record<string, string> = {
  已签收: 'green', 运输中: 'blue', 物流延迟: 'orange', 待发货: 'violet', 已取消: 'mute',
};

function App() {
  const [store, setStore] = useState<Store | null>(null);
  const [initialStatus, setInitialStatus] = useState<ModelStatus | null>(null);
  const [storeError, setStoreError] = useState(false);
  const [loadAttempt, setLoadAttempt] = useState(0);
  const [tab, setTab] = useState<Tab>('product');
  const [selection, setSelection] = useState<Selection | null>(null);
  const [messages, setMessages] = useState<Message[]>([]);
  const [debug, setDebug] = useState<BotResponse | null>(null);
  const [draft, setDraft] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [policiesOpen, setPoliciesOpen] = useState(false);
  const [checkingModel, setCheckingModel] = useState(false);
  const [checkResult, setCheckResult] = useState<{ text: string; ok: boolean } | null>(null);
  const inputRef = useRef<HTMLTextAreaElement>(null);
  const endRef = useRef<HTMLDivElement>(null);
  const sending = useRef(false);

  useEffect(() => {
    const controller = new AbortController();
    const options = { signal: controller.signal };
    setStoreError(false);
    axios.get<Store>('/api/demo-store', options)
      .then(({ data }) => setStore(data))
      .catch(() => { if (!controller.signal.aborted) setStoreError(true); });
    axios.get<ModelStatus>('/api/model-status', options)
      .then(({ data }) => setInitialStatus(data))
      .catch(() => {});
    return () => controller.abort();
  }, [loadAttempt]);

  useEffect(() => {
    if (messages.length) endRef.current?.scrollIntoView({ block: 'nearest' });
  }, [messages, loading]);

  const products = store?.products ?? [];
  const orders = store?.orders ?? [];
  const selectedOrder = selection?.kind === 'order' ? orders.find(order => order.id === selection.id) : undefined;
  const selectedProduct = products.find(product => product.id ===
    (selection?.kind === 'product' ? selection.id : selectedOrder?.product_id));
  const status = debug?.model_status ?? initialStatus;
  const hasConfiguredModel = !!initialStatus && initialStatus.active_mode !== 'mock';
  const title = selectedOrder ? `订单 ${selectedOrder.id}` : selectedProduct?.name;
  const quickActions = selectedOrder
    ? [
        { label: '查物流', question: '订单进度怎么样？', icon: Truck },
        { label: '查售后资格', question: '这笔订单还能退吗？', icon: PackageCheck },
        { label: '查运费与退款', question: '退货运费谁出，退款多久到账？', icon: BookOpen },
      ]
    : selectedProduct
      ? [
          { label: '查看商品规格', question: '这款商品有什么规格？', icon: ShoppingBag },
          { label: '查询价格与库存', question: '这款商品多少钱，还有库存吗？', icon: Box },
          { label: '了解退换政策', question: '这款商品的退换政策是什么？', icon: BookOpen },
        ]
      : [
          { label: '问保温杯规格', question: '远山保温杯的容量和保温效果怎么样？', icon: ShoppingBag },
          { label: '查延迟订单', question: '订单 1003 的物流到哪了？', icon: Truck },
          { label: '判断能否退货', question: '订单 1001 还能退货吗？', icon: PackageCheck },
        ];

  async function send(value = draft) {
    const content = value.trim();
    if (!content || sending.current) return;
    sending.current = true;
    setLoading(true);
    setError('');
    setDraft('');
    setMessages([...messages, { role: 'user', content }]);
    try {
      const { data } = await axios.post<BotResponse>('/api/chat', {
        message: content,
        history: messages.map(({ role, content: text }) => ({ role, content: text })),
        order_id: selectedOrder?.id,
        product_id: selection?.kind === 'product' ? selectedProduct?.id : undefined,
      });
      setMessages(previous => [...previous, { role: 'assistant', content: data.content, debug: data }]);
      setDebug(data);
      const records = data.evidence.filter(item => item.kind === 'product' || item.kind === 'order');
      if (records.length === 1) {
        const { kind, id } = records[0];
        if (kind === 'order' || kind === 'product') {
          setSelection({ kind, id });
          setTab(kind);
        }
      }
    } catch {
      setMessages(messages);
      setDraft(value);
      setError('发送失败，请确认后端服务已启动后重试。');
    } finally {
      setLoading(false);
      sending.current = false;
    }
  }

  function select(kind: Tab, id: string) {
    setSelection({ kind, id });
    if (window.matchMedia('(min-width: 761px)').matches) inputRef.current?.focus();
  }

  async function checkConnection() {
    setCheckingModel(true);
    setCheckResult(null);
    try {
      const { data } = await axios.post<{ model_id: string }>('/api/model-check');
      setCheckResult({ ok: true, text: `模型已响应 · ${data.model_id}` });
    } catch (failure) {
      const detail = axios.isAxiosError<{ detail?: string }>(failure) ? failure.response?.data?.detail : undefined;
      setCheckResult({ ok: false, text: detail ?? '模型连接验证失败' });
    } finally {
      setCheckingModel(false);
    }
  }

  return (
    <div className="app">
      <header className="topbar">
        <div className="brand">
          <span className="brand-mark"><MessageSquareText size={21} /></span>
          <span className="brand-name">EcomCare</span>
          <span className="brand-divider" />
          <span className="brand-label">电商客服工作台</span>
        </div>
        <div className="top-actions">
          <button className="button plain policy-button" onClick={() => setPoliciesOpen(true)}>
            <BookOpen size={16} /> 店铺政策
          </button>
          {hasConfiguredModel && (
            <button className="button plain" onClick={checkConnection} disabled={checkingModel}>
              <Zap size={15} /> {checkingModel ? '连接测试中' : '测试模型'}
            </button>
          )}
          <span className={`model-pill ${status?.fallback ? 'fallback' : ''}`} title={status?.model_id ?? undefined}>
            <i />{status ? sourceLabels[status.active_mode] ?? status.active_mode : '等待服务'}
            {status?.fallback && ' · 已兜底'}
          </span>
        </div>
      </header>
      {checkResult && <div className="connection-result">
        <Alert showIcon type={checkResult.ok ? 'success' : 'error'} message={checkResult.text}
          closable onClose={() => setCheckResult(null)} />
      </div>}

      <main className="workspace">
        <aside className="panel data-panel" aria-label="模拟商品和订单">
          <div className="panel-head">
            <span className="section-icon"><Layers3 size={17} /></span>
            <div><h2>模拟业务数据</h2><p>{store ? `演示日期 ${store.as_of}` : '商品与订单'}</p></div>
          </div>
          <div className="segments" role="group" aria-label="数据类别">
            <button type="button" className={tab === 'product' ? 'active' : ''} aria-pressed={tab === 'product'}
              onClick={() => setTab('product')}><ShoppingBag size={15} /> 商品 {products.length || ''}</button>
            <button type="button" className={tab === 'order' ? 'active' : ''} aria-pressed={tab === 'order'}
              onClick={() => setTab('order')}><ClipboardList size={15} /> 订单 {orders.length || ''}</button>
          </div>
          <div className="record-list">
            {storeError && <div className="data-state">业务数据加载失败 <button className="button plain"
              onClick={() => setLoadAttempt(attempt => attempt + 1)}>重试</button></div>}
            {!store && !storeError && <p className="data-state">正在加载业务数据…</p>}
            {tab === 'product' && products.map(product => {
              const Icon = productIcons[product.id] ?? Box;
              const active = selection?.kind === 'product' && selection.id === product.id;
              return (
                <button type="button" key={product.id} className={`record ${active ? 'selected' : ''}`}
                  aria-pressed={active} onClick={() => select('product', product.id)} disabled={loading}>
                  <span className={`record-icon color-${product.id}`}><Icon size={19} /></span>
                  <span className="record-content">
                    <strong>{product.name}</strong>
                    <span>{product.category} · ¥{product.price}{product.stock === 0 && ' · 缺货'}</span>
                  </span>
                  <ArrowRight className="record-arrow" size={15} />
                </button>
              );
            })}
            {tab === 'order' && orders.map(order => {
              const product = products.find(item => item.id === order.product_id);
              const active = selectedOrder?.id === order.id;
              return (
                <button type="button" key={order.id} className={`record order-record ${active ? 'selected' : ''}`}
                  aria-pressed={active} onClick={() => select('order', order.id)} disabled={loading}>
                  <span className="record-content">
                    <strong>#{order.id}</strong>
                    <span>{product?.name} · {order.color}</span>
                  </span>
                  <span className={`badge ${orderStyles[order.status] ?? 'mute'}`}>{order.status}</span>
                </button>
              );
            })}
          </div>
        </aside>

        <section className="panel chat-panel" aria-label="客服对话">
          <div className="panel-head chat-head">
            <span className="section-icon chat-icon"><MessageSquareText size={19} /></span>
            <div><h1>客服对话</h1><p>商品咨询、物流查询与售后</p></div>
            <button className="button outline new-chat" disabled={loading} onClick={() => {
              setMessages([]); setDebug(null); setSelection(null); setDraft(''); setError('');
            }}><Plus size={16} /> 新对话</button>
          </div>
          {title && (
            <div className="selection-bar">
              {selectedOrder ? <ClipboardList size={16} /> : <ShoppingBag size={16} />}
              <span><strong>{title}</strong>
                {selectedOrder ? ` · ${selectedProduct?.name ?? ''} · ${selectedOrder.status}`
                  : ` · ¥${selectedProduct?.price}`}</span>
              <button aria-label="清除选择" type="button" disabled={loading} onClick={() => setSelection(null)}>
                <X size={16} />
              </button>
            </div>
          )}
          <div className="conversation" role="log" aria-label="聊天记录" aria-live="polite">
            {!messages.length && (
              <div className="welcome">
                <div className="welcome-mark"><MessageSquareText size={28} strokeWidth={1.8} /></div>
                <h2>{title ? `关于${selectedOrder ? ' ' : ''}${title}，想了解什么？` : '您好，有什么可以帮您？'}</h2>
                <p>{title ? '从下方选择一个问题，或在输入框直接提问。' : '选择商品或订单后直接提问，也可以试试下方的示例。'}</p>
                <div className="welcome-actions">
                  {quickActions.map(({ label, question, icon: Icon }) => (
                    <button className="button example" key={label} disabled={loading} onClick={() => void send(question)}>
                      <Icon size={17} /><span>{label}</span><ArrowDownRight size={15} className="example-arrow" />
                    </button>
                  ))}
                </div>
              </div>
            )}
            {messages.map((message, index) => (
              <div key={index} className={`message ${message.role}`}>
                {message.role === 'assistant' && <span className="avatar"><MessageSquareText size={16} /></span>}
                <div className="message-body">
                  <div className="message-byline">{message.role === 'assistant' ? 'EcomCare 助手' : '你'}</div>
                  <div className="bubble">{message.content}</div>
                  {message.debug && (
                    <button className={`message-inspect ${debug === message.debug ? 'current' : ''}`}
                      aria-pressed={debug === message.debug} onClick={() => setDebug(message.debug ?? null)}>
                      <AudioLines size={14} /> 查看本轮分析
                    </button>
                  )}
                </div>
              </div>
            ))}
            {loading && <div className="message assistant"><span className="avatar"><MessageSquareText size={16} /></span>
              <span className="bubble waiting">正在查询并整理答复…</span></div>}
            <div ref={endRef} />
          </div>
          <div className="composer">
            {!!messages.length && <div className="quick-actions">{quickActions.map(({ label, question, icon: Icon }) => (
              <button key={label} className="button quick" disabled={loading} onClick={() => void send(question)}>
                <Icon size={14} />{label}
              </button>
            ))}</div>}
            {error && <p className="send-error" role="alert">{error}</p>}
            <form className="composer-box" onSubmit={event => { event.preventDefault(); void send(); }}>
              <textarea ref={inputRef} aria-label="客服问题" value={draft} disabled={loading} rows={2}
                maxLength={4000} placeholder="输入商品、订单或售后问题…"
                onChange={event => setDraft(event.target.value)}
                onKeyDown={event => {
                  if (event.key === 'Enter' && !event.shiftKey && !event.nativeEvent.isComposing && event.keyCode !== 229) {
                    event.preventDefault();
                    void send();
                  }
                }} />
              <button type="submit" className="button primary" disabled={loading || !draft.trim()}>
                <Send size={16} /> 发送
              </button>
            </form>
          </div>
        </section>

        <aside className="panel inspector" aria-label="回复依据与对话分析">
          <div className="panel-head">
            <span className="section-icon"><AudioLines size={17} /></span>
            <div><h2>对话分析</h2><p>回复依据与处理过程</p></div>
          </div>
          <div className="inspect-content">
            {!debug ? (
              <div className="inspect-empty">
                <CircleHelp size={25} strokeWidth={1.6} /><strong>等待第一条回复</strong>
                <span>回复后可查看引用的商品、订单或政策，以及各阶段的输出。</span>
              </div>
            ) : (
              <>
                <div className="analysis-meta">
                  <span className="badge blue">{debug.intent_analysis.intent}</span>
                  <span className="badge violet">{debug.strategy_decision.strategy}</span>
                  {!!debug.emotion_analysis.risk_score && <span className="badge orange">
                    风险 {debug.emotion_analysis.risk_score}
                  </span>}
                  {debug.emotion_analysis.risk_tags.map(tag => <span className="badge orange" key={tag}>{tag}</span>)}
                </div>
                {!!debug.evidence.length && <div className="evidence">
                  <h3>回复依据</h3>
                  {debug.evidence.map(item => (
                    <article key={item.id}>
                      <span className="evidence-id">{item.kind === 'policy' ? '政策' : item.kind === 'order' ? '订单' : '商品'} · {item.id}</span>
                      <strong>{item.title}</strong><p>{item.detail}</p>
                    </article>
                  ))}
                </div>}
                <h3>处理过程</h3>
                <div className="trace-list">{debug.stages.map((stage, index) => (
                  <details key={index}>
                    <summary>
                      <span>{stageNames[index]}</span>
                      <span className={stage.source === 'fallback' ? 'trace-fallback' : 'trace-source'}>
                        {sourceLabels[stage.source] ?? stage.source} · {stage.elapsed_ms} ms
                      </span>
                    </summary>
                    <p>{stage.input_summary}</p>
                    <pre>{JSON.stringify(stage.output, null, 2)}</pre>
                  </details>
                ))}</div>
              </>
            )}
          </div>
        </aside>
      </main>
      <Modal title="模拟店铺政策" open={policiesOpen} onCancel={() => setPoliciesOpen(false)} footer={null}>
        {store ? <div className="policy-list">
          {store.policies.map(policy => <article key={policy.id}>
            <span className="evidence-id">{policy.id}</span>
            <h3>{policy.title}</h3><p>{policy.text}</p>
          </article>)}
        </div> : <p>店铺政策暂不可用。</p>}
      </Modal>
    </div>
  );
}

export default App;
