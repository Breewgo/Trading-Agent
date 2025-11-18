# Trade Compare Agent

A comprehensive Trade Comparison & Scoring Agent that accepts two trade ideas and returns a scored comparison with a recommended winner. Built with FastAPI, featuring live price fetching, technical analysis, and position sizing.

## Features

- **Trade Comparison**: Compare two trade ideas side-by-side with detailed scoring
- **Multi-Factor Scoring**: 
  - Risk:Reward ratio analysis
  - Trend alignment (EMA-based)
  - Volatility assessment
  - Risk positioning (ATR-based stops)
  - Probability scoring
- **Price Data**: Supports Alpha Vantage API with yfinance fallback
- **Position Sizing**: Fixed-risk position sizing based on account equity
- **Trade Journal Analytics**: Upload CSV trade journals for performance analysis
- **Web Interface**: Beautiful, modern frontend for easy trade comparison

## Project Structure

```
trade-compare-agent/
├── app.py                 # FastAPI application with routes
├── data_fetcher.py        # Price fetching module (Alpha Vantage + yfinance)
├── scorer.py              # Trade scoring module
├── position_sizer.py      # Position sizing calculations
├── test_scorer.py         # Unit tests
├── sample_trades.csv      # Example trade journal data
├── requirements.txt       # Python dependencies
├── static/
│   └── index.html         # Frontend demo interface
└── README.md              # This file
```

## Setup Instructions

### 1. Prerequisites

- Python 3.11 or higher
- pip (Python package manager)

### 2. Installation

1. Clone or download this repository:
```bash
cd Trading-Agent
```

2. Create a virtual environment (recommended):
```bash
python3 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

3. Install dependencies:
```bash
pip install -r requirements.txt
```

### 3. Environment Variables

Create a `.env` file in the project root (or copy from `.env.example` if available):

```env
# Alpha Vantage API Key (optional - will use yfinance fallback if not provided)
ALPHAVANTAGE_API_KEY=your_api_key_here

