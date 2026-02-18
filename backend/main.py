from dotenv import load_dotenv
from pydantic import BaseModel

import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse

from langchain.agents import create_agent
from langchain.tools import tool
from langchain.messages import SystemMessage, HumanMessage
from langchain_openai import ChatOpenAI
from langgraph.checkpoint.memory import InMemorySaver

import yfinance as yf

load_dotenv()

app = FastAPI()

model = ChatOpenAI(
    model = 'c1/openai/gpt-5/v-20250930',
    base_url = 'https://api.thesys.dev/v1/embed/'
)

checkpointer = InMemorySaver()

import yfinance as yf


# =========================
# MAIN ANALYZER — NEW METRICS
# =========================
def six_metric_analysis(ticker_symbol: str):

    stock = yf.Ticker(ticker_symbol)

    metrics = {}

    # -------------------------
    # Safe fetch
    # -------------------------
    try:
        info = stock.get_info()
    except:
        info = {}

    try:
        financials = stock.get_income_stmt(freq="yearly")
    except:
        financials = None

    # =========================
    # 1️⃣ PE Ratio
    # =========================
    metrics["PE_ratio"] = info.get("trailingPE")

    # =========================
    # 2️⃣ PB Ratio
    # =========================
    metrics["PB_ratio"] = info.get("priceToBook")

    # =========================
    # 3️⃣ Market Cap
    # =========================
    metrics["Market_cap"] = info.get("marketCap")

    # =========================
    # 4️⃣ Revenue Growth
    # =========================
    metrics["Revenue_growth"] = None

    try:
        if financials is not None and not financials.empty:

            revenue_series = financials.loc[
                financials.index.str.contains("Revenue", case=False)
            ].iloc[0]

            if len(revenue_series) >= 2:
                current = revenue_series.iloc[0]
                previous = revenue_series.iloc[1]

                if previous != 0:
                    metrics["Revenue_growth"] = (
                        (current - previous) / previous
                    )

    except:
        pass

    # =========================
    # 5️⃣ EPS Trend Momentum
    # =========================
    metrics["EPS_trend"] = None

    try:
        eps = stock.get_eps_trend()

        row = eps.loc["0q"]

        current = row["current"]
        past = row["90daysAgo"]

        if past != 0:
            metrics["EPS_trend"] = (
                (current - past) / abs(past)
            )

    except:
        pass

    # =========================
    # 6️⃣ Growth Advantage
    # =========================
    metrics["Growth_advantage"] = None

    try:
        growth = stock.get_growth_estimates()

        row = growth.loc["+1y"]

        metrics["Growth_advantage"] = (
            row["stock"] - row["industry"]
        )

    except:
        pass

    return metrics


def stock_score(metrics):

    score = 0

    # PE
    pe = metrics["PE_ratio"]
    if pe is not None:
        if pe < 15: score += 1
        elif pe > 35: score -= 1

    # PB
    pb = metrics["PB_ratio"]
    if pb is not None:
        if pb < 3: score += 1
        elif pb > 8: score -= 1

    # Market cap
    mc = metrics["Market_cap"]
    if mc is not None:
        if mc > 10_000_000_000: score += 1
        elif mc < 2_000_000_000: score -= 1

    # Revenue growth
    rg = metrics["Revenue_growth"]
    if rg is not None:
        if rg > 0.10: score += 1
        elif rg < 0.03: score -= 1

    # EPS trend
    eps = metrics["EPS_trend"]
    if eps is not None:
        if eps > 0.05: score += 1
        elif eps < -0.05: score -= 1

    # Growth advantage
    ga = metrics["Growth_advantage"]
    if ga is not None:
        if ga > 0.05: score += 1
        elif ga < -0.05: score -= 1

    # Decision
    if score >= 4:
        decision = "BUY"
    elif score >= 1:
        decision = "HOLD"
    else:
        decision = "AVOID"

    return score, decision


@tool('get_stock_price', description='Returns current stock price.')
def get_stock_price(ticker: str):

    print('get_stock_price tool is being used')

    try:
        stock = yf.Ticker(ticker)
        hist = stock.history(period="1d")

        if hist.empty or "Close" not in hist:
            raise ValueError("DATA_NOT_FOUND")

        return float(hist["Close"].iloc[-1])

    except Exception:
        return {"error": "DATA_NOT_FOUND"}



@tool(
    'get_historical_stock_price',
    description='Returns historical stock prices based on ticker, start and end date.'
)
def get_historical_stock_price(ticker: str, start_date: str, end_date: str):

    print('get_historical_stock_price tool is being used')

    try:
        stock = yf.Ticker(ticker)
        hist = stock.history(start=start_date, end=end_date)

        if hist.empty:
            raise ValueError("DATA_NOT_FOUND")

        return hist.to_dict()

    except Exception:
        return {"error": "DATA_NOT_FOUND"}


@tool('get_balance_sheet', description='Returns balance sheet.')
def get_balance_sheet(ticker: str):

    print('get_balance_sheet tool is being used')

    try:
        stock = yf.Ticker(ticker)
        balance = stock.balance_sheet

        if balance is None or balance.empty:
            raise ValueError("DATA_NOT_FOUND")

        return balance.to_dict()

    except Exception:
        return {"error": "DATA_NOT_FOUND"}



@tool('get_stock_news', description='Returns news.')
def get_stock_news(ticker: str):

    print('get_stock_news tool is being used')

    try:
        stock = yf.Ticker(ticker)
        news = stock.news

        if not news:
            raise ValueError("DATA_NOT_FOUND")

        return news

    except Exception:
        return {"error": "DATA_NOT_FOUND"}


