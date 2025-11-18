"""
Unit tests for the Trade Scorer module.
"""

import unittest
import pandas as pd
import numpy as np
from scorer import TradeScorer


class TestTradeScorer(unittest.TestCase):
    """Test cases for TradeScorer class."""
    
    def setUp(self):
        """Set up test fixtures."""
        self.scorer = TradeScorer()
        
        # Create sample OHLCV data
        dates = pd.date_range(start='2024-01-01', periods=250, freq='D')
        np.random.seed(42)
        
        # Generate realistic price data
        base_price = 150.0
        prices = []
        for i in range(250):
            change = np.random.normal(0, 2)
            base_price += change
            prices.append(base_price)
        
        self.sample_data = pd.DataFrame({
            'Open': prices,
            'High': [p + abs(np.random.normal(0, 1)) for p in prices],
            'Low': [p - abs(np.random.normal(0, 1)) for p in prices],
            'Close': prices,
            'Volume': [np.random.randint(1000000, 10000000) for _ in range(250)]
        }, index=dates)
        
        # Ensure High >= Close >= Low
        self.sample_data['High'] = self.sample_data[['High', 'Close']].max(axis=1)
        self.sample_data['Low'] = self.sample_data[['Low', 'Close']].min(axis=1)
    
    def test_rr_score_calculation(self):
        """Test R:R score calculation."""
        # Test excellent R:R (3:1)
        entry = 150.0
        stop = 145.0
        target = 165.0
        score = self.scorer._calculate_rr_score(entry, stop, target, "long")
        self.assertGreater(score, 0.8, "3:1 R:R should score high")
        
        # Test poor R:R (0.5:1)
        target = 147.5
        score = self.scorer._calculate_rr_score(entry, stop, target, "long")
        self.assertLess(score, 0.5, "0.5:1 R:R should score low")
        
        # Test short direction
        entry = 150.0
        stop = 155.0
        target = 135.0
        score = self.scorer._calculate_rr_score(entry, stop, target, "short")
        self.assertGreater(score, 0.8, "3:1 R:R for short should score high")
    
    def test_trend_score_calculation(self):
        """Test trend score calculation."""
        # Create bullish trend data
        dates = pd.date_range(start='2024-01-01', periods=250, freq='D')
        bullish_prices = [100 + i * 0.5 + np.random.normal(0, 1) for i in range(250)]
        
        bullish_data = pd.DataFrame({
            'Open': bullish_prices,
            'High': [p + 1 for p in bullish_prices],
            'Low': [p - 1 for p in bullish_prices],
            'Close': bullish_prices,
            'Volume': [1000000] * 250
        }, index=dates)
        
        score_long = self.scorer._calculate_trend_score(bullish_data, "long")
        score_short = self.scorer._calculate_trend_score(bullish_data, "short")
        
        self.assertGreater(score_long, 0.5, "Long should score higher in bullish trend")
        self.assertLess(score_short, score_long, "Short should score lower in bullish trend")
    
    def test_vol_score_calculation(self):
        """Test volatility score calculation."""
        # Create low volatility data
        dates = pd.date_range(start='2024-01-01', periods=250, freq='D')
        low_vol_prices = [150.0 + np.random.normal(0, 0.5) for _ in range(250)]
        
        low_vol_data = pd.DataFrame({
            'Open': low_vol_prices,
            'High': [p + 0.3 for p in low_vol_prices],
            'Low': [p - 0.3 for p in low_vol_prices],
            'Close': low_vol_prices,
            'Volume': [1000000] * 250
        }, index=dates)
        
        score = self.scorer._calculate_vol_score(low_vol_data)
        self.assertIsInstance(score, float)
        self.assertGreaterEqual(score, 0.0)
        self.assertLessEqual(score, 1.0)
    
    def test_risk_positioning_score(self):
        """Test risk positioning score calculation."""
        entry = 150.0
        stop = 145.0  # 5 point stop
        
        score = self.scorer._calculate_risk_positioning_score(
            entry, stop, self.sample_data, "long"
        )
        
        self.assertIsInstance(score, float)
        self.assertGreaterEqual(score, 0.0)
        self.assertLessEqual(score, 1.0)
    
    def test_full_trade_scoring(self):
        """Test complete trade scoring."""
        entry = 150.0
        stop = 145.0
        target = 165.0
        
        result = self.scorer.score_trade(
            entry_price=entry,
            stop_loss=stop,
            take_profit=target,
            direction="long",
            ohlcv_data=self.sample_data
        )
        
        # Check all scores are present
        self.assertIsNotNone(result.rr_score)
        self.assertIsNotNone(result.trend_score)
        self.assertIsNotNone(result.vol_score)
        self.assertIsNotNone(result.risk_positioning_score)
        self.assertIsNotNone(result.probability_score)
        self.assertIsNotNone(result.final_score)
        self.assertIsNotNone(result.explanation)
        
        # Check scores are in valid range
        for score in [result.rr_score, result.trend_score, result.vol_score,
                     result.risk_positioning_score, result.probability_score, result.final_score]:
            self.assertGreaterEqual(score, 0.0)
            self.assertLessEqual(score, 1.0)
        
        # Check explanation is a string
        self.assertIsInstance(result.explanation, str)
        self.assertGreater(len(result.explanation), 0)
    
    def test_scoring_with_none_entry(self):
        """Test scoring when entry_price is None (uses current price)."""
        current_price = float(self.sample_data["Close"].iloc[-1])
        
        result = self.scorer.score_trade(
            entry_price=None,
            stop_loss=current_price - 5.0,
            take_profit=current_price + 10.0,
            direction="long",
            ohlcv_data=self.sample_data,
            current_price=current_price
        )
        
        self.assertIsNotNone(result.final_score)
        self.assertGreaterEqual(result.final_score, 0.0)
        self.assertLessEqual(result.final_score, 1.0)
    
    def test_scoring_with_empty_data(self):
        """Test scoring with empty OHLCV data (should return default)."""
        empty_data = pd.DataFrame()
        
        result = self.scorer.score_trade(
            entry_price=150.0,
            stop_loss=145.0,
            take_profit=165.0,
            direction="long",
            ohlcv_data=empty_data
        )
        
        # Should return default scores
        self.assertEqual(result.final_score, 0.5)
        self.assertIn("No price data", result.explanation)
    
    def test_short_trade_scoring(self):
        """Test scoring for short trades."""
        entry = 150.0
        stop = 155.0
        target = 135.0
        
        result = self.scorer.score_trade(
            entry_price=entry,
            stop_loss=stop,
            take_profit=target,
            direction="short",
            ohlcv_data=self.sample_data
        )
        
        self.assertIsNotNone(result.final_score)
        self.assertGreaterEqual(result.final_score, 0.0)
        self.assertLessEqual(result.final_score, 1.0)
        self.assertIn("SHORT", result.explanation.upper())


if __name__ == '__main__':
    unittest.main()

