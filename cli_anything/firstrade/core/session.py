"""Session state for Firstrade CLI.

Tracks authentication state, current view, and account context.
"""

from dataclasses import dataclass, field
from typing import Optional


@dataclass
class Session:
    """Firstrade session state."""

    authenticated: bool = False
    current_url: str = ""
    current_view: str = "home"  # home, positions, orders, balances, trade, history
    account_id: str = ""
    account_name: str = ""

    # Connection
    bb_host: str = "127.0.0.1"
    bb_port: str = "19824"

    def set_url(self, url: str) -> None:
        self.current_url = url

    def set_authenticated(self, account_id: str = "", name: str = "") -> None:
        self.authenticated = True
        self.account_id = account_id
        self.account_name = name

    def status(self) -> dict:
        return {
            "authenticated": self.authenticated,
            "current_url": self.current_url or "(none)",
            "current_view": self.current_view,
            "account_id": self.account_id or "(unknown)",
            "account_name": self.account_name or "(unknown)",
            "backend": f"{self.bb_host}:{self.bb_port}",
        }
