# cli-anything-firstrade

Command-line interface for Firstrade brokerage. Trade stocks, view portfolio,
manage orders — all from the terminal. Supports local, remote, and cloud operation.

## Quick Start

```bash
# Interactive REPL
firstrade

# One-shot commands
firstrade portfolio
firstrade positions
firstrade trade buy AAPL 10
firstrade quote TSLA
firstrade orders
firstrade balances
firstrade history
```

## Remote / Cloud Server

```bash
# Connect to remote bb-browser daemon
BB_HOST=myserver.com firstrade portfolio

# Or use CLI flags
firstrade --host myserver.com --port 19824 portfolio
```

## Commands

| Command | Description |
|---------|-------------|
| `login` | Log in or check auth status |
| `portfolio` | Portfolio summary |
| `positions` | Current stock positions |
| `orders` | Open and recent orders |
| `balances` | Account balances and buying power |
| `history` | Transaction history |
| `trade buy SYMBOL QTY` | Buy shares |
| `trade sell SYMBOL QTY` | Sell shares |
| `quote SYMBOL` | Get stock quote |
| `cancel-order ID` | Cancel an order |
| `browser open URL` | Navigate browser |
| `browser screenshot` | Take screenshot |
| `browser eval JS` | Run JavaScript |
| `config` | Show configuration |

## Architecture

```
CLI (Python/Click) → bb-browser CLI → bb-browser daemon (CDP) → Chrome
                                          ↕
                                    Local / Remote / Cloud
```

## Requirements

- Python 3.10+
- bb-browser (`npm install -g bb-browser`)
- Chrome browser (local or remote)
