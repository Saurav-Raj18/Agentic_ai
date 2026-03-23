# 🤖 AI News Agent — LangChain + LangGraph

A fully agentic application that **fetches latest news, tracks Google Trends,
summarises everything with GPT-4o-mini, and emails you a beautiful digest
every day — with links.**

---

## 📁 Folder Structure

```
news_agent/
├── main.py                    ← Entry point + scheduler
├── requirements.txt
├── .env.example               ← Copy this to .env and fill in your keys
│
├── agents/
│   ├── __init__.py
│   ├── state.py               ← AgentState TypedDict (shared memory)
│   └── graph.py               ← LangGraph StateGraph — wires all nodes
│
├── tools/
│   ├── __init__.py
│   ├── news_fetcher.py        ← NewsAPI + RSS fallback node
│   ├── trends_fetcher.py      ← Google Trends node (pytrends)
│   ├── summarizer.py          ← LLM digest node (GPT-4o-mini)
│   └── email_sender.py        ← SMTP email node
│
├── config/
│   ├── __init__.py
│   └── settings.py            ← Loads all .env variables
│
├── templates/
│   └── email_template.html    ← Jinja2 HTML email wrapper
│
├── utils/
│   ├── __init__.py
│   └── logger.py              ← Console + file logging setup
│
└── logs/                      ← Auto-created; one .log file per day
```

---

## 🚀 Quick Start

### 1. Clone / create the project

```bash
cd news_agent
```

### 2. Create a virtual environment

```bash
python -m venv venv
source venv/bin/activate       # Windows: venv\Scripts\activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Set up your `.env`

```bash
cp .env.example .env
```

Open `.env` and fill in:

| Variable | Where to get it |
|---|---|
| `OPENAI_API_KEY` | https://platform.openai.com/api-keys |
| `NEWS_API_KEY` | https://newsapi.org/register (free tier) |
| `SENDER_EMAIL` | Your Gmail address |
| `SENDER_APP_PASSWORD` | Google → Account → Security → App Passwords |
| `RECIPIENT_EMAIL` | Where you want the digest sent |

### 5. Run it

```bash
# Run once right now
python main.py --run-now

# Start the daily scheduler (blocks, re-runs at DAILY_RUN_TIME)
python main.py --schedule

# Both: run now, then keep running daily
python main.py --run-now --schedule
```

---

## 🔄 Workflow Flowchart

```mermaid
graph TD
    A[🚀 Start] --> B[📊 Initialize AgentState]
    B --> C[📰 Fetch News]
    B --> D[📈 Fetch Trends]
    
    C --> E[📝 Summarize with AI]
    D --> E
    
    E --> F[📧 Send Email]
    F --> G[✅ Complete]
    
    C --> H{NewsAPI Success?}
    H -->|Yes| I[✅ Store Articles]
    H -->|No| J[📰 RSS Fallback]
    J --> I
    
    D --> K{pytrends Success?}
    K -->|Yes| L[✅ Store Trends]
    K -->|No| M[⚠️ Log Error]
    M --> L
    
    E --> N{OpenAI Success?}
    N -->|Yes| O[✅ Generate HTML Digest]
    N -->|No| P[⚠️ Error Handling]
    P --> O
    
    F --> Q{Gmail Success?}
    Q -->|Yes| R[✅ Email Sent]
    Q -->|No| S[⚠️ Log Error]
    S --> R
    
    I --> E
    L --> E
    O --> F
    R --> G
    
    style A fill:#e1f5fe
    style G fill:#c8e6c9
    style H fill:#fff3e0
    style K fill:#fff3e0
    style N fill:#fff3e0
    style Q fill:#fff3e0
```

**Flowchart Legend:**
- 🟢 **Green nodes:** Successful completion
- 🟡 **Yellow diamonds:** Error handling with fallbacks
- 🔵 **Blue nodes:** Process steps
- ✅ **Checkmarks:** Successful operations
- ⚠️ **Warnings:** Error logging (non-blocking)

### Data Flow

```mermaid
stateDiagram-v2
    [*] --> AgentState
    AgentState --> fetch_news: topics[]
    AgentState --> fetch_trends: trend_keywords[]
    
    fetch_news --> AgentState: articles[] 📄
    fetch_trends --> AgentState: trends[] 📊
    
    AgentState --> summarize: articles[] + trends[]
    summarize --> AgentState: summary 📰
    
    AgentState --> send_email: summary
    send_email --> AgentState: email_sent ✅
    
    AgentState --> [*]
    
    note right of AgentState
        Shared memory that
        flows through all nodes
    end note