# Account equity for position sizing calculations
ACCOUNT_EQUITY=100000
```

**Getting an Alpha Vantage API Key (Optional):**
1. Visit https://www.alphavantage.co/support/#api-key
2. Sign up for a free API key
3. Add it to your `.env` file

**Note:** If you don't provide an API key, the system will automatically use yfinance as a fallback for price data.

### 4. Run the Application

Start the FastAPI server:

```bash
python app.py
```

Or using uvicorn directly:

```bash
uvicorn app:app --reload --host 0.0.0.0 --port 8000
```

The API will be available at:
- API: http://localhost:8000
- Frontend: http://localhost:8000/static/index.html
- API Documentation: http://localhost:8000/docs
- Interactive API: http://localhost:8000/redoc

## Usage

### Web Interface

1. Open http://localhost:8000/static/index.html in your browser
2. Enter a stock symbol (e.g., "AAPL")
3. Fill in details for Trade A and Trade B:
   - Entry price (leave empty to use current price)
   - Stop loss
   - Take profit
   - Direction (long/short)
   - Optional: Risk percentage
4. Click "Compare Trades"
5. View the scored comparison and recommendation

### API Endpoints

#### POST /compare

Compare two trade ideas and get scored results.

**Request Body:**
```json
{
  "symbol": "AAPL",
  "tradeA": {
    "entry_price": 150.0,
    "stop_loss": 145.0,
    "take_profit": 165.0,
    "direction": "long",
    "timeframe": "1d",
    "risk_percent": 2.0
  },
  "tradeB": {
    "entry_price": 150.0,
    "stop_loss": 148.0,
    "take_profit": 160.0,
    "direction": "long",
    "timeframe": "1d",
    "risk_percent": 2.0
  },
  "mode": "live"
}
```

**Response:**
```json
{
  "symbol": "AAPL",
  "current_price": 150.25,
  "tradeA_score": {
    "entry_price": 150.0,
    "stop_loss": 145.0,
    "take_profit": 165.0,
    "direction": "long",
    "rr_score": 0.85,
    "trend_score": 0.72,
    "vol_score": 0.68,
    "risk_positioning_score": 0.75,
    "probability_score": 0.75,
    "final_score": 0.75,
    "explanation": "...",
    "position_sizing": {...}
  },
  "tradeB_score": {...},
  "winner": "Trade A",
  "recommendation": "..."
}
```

#### POST /upload_journal

Upload a CSV trade journal for analytics.

**CSV Format:**
```csv
date,symbol,entry,exit,stop,profit_loss,direction
2024-01-15,AAPL,150.25,155.50,148.00,5.25,long
2024-01-16,MSFT,380.00,375.20,385.00,-4.80,long
...
```

**Response:**
```json
{
  "summary": {
    "total_trades": 20,
    "winning_trades": 12,
    "losing_trades": 8,
    "win_rate_percent": 60.0,
    "total_profit_loss": 45.50,
    "average_profit_loss": 2.28,
    "average_rr_ratio": 2.15,
    "profit_factor": 1.85
  },
  "by_symbol": {...},
  "by_direction": {...},
  "trades": [...]
}
```

#### GET /health

Health check endpoint.

**Response:**
```json
{
  "status": "healthy",
  "timestamp": "2024-01-15T10:30:00",
  "service": "trade-compare-agent"
}
```

## Scoring Methodology

The trade scorer evaluates trades across multiple dimensions:

1. **R:R Score (25% weight)**: Based on risk:reward ratio
   - 3:1+ R:R = 1.0
   - 1:1 R:R = 0.5
   - <0.5:1 R:R = 0.0

2. **Trend Score (25% weight)**: EMA alignment and slope
   - EMA(50) vs EMA(200) alignment
   - Price position relative to EMAs
   - EMA slope direction

3. **Volatility Score (15% weight)**: ATR-based volatility assessment
   - Optimal: 1-3% ATR (score = 1.0)
   - Too low/high volatility penalized

4. **Risk Positioning Score (20% weight)**: Stop distance relative to ATR
   - Optimal: 1.5-2x ATR stop distance
   - Too tight stops penalized

5. **Probability Score (15% weight)**: Heuristic combination of above factors

**Final Score**: Weighted sum of all component scores (0.0 to 1.0)

## Running Tests

Run the unit tests:

```bash
python -m pytest test_scorer.py -v
```

Or using unittest:

```bash
python test_scorer.py
```

## Example Data

The `sample_trades.csv` file contains example trade journal data with 20 sample trades across different symbols and directions.

## Extending the Project

### Adding New Scoring Factors

1. Add a new scoring method in `scorer.py`:
```python
def _calculate_custom_score(self, ...) -> float:
    # Your scoring logic
    return score
```

2. Add it to the `score_trade` method
3. Update weights in the `__init__` method

### Adding New Data Sources

1. Extend `PriceFetcher` in `data_fetcher.py`
2. Add a new method following the existing pattern
3. Update `get_current_price` or `get_ohlcv` to use the new source

### Customizing Position Sizing

Modify `position_sizer.py` to implement different position sizing strategies (e.g., Kelly Criterion, volatility-based sizing).

## Troubleshooting

### Price Data Not Loading

- Check your internet connection
- Verify the symbol is valid
- If using Alpha Vantage, check API key is correct
- System will automatically fallback to yfinance

### Import Errors

- Ensure virtual environment is activated
- Run `pip install -r requirements.txt` again
- Check Python version: `python --version` (should be 3.11+)

### Port Already in Use

Change the port in `app.py` or use:
```bash
uvicorn app:app --port 8001
```

## License

This project is provided as-is for educational purposes.

## Contributing

Feel free to extend this project with:
- Additional technical indicators
- More sophisticated scoring algorithms
- Additional data sources
- Enhanced frontend features
- More comprehensive tests

## Notes

- The scoring system is designed to be educational and should not be the sole basis for trading decisions
- Always practice proper risk management
- Past performance does not guarantee future results
- This tool is for educational purposes only

