"""
FastAPI Application for Trade Comparison & Scoring Agent

Provides endpoints for comparing trades, uploading trade journals, and health checks.
"""

import os
import logging
from typing import Optional, Dict, Any
from datetime import datetime
from io import BytesIO

import pandas as pd
from fastapi import FastAPI, HTTPException, UploadFile, File
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel, Field

from data_fetcher import PriceFetcher
from scorer import TradeScorer
from position_sizer import PositionSizer

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Initialize FastAPI app
app = FastAPI(
    title="Trade Compare Agent",
    description="Trade Comparison & Scoring Agent API",
    version="1.0.0"
)

# Initialize modules
price_fetcher = PriceFetcher()
scorer = TradeScorer()
position_sizer = PositionSizer()

# Mount static files for frontend
static_dir = os.path.join(os.path.dirname(__file__), "static")
if os.path.exists(static_dir):
    app.mount("/static", StaticFiles(directory=static_dir), name="static")


# Pydantic Models
class TradeInput(BaseModel):
    """Schema for a single trade input."""
    entry_price: Optional[float] = Field(None, description="Entry price (null to use current price)")
    stop_loss: float = Field(..., description="Stop loss price")
    take_profit: float = Field(..., description="Take profit price")
    direction: str = Field(..., description="Trade direction: 'long' or 'short'")
    timeframe: str = Field("1d", description="Timeframe: '1m', '5m', '1h', '1d'")
    size: Optional[int] = Field(None, description="Position size in shares (optional)")
    risk_percent: Optional[float] = Field(None, description="Risk percentage of account (optional)")


class CompareRequest(BaseModel):
    """Schema for trade comparison request."""
    symbol: str = Field(..., description="Stock symbol (e.g., 'AAPL')")
    tradeA: TradeInput = Field(..., description="First trade idea")
    tradeB: TradeInput = Field(..., description="Second trade idea")
    mode: str = Field("live", description="Mode: 'live' or 'historical'")


class TradeComparison(BaseModel):
    """Schema for trade comparison result."""
    symbol: str
    current_price: Optional[float]
    tradeA_score: Dict[str, Any]
    tradeB_score: Dict[str, Any]
    winner: str
    recommendation: str


# Routes
@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {
        "status": "healthy",
        "timestamp": datetime.now().isoformat(),
        "service": "trade-compare-agent"
    }


