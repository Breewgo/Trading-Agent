"""
Position Sizer Module

Calculates position sizes based on fixed-risk percentage of account equity.
"""

import os
import logging
from typing import Optional
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)


class PositionSizer:
    """Calculates position sizes based on risk management rules."""
    
    def __init__(self, account_equity: Optional[float] = None):
        """
        Initialize PositionSizer with account equity.
        
        Args:
            account_equity: Account equity in dollars. If None, reads from env.
        """
        if account_equity is None:
            equity_str = os.getenv("ACCOUNT_EQUITY", "100000")
            try:
                self.account_equity = float(equity_str)
            except ValueError:
                logger.warning(f"Invalid ACCOUNT_EQUITY '{equity_str}', using default 100000")
                self.account_equity = 100000.0
        else:
            self.account_equity = account_equity
    
    def calculate_position_size(
        self,
        entry_price: float,
        stop_loss: float,
        risk_percent: float,
        direction: str = "long"
    ) -> dict:
        """
        Calculate position size based on fixed-risk percentage.
        
        Args:
            entry_price: Entry price per share/contract
            stop_loss: Stop loss price per share/contract
            direction: "long" or "short"
            risk_percent: Percentage of account equity to risk (e.g., 2.0 for 2%)
            
        Returns:
            Dictionary with position size details:
            {
                "risk_amount": dollar amount at risk,
                "risk_per_share": dollar risk per share,
                "position_size_shares": number of shares/contracts,
                "position_value": total position value,
                "account_equity": account equity used
            }
        """
        # Calculate risk per share
        if direction.lower() == "long":
            risk_per_share = entry_price - stop_loss
        else:  # short
            risk_per_share = stop_loss - entry_price
        
        if risk_per_share <= 0:
            logger.warning(f"Invalid risk per share: {risk_per_share}")
            return {
                "risk_amount": 0.0,
                "risk_per_share": 0.0,
                "position_size_shares": 0,
                "position_value": 0.0,
                "account_equity": self.account_equity,
                "error": "Invalid stop loss: stop must be below entry for long, above entry for short"
            }
        
        # Calculate dollar amount to risk
        risk_amount = self.account_equity * (risk_percent / 100.0)
        
        # Calculate number of shares
        position_size_shares = int(risk_amount / risk_per_share)
        
        # Calculate total position value
        position_value = position_size_shares * entry_price
        
        logger.info(
            f"Position sizing: Risk ${risk_amount:.2f} ({risk_percent}%), "
            f"Size: {position_size_shares} shares, Value: ${position_value:.2f}"
        )
        
        return {
            "risk_amount": round(risk_amount, 2),
            "risk_per_share": round(risk_per_share, 2),
            "position_size_shares": position_size_shares,
            "position_value": round(position_value, 2),
            "account_equity": self.account_equity,
            "risk_percent": risk_percent
        }
    
    def calculate_from_size(
        self,
        entry_price: float,
        stop_loss: float,
        position_size_shares: int,
        direction: str = "long"
    ) -> dict:
        """
        Calculate risk metrics from a given position size.
        
        Args:
            entry_price: Entry price per share/contract
            stop_loss: Stop loss price per share/contract
            position_size_shares: Number of shares/contracts
            direction: "long" or "short"
            
        Returns:
            Dictionary with risk metrics
        """
        # Calculate risk per share
        if direction.lower() == "long":
            risk_per_share = entry_price - stop_loss
        else:  # short
            risk_per_share = stop_loss - entry_price
        
        if risk_per_share <= 0:
            return {
                "risk_amount": 0.0,
                "risk_per_share": 0.0,
                "risk_percent": 0.0,
                "position_value": 0.0,
                "account_equity": self.account_equity,
                "error": "Invalid stop loss"
            }
        
        # Calculate total risk
        risk_amount = position_size_shares * risk_per_share
        risk_percent = (risk_amount / self.account_equity) * 100.0
        position_value = position_size_shares * entry_price
        
        return {
            "risk_amount": round(risk_amount, 2),
            "risk_per_share": round(risk_per_share, 2),
            "risk_percent": round(risk_percent, 2),
            "position_size_shares": position_size_shares,
            "position_value": round(position_value, 2),
            "account_equity": self.account_equity
        }