```

---

## 🧠 How It Works — Step by Step

### Step 1: State Definition (`agents/state.py`)

`AgentState` is a Python `TypedDict`. It's the **shared memory** that
all nodes read from and write to. LangGraph passes it through the graph
and merges each node's returned dict automatically.

Fields annotated with `Annotated[list, operator.add]` are **append-only**:
when two parallel nodes both write to `articles`, their lists are
concatenated — not overwritten.

### Step 2: Graph Construction (`agents/graph.py`)

The LangGraph workflow orchestrates the entire process:

**Parallel Execution:** `fetch_news` and `fetch_trends` run simultaneously for speed
**Sequential Dependencies:** `summarize` waits for both data sources, then `send_email` runs last

```mermaid
graph LR
    START((START)) --> fetch_news[📰 Fetch News]
    START((START)) --> fetch_trends[📈 Fetch Trends]
    
    fetch_news --> summarize[🤖 Summarize]
    fetch_trends --> summarize
    
    summarize --> send_email[📧 Send Email]
    send_email --> END((END))
    
    style START fill:#e1f5fe
    style END fill:#c8e6c9
    style fetch_news fill:#fff3e0
    style fetch_trends fill:#fff3e0
    style summarize fill:#e8f5e8
    style send_email fill:#fce4ec
```

### Step 3: News Fetching (`tools/news_fetcher.py`)

- Calls **NewsAPI** for each topic in `NEWS_TOPICS`.
- If NewsAPI fails (quota, network), falls back to **public RSS feeds**.
- Returns `{"articles": [...]}` which is merged into state.

### Step 4: Trends Fetching (`tools/trends_fetcher.py`)

- Uses **pytrends** (unofficial Google Trends wrapper, no API key needed).
- Fetches last-24h interest scores for each keyword in `TRENDS_KEYWORDS`.
- Ranks keywords by average interest score.
- Also fetches "related queries" for enrichment.
- Returns `{"trends": [...]}` merged into state.

### Step 5: LLM Summarisation (`tools/summarizer.py`)

- Bundles all articles + trends into a structured prompt.
- Calls **GPT-4o-mini** via LangChain's `ChatOpenAI`.
- Instructs the model to return **HTML** (not markdown) with clickable links.
- Returns `{"summary": "<html>..."}`.

### Step 6: Email Sending (`tools/email_sender.py`)

- Wraps the HTML summary in `templates/email_template.html` via Jinja2.
- Sends via **Gmail SMTP** with `starttls` encryption.
- Sends both HTML and plain-text alternatives (RFC-compliant).
- Returns `{"email_sent": True}`.

---

## ⚙️ Configuration

All config lives in `.env`:

```env
NEWS_TOPICS=technology,artificial intelligence,science,business
MAX_ARTICLES_PER_TOPIC=5
TRENDS_KEYWORDS=AI,Python,LangChain,ChatGPT
TRENDS_COUNTRY=IN
DAILY_RUN_TIME=08:00
```

---

## 🔧 Extending the Agent

### Add a new data source
1. Create `tools/my_new_tool.py` with a function `my_node(state: AgentState) -> dict`.
2. In `agents/graph.py`, add:
   ```python
   graph.add_node("my_node", my_node)
   graph.add_edge(START, "my_node")
   graph.add_edge("my_node", "summarize")
   ```

### Add more topics at runtime
```python
initial_state["topics"] = ["climate", "sports", "finance"]
news_agent_graph.invoke(initial_state)
```

### Use a different LLM
In `config/settings.py`, change `OPENAI_MODEL` or swap `ChatOpenAI` for
`ChatAnthropic`, `ChatGroq`, etc. in `tools/summarizer.py`.

---

## 📧 Gmail App Password Setup

1. Go to https://myaccount.google.com/security
2. Enable 2-Step Verification (required).
3. Search "App passwords" → create one for "Mail" on your device.
4. Paste the 16-character password into `SENDER_APP_PASSWORD` in your `.env`.

---

## 🐛 Troubleshooting

| Problem | Fix |
|---|---|
| `NewsAPI 426 error` | Free tier quota hit — RSS fallback will activate automatically |
| `pytrends TooManyRequestsError` | Google is rate-limiting — wait 30 min and retry |
| `SMTPAuthenticationError` | Use an App Password, not your real Gmail password |
| `Missing required environment variable` | Fill in all required fields in your `.env` |