@app.post("/compare", response_model=TradeComparison)
async def compare_trades(request: CompareRequest):
    """
    Compare two trade ideas and return scored comparison.
    
    Accepts two trade inputs and returns detailed scoring for each,
    along with a recommended winner.
    """
    try:
        symbol = request.symbol.upper()
        logger.info(f"Comparing trades for {symbol}")
        
        # Fetch current price (optional - user can provide entry_price)
        current_price = price_fetcher.get_current_price(symbol)
        if current_price is None:
            # If both trades have entry_price specified, we can proceed without current price
            if request.tradeA.entry_price is None or request.tradeB.entry_price is None:
                logger.warning(f"Could not fetch current price for {symbol}, but continuing with provided entry prices")
                # Use a placeholder - scoring will still work with provided entry prices
                current_price = None
            else:
                # Both have entry prices, we can proceed
                current_price = None
        
        # Determine timeframe (use the more granular one if different)
        timeframe = request.tradeA.timeframe
        if request.tradeB.timeframe != timeframe:
            # Prefer shorter timeframes for more data
            timeframe_order = {"1m": 0, "5m": 1, "1h": 2, "1d": 3}
            if timeframe_order.get(request.tradeB.timeframe, 99) < timeframe_order.get(timeframe, 99):
                timeframe = request.tradeB.timeframe
        
        # Fetch OHLCV data
        ohlcv_data = price_fetcher.get_ohlcv(symbol, timeframe, lookback_days=200)
        if ohlcv_data is None or ohlcv_data.empty:
            logger.warning(f"Insufficient OHLCV data for {symbol}, using minimal scoring")
        
        # Score Trade A
        tradeA_entry = request.tradeA.entry_price or current_price
        if tradeA_entry is None:
            raise HTTPException(
                status_code=400,
                detail=f"Could not fetch current price for {symbol} and no entry_price provided for Trade A. Please provide an entry_price."
            )
        
        tradeA_score = scorer.score_trade(
            entry_price=tradeA_entry,
            stop_loss=request.tradeA.stop_loss,
            take_profit=request.tradeA.take_profit,
            direction=request.tradeA.direction,
            ohlcv_data=ohlcv_data,
            current_price=current_price
        )
        
        # Calculate position size for Trade A if requested
        tradeA_position = None
        if request.tradeA.risk_percent:
            tradeA_position = position_sizer.calculate_position_size(
                entry_price=tradeA_entry,
                stop_loss=request.tradeA.stop_loss,
                risk_percent=request.tradeA.risk_percent,
                direction=request.tradeA.direction
            )
        elif request.tradeA.size:
            tradeA_position = position_sizer.calculate_from_size(
                entry_price=tradeA_entry,
                stop_loss=request.tradeA.stop_loss,
                position_size_shares=request.tradeA.size,
                direction=request.tradeA.direction
            )
        
        # Score Trade B
        tradeB_entry = request.tradeB.entry_price or current_price
        if tradeB_entry is None:
            raise HTTPException(
                status_code=400,
                detail=f"Could not fetch current price for {symbol} and no entry_price provided for Trade B. Please provide an entry_price."
            )
        
        tradeB_score = scorer.score_trade(
            entry_price=tradeB_entry,
            stop_loss=request.tradeB.stop_loss,
            take_profit=request.tradeB.take_profit,
            direction=request.tradeB.direction,
            ohlcv_data=ohlcv_data,
            current_price=current_price
        )
        
        # Calculate position size for Trade B if requested
        tradeB_position = None
        if request.tradeB.risk_percent:
            tradeB_position = position_sizer.calculate_position_size(
                entry_price=tradeB_entry,
                stop_loss=request.tradeB.stop_loss,
                risk_percent=request.tradeB.risk_percent,
                direction=request.tradeB.direction
            )
        elif request.tradeB.size:
            tradeB_position = position_sizer.calculate_from_size(
                entry_price=tradeB_entry,
                stop_loss=request.tradeB.stop_loss,
                position_size_shares=request.tradeB.size,
                direction=request.tradeB.direction
            )
        
        # Determine winner
        if tradeA_score.final_score > tradeB_score.final_score:
            winner = "Trade A"
            recommendation = (
                f"Trade A is recommended with a score of {tradeA_score.final_score:.2f} "
                f"vs Trade B's {tradeB_score.final_score:.2f}. "
                f"{tradeA_score.explanation.split('Assessment:')[-1] if 'Assessment:' in tradeA_score.explanation else ''}"
            )
        elif tradeB_score.final_score > tradeA_score.final_score:
            winner = "Trade B"
            recommendation = (
                f"Trade B is recommended with a score of {tradeB_score.final_score:.2f} "
                f"vs Trade A's {tradeA_score.final_score:.2f}. "
                f"{tradeB_score.explanation.split('Assessment:')[-1] if 'Assessment:' in tradeB_score.explanation else ''}"
            )
        else:
            winner = "Tie"
            recommendation = (
                f"Both trades have similar scores ({tradeA_score.final_score:.2f}). "
                "Consider other factors like market conditions or personal preference."
            )
        
        # Build response
        response = {
            "symbol": symbol,
            "current_price": current_price,
            "tradeA_score": {
                "entry_price": tradeA_entry,
                "stop_loss": request.tradeA.stop_loss,
                "take_profit": request.tradeA.take_profit,
                "direction": request.tradeA.direction,
                "rr_score": tradeA_score.rr_score,
                "trend_score": tradeA_score.trend_score,
                "vol_score": tradeA_score.vol_score,
                "risk_positioning_score": tradeA_score.risk_positioning_score,
                "probability_score": tradeA_score.probability_score,
                "final_score": tradeA_score.final_score,
                "explanation": tradeA_score.explanation,
                "position_sizing": tradeA_position
            },
            "tradeB_score": {
                "entry_price": tradeB_entry,
                "stop_loss": request.tradeB.stop_loss,
                "take_profit": request.tradeB.take_profit,
                "direction": request.tradeB.direction,
                "rr_score": tradeB_score.rr_score,
                "trend_score": tradeB_score.trend_score,
                "vol_score": tradeB_score.vol_score,
                "risk_positioning_score": tradeB_score.risk_positioning_score,
                "probability_score": tradeB_score.probability_score,
                "final_score": tradeB_score.final_score,
                "explanation": tradeB_score.explanation,
                "position_sizing": tradeB_position
            },
            "winner": winner,
            "recommendation": recommendation
        }
        
        return response
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error comparing trades: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")


