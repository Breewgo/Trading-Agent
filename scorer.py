"""
Trade Scorer Module

Computes multiple scoring metrics for trade ideas including:
- Risk:Reward ratio
- Trend alignment (EMA-based)
- Volatility score
- Risk positioning (ATR-based stops)
- Probability score
"""

import logging
from typing import Dict, Any, Optional
from dataclasses import dataclass

import pandas as pd
import numpy as np
from ta.trend import EMAIndicator
from ta.momentum import RSIIndicator
from ta.volatility import AverageTrueRange

logger = logging.getLogger(__name__)


@dataclass
class TradeScore:
    """Container for trade scoring results."""
    rr_score: float
    trend_score: float
    vol_score: float
    risk_positioning_score: float
    probability_score: float
    final_score: float
    explanation: str


class TradeScorer:
    """Scores trade ideas based on multiple technical and risk metrics."""
    
    def __init__(
        self,
        rr_weight: float = 0.25,
        trend_weight: float = 0.25,
        vol_weight: float = 0.15,
        risk_pos_weight: float = 0.20,
        prob_weight: float = 0.15
    ):
        """
        Initialize the TradeScorer with configurable weights.
        
        Args:
            rr_weight: Weight for risk:reward score
            trend_weight: Weight for trend alignment score
            vol_weight: Weight for volatility score
            risk_pos_weight: Weight for risk positioning score
            prob_weight: Weight for probability score
        """
        self.weights = {
            "rr": rr_weight,
            "trend": trend_weight,
            "vol": vol_weight,
            "risk_pos": risk_pos_weight,
            "prob": prob_weight
        }
        
        # Normalize weights to sum to 1.0
        total = sum(self.weights.values())
        if total > 0:
            self.weights = {k: v / total for k, v in self.weights.items()}
    
    def score_trade(
        self,
        entry_price: float,
        stop_loss: float,
        take_profit: float,
        direction: str,
        ohlcv_data: pd.DataFrame,
        current_price: Optional[float] = None
    ) -> TradeScore:
        """
        Score a trade idea based on multiple factors.
        
        Args:
            entry_price: Entry price (use current_price if None)
            stop_loss: Stop loss price
            take_profit: Take profit price
            direction: "long" or "short"
            ohlcv_data: DataFrame with OHLCV data
            current_price: Current market price (optional)
            
        Returns:
            TradeScore object with all scores and explanation
        """
        if ohlcv_data is None or ohlcv_data.empty:
            logger.warning("No OHLCV data provided, returning default scores")
            return self._default_score("No price data available")
        
        # Use current price if entry_price is None
        if entry_price is None:
            if current_price is not None:
                entry_price = current_price
            else:
                entry_price = float(ohlcv_data["Close"].iloc[-1])
        
        # Validate direction
        direction = direction.lower()
        if direction not in ["long", "short"]:
            logger.warning(f"Invalid direction '{direction}', defaulting to 'long'")
            direction = "long"
        
        # Calculate component scores
        rr_score = self._calculate_rr_score(entry_price, stop_loss, take_profit, direction)
        trend_score = self._calculate_trend_score(ohlcv_data, direction)
        vol_score = self._calculate_vol_score(ohlcv_data)
        risk_pos_score = self._calculate_risk_positioning_score(
            entry_price, stop_loss, ohlcv_data, direction
        )
        prob_score = self._calculate_probability_score(
            rr_score, trend_score, vol_score, risk_pos_score
        )
        
        # Calculate final weighted score
        final_score = (
            rr_score * self.weights["rr"] +
            trend_score * self.weights["trend"] +
            vol_score * self.weights["vol"] +
            risk_pos_score * self.weights["risk_pos"] +
            prob_score * self.weights["prob"]
        )
        
        # Generate explanation
        explanation = self._generate_explanation(
            entry_price, stop_loss, take_profit, direction,
            rr_score, trend_score, vol_score, risk_pos_score, prob_score, final_score
        )
        
        return TradeScore(
            rr_score=rr_score,
            trend_score=trend_score,
            vol_score=vol_score,
            risk_positioning_score=risk_pos_score,
            probability_score=prob_score,
            final_score=final_score,
            explanation=explanation
        )
    
    def _calculate_rr_score(
        self, 
        entry: float, 
        stop: float, 
        target: float, 
        direction: str
    ) -> float:
        """
        Calculate Risk:Reward ratio score.
        
        Higher R:R ratios get higher scores (normalized 0-1).
        """
        if direction == "long":
            risk = entry - stop
            reward = target - entry
        else:  # short
            risk = stop - entry
            reward = entry - target
        
        if risk <= 0:
            return 0.0
        
        rr_ratio = reward / risk
        
        # Normalize: R:R of 1.0 = 0.5, R:R of 3.0+ = 1.0, R:R < 0.5 = 0.0
        if rr_ratio >= 3.0:
            return 1.0
        elif rr_ratio >= 1.0:
            return 0.5 + (rr_ratio - 1.0) / 4.0  # Linear from 1.0 to 3.0
        elif rr_ratio >= 0.5:
            return rr_ratio  # Linear from 0.5 to 1.0
        else:
            return 0.0
    
    def _calculate_trend_score(
        self, 
        ohlcv_data: pd.DataFrame, 
        direction: str
    ) -> float:
        """
        Calculate trend alignment score based on EMA crossovers and slopes.
        
        Uses EMA(50) and EMA(200) to determine trend direction and strength.
        """
        try:
            close = ohlcv_data["Close"]
            
            # Calculate EMAs
            ema_50 = EMAIndicator(close=close, window=50).ema_indicator()
            ema_200 = EMAIndicator(close=close, window=200).ema_indicator()
            
            if len(ema_50) < 2 or len(ema_200) < 2:
                return 0.5  # Neutral if not enough data
            
            # Get latest values
            ema_50_current = ema_50.iloc[-1]
            ema_200_current = ema_200.iloc[-1]
            ema_50_prev = ema_50.iloc[-2] if len(ema_50) > 1 else ema_50_current
            ema_200_prev = ema_200.iloc[-2] if len(ema_200) > 1 else ema_200_current
            
            score = 0.5  # Start neutral
            
            # Check EMA alignment
            if direction == "long":
                # Bullish: EMA50 > EMA200
                if ema_50_current > ema_200_current:
                    score += 0.3
                # EMA50 above price (strong bullish)
                if ema_50_current > close.iloc[-1]:
                    score += 0.1
                # Upward slope
                if ema_50_current > ema_50_prev:
                    score += 0.1
            else:  # short
                # Bearish: EMA50 < EMA200
                if ema_50_current < ema_200_current:
                    score += 0.3
                # EMA50 below price (strong bearish)
                if ema_50_current < close.iloc[-1]:
                    score += 0.1
                # Downward slope
                if ema_50_current < ema_50_prev:
                    score += 0.1
            
            return min(1.0, max(0.0, score))
            
        except Exception as e:
            logger.error(f"Error calculating trend score: {e}")
            return 0.5
    
    def _calculate_vol_score(self, ohlcv_data: pd.DataFrame) -> float:
        """
        Calculate volatility score.
        
        Lower volatility (more stable) gets higher score, but very low volatility
        can also be penalized (lack of movement opportunity).
        """
        try:
            # Calculate ATR
            atr = AverageTrueRange(
                high=ohlcv_data["High"],
                low=ohlcv_data["Low"],
                close=ohlcv_data["Close"],
                window=14
            ).average_true_range()
            
            if atr.empty:
                return 0.5
            
            current_atr = atr.iloc[-1]
            current_price = ohlcv_data["Close"].iloc[-1]
            
            # ATR as percentage of price
            atr_pct = (current_atr / current_price) * 100
            
            # Optimal range: 1-3% ATR (score = 1.0)
            # Too low (<0.5%): score = 0.3 (no movement)
            # Too high (>5%): score = 0.3 (too volatile)
            if 1.0 <= atr_pct <= 3.0:
                return 1.0
            elif atr_pct < 0.5:
                return 0.3
            elif atr_pct > 5.0:
                return 0.3
            elif atr_pct < 1.0:
                # Linear from 0.3 to 1.0
                return 0.3 + (atr_pct - 0.5) * (0.7 / 0.5)
            else:  # 3.0 < atr_pct <= 5.0
                # Linear from 1.0 to 0.3
                return 1.0 - (atr_pct - 3.0) * (0.7 / 2.0)
                
        except Exception as e:
            logger.error(f"Error calculating volatility score: {e}")
            return 0.5
    
    def _calculate_risk_positioning_score(
        self,
        entry: float,
        stop: float,
        ohlcv_data: pd.DataFrame,
        direction: str
    ) -> float:
        """
        Calculate risk positioning score based on stop distance relative to ATR.
        
        Stops that are too tight (relative to volatility) get penalized.
        """
        try:
            # Calculate ATR
            atr = AverageTrueRange(
                high=ohlcv_data["High"],
                low=ohlcv_data["Low"],
                close=ohlcv_data["Close"],
                window=14
            ).average_true_range()
            
            if atr.empty:
                return 0.5
            
            current_atr = atr.iloc[-1]
            
            # Calculate stop distance
            if direction == "long":
                stop_distance = entry - stop
            else:  # short
                stop_distance = stop - entry
            
            if stop_distance <= 0:
                return 0.0
            
            # Stop should be at least 1x ATR, optimal is 1.5-2x ATR
            atr_multiple = stop_distance / current_atr
            
            if 1.5 <= atr_multiple <= 2.0:
                return 1.0
            elif atr_multiple >= 1.0:
                # Between 1.0 and 1.5 ATR
                return 0.5 + (atr_multiple - 1.0) * (0.5 / 0.5)
            elif atr_multiple >= 0.5:
                # Between 0.5 and 1.0 ATR (too tight)
                return atr_multiple
            else:
                # Less than 0.5 ATR (very tight, high risk)
                return 0.0
                
        except Exception as e:
            logger.error(f"Error calculating risk positioning score: {e}")
            return 0.5
    
    def _calculate_probability_score(
        self,
        rr_score: float,
        trend_score: float,
        vol_score: float,
        risk_pos_score: float
    ) -> float:
        """
        Calculate overall probability score as a heuristic combination.
        
        This is a simple weighted average of other scores.
        """
        return (
            rr_score * 0.3 +
            trend_score * 0.4 +
            vol_score * 0.15 +
            risk_pos_score * 0.15
        )
    
    def _generate_explanation(
        self,
        entry: float,
        stop: float,
        target: float,
        direction: str,
        rr_score: float,
        trend_score: float,
        vol_score: float,
        risk_pos_score: float,
        prob_score: float,
        final_score: float
    ) -> str:
        """Generate human-readable explanation of the trade score."""
        # Calculate R:R
        if direction == "long":
            risk = entry - stop
            reward = target - entry
        else:
            risk = stop - entry
            reward = entry - target
        
        rr_ratio = reward / risk if risk > 0 else 0
        
        explanation = f"""
Trade Analysis ({direction.upper()}):
- Entry: ${entry:.2f}, Stop: ${stop:.2f}, Target: ${target:.2f}
- Risk:Reward Ratio: {rr_ratio:.2f}:1
- Component Scores:
  * R:R Score: {rr_score:.2f}/1.0
  * Trend Score: {trend_score:.2f}/1.0
  * Volatility Score: {vol_score:.2f}/1.0
  * Risk Positioning Score: {risk_pos_score:.2f}/1.0
  * Probability Score: {prob_score:.2f}/1.0
- Final Score: {final_score:.2f}/1.0
"""
        
        # Add qualitative assessment
        if final_score >= 0.75:
            explanation += "Assessment: EXCELLENT - Strong trade setup with favorable risk/reward and trend alignment."
        elif final_score >= 0.60:
            explanation += "Assessment: GOOD - Solid trade with acceptable risk parameters."
        elif final_score >= 0.45:
            explanation += "Assessment: FAIR - Trade has some merit but consider improvements."
        else:
            explanation += "Assessment: POOR - Trade has significant weaknesses, consider alternatives."
        
        return explanation.strip()
    
    def _default_score(self, reason: str) -> TradeScore:
        """Return a default neutral score when data is unavailable."""
        return TradeScore(
            rr_score=0.5,
            trend_score=0.5,
            vol_score=0.5,
            risk_positioning_score=0.5,
            probability_score=0.5,
            final_score=0.5,
            explanation=f"Default score: {reason}"
        )