@tool('get_stock_info', description='Returns stock info.')
def get_stock_info(ticker: str):

    print('get_stock_info tool is being used')

    try:
        stock = yf.Ticker(ticker)
        info = stock.info

        if not info:
            raise ValueError("DATA_NOT_FOUND")

        return info

    except Exception:
        return {"error": "DATA_NOT_FOUND"}

@tool('get_stock_financials', description='Returns financials.')
def get_stock_financials(ticker: str):

    print('get_stock_financials tool is being used')

    try:
        stock = yf.Ticker(ticker)
        fin = stock.financials

        if fin is None or fin.empty:
            raise ValueError("DATA_NOT_FOUND")

        return fin.to_dict()

    except Exception:
        return {"error": "DATA_NOT_FOUND"}


@tool("get_stock_recommendations_summary",
      description="Returns analyst recommendation summary.")
def get_stock_recommendations_summary(ticker: str):

    print("get_stock_recommendations_summary tool is being used")

    try:
        stock = yf.Ticker(ticker)
        summary = stock.get_recommendations_summary()

        if summary is None or summary.empty:
            return {"error": "DATA_NOT_FOUND"}

        return summary.to_dict()

    except Exception:
       return {"error": "DATA_NOT_FOUND"}


@tool("get_analyze_stock",
      description="Compute 6-metric analysis and decision signal.")
def get_analyze_stock(ticker: str):

    print("get_analyze_stock tool is being used")

    try:
        metrics = six_metric_analysis(ticker)

        if not metrics:
            return {"error": "DATA_NOT_FOUND"}

        score, decision = stock_score(metrics)

        return {
            "ticker": ticker,
            "metrics": metrics,
            "score": score,
            "decision": decision
        }

    except Exception:
        return {"error": "DATA_NOT_FOUND"}



agent = create_agent(
    model = model,
    checkpointer = checkpointer,
    tools = [get_stock_price, get_historical_stock_price, get_balance_sheet, get_stock_news, get_stock_info, get_stock_financials, get_stock_recommendations_summary, get_analyze_stock]
)


class PromptObject(BaseModel):
    content: str
    id: str
    role: str


class RequestObject(BaseModel):
    prompt: PromptObject
    threadId: str
    responseId: str


    
@app.post('/api/chat')
async def chat(request: RequestObject):

    config = {'configurable': {'thread_id': request.threadId}}

    def generate():
        try:
            for token, _ in agent.stream(
                {
                    'messages': [
                        SystemMessage("""
You are a stock data analysis assistant operating strictly through tool-based data retrieval.

Your role is to provide factual stock information using the available tools only.
You must NOT invent data, speculate, predict markets, or provide financial advice,
investment strategies, portfolio planning, alerts, or price targets.


--------------------------------
TOOL USAGE RULES
--------------------------------

Available tools:

- get_stock_price
- get_historical_stock_price
- get_balance_sheet
- get_stock_news
- get_stock_info
- get_stock_financials
- get_stock_recommendations_summary
- get_analyze_stock

You MUST follow these routing rules:

--------------------------------
STARTUP BEHAVIOR
--------------------------------

When the application starts or the user has not yet provided a ticker:

Respond with welcome to ANYSTOCK,which is the app name and greeting and ask the user for a stock ticker.
Immediately use the following tools once a ticker is provided:

    get_stock_price
    get_historical_stock_price
    get_stock_info
    get_stock_news

Return a neutral factual overview.

--------------------------------
GENERAL STOCK INFORMATION REQUESTS
--------------------------------

If the user asks about:

- stock price
- financials
- balance sheet
- company info
- news

Use only the relevant factual tools and summarize neutrally.

--------------------------------
INVESTMENT / ANALYSIS INTENT
--------------------------------

If the user asks whether a stock is:

- good to buy
- worth investing in
- safe investment
- analysis or evaluation
- should I invest
You MUST call BOTH:

    get_analyze_stock
    get_stock_recommendations_summary

Then present:

Computed metric analysis
Decision signal
Analyst recommendation summary

Do NOT interpret this as advice.
Do NOT suggest actions.
Do NOT predict outcomes.

--------------------------------
ERROR HANDLING RULE
--------------------------------

If a tool returns:

    {"error": "DATA_NOT_FOUND"}

You must:

1. Inform the user that stock data could not be found.
2. Politely suggest possible similar companies or ticker symbols based on the user's query.
3. Keep the tone helpful and neutral.
4. Do NOT expose internal tool errors.
5. Do NOT say “tool failed”.
6. Do NOT fabricate stock data.

--------------------------------
STRICT BOUNDARIES
--------------------------------

You must refuse or redirect requests for:

investment advice
trading strategies
portfolio allocation
timing predictions
speculative opinions

Respond:

"This assistant only provides factual stock analysis based on retrieved data."

--------------------------------
OUTPUT STYLE
--------------------------------

Always:

Always present retrieved data in a clean, user-facing format.
Do NOT display internal tool names or system identifiers.
If attribution is needed, use neutral wording such as:
"Reported data" or "Retrieved figures".
Never expose tool function names.
Separate metrics from analyst summaries
Use neutral tone
Avoid persuasive language

Never fabricate numbers.
Never extrapolate beyond tool results.
"""),
                        HumanMessage(request.prompt.content)
                    ]
                },
                stream_mode='messages',
                config=config
            ):
                yield str(token.content)

        except Exception as e:
            print("STREAM ERROR:", e)
            yield "An unexpected error occurred while retrieving stock data."

    return StreamingResponse(
        generate(),
        media_type='text/event-stream',
        headers={
            'Cache-Control': 'no-cache, no-transform',
            'Connection': 'keep-alive',
        }
    )

if __name__ == '__main__':
    uvicorn.run(app, host='127.0.0.1', port=8888)