@app.post("/upload_journal")
async def upload_journal(file: UploadFile = File(...)):
    """
    Upload a CSV trade journal and return analytics.
    
    Expected CSV columns: date, symbol, entry, exit, stop, profit_loss, direction
    """
    try:
        # Read CSV file
        contents = await file.read()
        df = pd.read_csv(BytesIO(contents))
        
        # Validate required columns
        required_columns = ["date", "symbol", "entry", "exit", "stop", "profit_loss", "direction"]
        missing_columns = [col for col in required_columns if col not in df.columns]
        if missing_columns:
            raise HTTPException(
                status_code=400,
                detail=f"Missing required columns: {missing_columns}"
            )
        
        # Convert date column
        df["date"] = pd.to_datetime(df["date"])
        
        # Calculate analytics
        total_trades = len(df)
        winning_trades = len(df[df["profit_loss"] > 0])
        losing_trades = len(df[df["profit_loss"] < 0])
        win_rate = (winning_trades / total_trades * 100) if total_trades > 0 else 0
        
        total_profit = df["profit_loss"].sum()
        avg_profit = df["profit_loss"].mean()
        avg_win = df[df["profit_loss"] > 0]["profit_loss"].mean() if winning_trades > 0 else 0
        avg_loss = df[df["profit_loss"] < 0]["profit_loss"].mean() if losing_trades > 0 else 0
        
        # Calculate R:R for each trade
        df["risk"] = abs(df["entry"] - df["stop"])
        df["reward"] = abs(df["exit"] - df["entry"])
        df["rr_ratio"] = df["reward"] / df["risk"].replace(0, 1)  # Avoid division by zero
        avg_rr = df["rr_ratio"].mean()
        
        # Profit factor
        gross_profit = df[df["profit_loss"] > 0]["profit_loss"].sum() if winning_trades > 0 else 0
        gross_loss = abs(df[df["profit_loss"] < 0]["profit_loss"].sum()) if losing_trades > 0 else 1
        profit_factor = gross_profit / gross_loss if gross_loss > 0 else 0
        
        # By symbol
        symbol_stats = df.groupby("symbol").agg({
            "profit_loss": ["count", "sum", "mean"],
            "rr_ratio": "mean"
        }).round(2)
        
        # By direction
        direction_stats = df.groupby("direction").agg({
            "profit_loss": ["count", "sum", "mean"],
            "rr_ratio": "mean"
        }).round(2)
        
        analytics = {
            "summary": {
                "total_trades": int(total_trades),
                "winning_trades": int(winning_trades),
                "losing_trades": int(losing_trades),
                "win_rate_percent": round(win_rate, 2),
                "total_profit_loss": round(total_profit, 2),
                "average_profit_loss": round(avg_profit, 2),
                "average_win": round(avg_win, 2),
                "average_loss": round(avg_loss, 2),
                "average_rr_ratio": round(avg_rr, 2),
                "profit_factor": round(profit_factor, 2)
            },
            "by_symbol": symbol_stats.to_dict(),
            "by_direction": direction_stats.to_dict(),
            "trades": df.to_dict(orient="records")
        }
        
        logger.info(f"Processed trade journal: {total_trades} trades analyzed")
        return analytics
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error processing trade journal: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Error processing file: {str(e)}")


@app.get("/", response_class=HTMLResponse)
async def root():
    """Serve the frontend demo page."""
    html_path = os.path.join(static_dir, "index.html")
    if os.path.exists(html_path):
        with open(html_path, "r") as f:
            return f.read()
    return """
    <html>
        <head><title>Trade Compare Agent</title></head>
        <body>
            <h1>Trade Compare Agent API</h1>
            <p>API is running. Visit <a href="/static/index.html">/static/index.html</a> for the demo frontend.</p>
            <p>API docs: <a href="/docs">/docs</a></p>
        </body>
    </html>
    """


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)

