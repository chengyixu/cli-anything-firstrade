#!/usr/bin/env python3
"""Firstrade CLI — Command-line interface for Firstrade brokerage.

Built with CLI-Anything methodology, powered by bb-browser (CDP).
Supports local, remote, and headless/cloud operation.

Usage:
    # One-shot commands
    firstrade portfolio
    firstrade positions
    firstrade trade buy AAPL 10
    firstrade quote TSLA
    firstrade orders
    firstrade balances

    # Remote / cloud server
    BB_HOST=myserver.com firstrade portfolio

    # Interactive REPL
    firstrade
"""

import sys
import json
import shlex
import click
from typing import Optional

from cli_anything.firstrade.core.session import Session
from cli_anything.firstrade.core import selectors as sel
from cli_anything.firstrade.utils import bb_backend as bb

# Global state
_session: Optional[Session] = None
_json_output = False
_repl_mode = False


def get_session() -> Session:
    global _session
    if _session is None:
        _session = Session()
    return _session


def output(data, message: str = ""):
    if _json_output:
        click.echo(json.dumps(data, indent=2, default=str))
    else:
        if message:
            click.echo(message)
        if isinstance(data, dict):
            _print_dict(data)
        elif isinstance(data, list):
            _print_list(data)
        else:
            click.echo(str(data))


def _print_dict(d: dict, indent: int = 0):
    prefix = "  " * indent
    for k, v in d.items():
        if isinstance(v, dict):
            click.echo(f"{prefix}{k}:")
            _print_dict(v, indent + 1)
        elif isinstance(v, list):
            click.echo(f"{prefix}{k}:")
            _print_list(v, indent + 1)
        else:
            click.echo(f"{prefix}{k}: {v}")


def _print_list(items: list, indent: int = 0):
    prefix = "  " * indent
    for i, item in enumerate(items):
        if isinstance(item, dict):
            click.echo(f"{prefix}[{i}]")
            _print_dict(item, indent + 1)
        else:
            click.echo(f"{prefix}- {item}")


def handle_error(func):
    def wrapper(*args, **kwargs):
        try:
            return func(*args, **kwargs)
        except RuntimeError as e:
            if _json_output:
                click.echo(json.dumps({"error": str(e), "type": "runtime_error"}))
            else:
                click.echo(f"Error: {e}", err=True)
            if not _repl_mode:
                sys.exit(1)
        except (ValueError, IndexError) as e:
            if _json_output:
                click.echo(json.dumps({"error": str(e), "type": type(e).__name__}))
            else:
                click.echo(f"Error: {e}", err=True)
            if not _repl_mode:
                sys.exit(1)
    wrapper.__name__ = func.__name__
    wrapper.__doc__ = func.__doc__
    return wrapper


def _ensure_on_firstrade():
    """Navigate to Firstrade if not already there."""
    sess = get_session()
    if not sess.current_url or "firstrade.com" not in sess.current_url:
        bb.navigate(sel.HOME_URL)
        sess.set_url(sel.HOME_URL)


def _navigate_to(url: str, view: str):
    """Navigate to a specific Firstrade page."""
    sess = get_session()
    bb.navigate(url)
    sess.set_url(url)
    sess.current_view = view


def _extract_table_js(table_selector: str) -> str:
    """Generate JS to extract table data."""
    return f"""
    (() => {{
        const table = document.querySelector('{table_selector}');
        if (!table) {{
            // Try to find any table on the page
            const tables = document.querySelectorAll('table');
            if (tables.length === 0) return JSON.stringify({{error: 'No table found'}});
            const t = tables[0];
            const headers = [...t.querySelectorAll('th')].map(th => th.textContent.trim());
            const rows = [...t.querySelectorAll('tbody tr')].map(tr =>
                [...tr.querySelectorAll('td')].map(td => td.textContent.trim())
            );
            return JSON.stringify({{headers, rows, source: 'fallback'}});
        }}
        const headers = [...table.querySelectorAll('th')].map(th => th.textContent.trim());
        const rows = [...table.querySelectorAll('tbody tr')].map(tr =>
            [...tr.querySelectorAll('td')].map(td => td.textContent.trim())
        );
        return JSON.stringify({{headers, rows}});
    }})()
    """


# ── Main CLI Group ──────────────────────────────────────────────────
@click.group(invoke_without_command=True)
@click.option("--json", "use_json", is_flag=True, help="Output as JSON")
@click.option("--host", envvar="BB_HOST", default="127.0.0.1",
              help="bb-browser daemon host")
@click.option("--port", envvar="BB_PORT", default="19824",
              help="bb-browser daemon port")
@click.option("--tab", envvar="BB_TAB", default=None,
              help="Target browser tab ID")
@click.pass_context
def cli(ctx, use_json, host, port, tab):
    """Firstrade CLI — Trade stocks from the command line.

    Powered by bb-browser (CDP). Supports local, remote, and cloud operation.
    Run without a subcommand to enter interactive REPL mode.

    Environment variables:
      BB_HOST  — daemon host (default: 127.0.0.1)
      BB_PORT  — daemon port (default: 19824)
      BB_TAB   — target tab ID
    """
    global _json_output
    _json_output = use_json

    # Configure backend
    bb.configure(host=host, port=port, tab=tab or "")

    # Update session
    sess = get_session()
    sess.bb_host = host
    sess.bb_port = port

    if ctx.invoked_subcommand is None:
        ctx.invoke(repl)


# ── Auth Commands ────────────────────────────────────────────────────
@cli.command()
@click.option("--username", "-u", help="Firstrade username")
@click.option("--password", "-p", help="Firstrade password")
@click.option("--pin", help="Firstrade PIN")
@handle_error
def login(username, password, pin):
    """Log in to Firstrade (or check auth status).

    If already logged in via Chrome, just run 'login' to verify.
    Provide credentials to log in programmatically.
    """
    sess = get_session()
    bb.navigate(sel.HOME_URL)
    sess.set_url(sel.HOME_URL)

    # Check if already logged in
    result = bb.evaluate(f"""
    (() => {{
        const loginForm = document.querySelector('{sel.LOGIN_PAGE_CHECK}');
        const mainContent = document.querySelector('{sel.AUTH_CHECK}');
        if (mainContent && !loginForm) {{
            const name = document.querySelector('{sel.ACCOUNT_NAME}');
            const num = document.querySelector('{sel.ACCOUNT_NUMBER}');
            return JSON.stringify({{
                authenticated: true,
                name: name ? name.textContent.trim() : '',
                account: num ? num.textContent.trim() : ''
            }});
        }}
        return JSON.stringify({{authenticated: false}});
    }})()
    """)

    try:
        auth = json.loads(result.get("result", result.get("value", "{}")))
    except (json.JSONDecodeError, TypeError):
        auth = {"authenticated": False}

    if auth.get("authenticated"):
        sess.set_authenticated(auth.get("account", ""), auth.get("name", ""))
        output(auth, f"Logged in as {auth.get('name', 'unknown')}")
        return

    # Need to log in
    if not username:
        if _json_output:
            output({"error": "Not logged in. Provide --username and --password"})
        else:
            click.echo("Not logged in. Use: firstrade login -u USERNAME -p PASSWORD --pin PIN")
            click.echo("Or log in via Chrome first, then run: firstrade login")
        return

    bb.navigate(sel.LOGIN_URL)
    bb.wait_for(sel.LOGIN_USERNAME)
    bb.fill(sel.LOGIN_USERNAME, username)
    bb.fill(sel.LOGIN_PASSWORD, password or "")
    bb.click(sel.LOGIN_SUBMIT)

    if pin:
        try:
            bb.wait_for(sel.LOGIN_PIN, timeout=5000)
            bb.fill(sel.LOGIN_PIN, pin)
            bb.click(sel.LOGIN_SUBMIT)
        except RuntimeError:
            pass  # No PIN page — might not be required

    # Wait for main content
    try:
        bb.wait_for(sel.AUTH_CHECK, timeout=10000)
        sess.set_authenticated()
        output({"authenticated": True}, "Login successful")
    except RuntimeError:
        output({"authenticated": False, "error": "Login may have failed — check browser"},
               "Login may have failed. Check for 2FA or CAPTCHA in browser.")


# ── Portfolio Commands ───────────────────────────────────────────────
@cli.command()
@handle_error
def portfolio():
    """View portfolio summary (total value, day change)."""
    _ensure_on_firstrade()
    _navigate_to(sel.HOME_URL, "home")

    result = bb.evaluate("""
    (() => {
        const getText = (sel) => {
            const el = document.querySelector(sel);
            return el ? el.textContent.trim() : '';
        };
        // Try multiple possible selectors for Firstrade's interface
        const value = getText('.account-value, .total-value, #accountValue, .acctValue, .port-value')
            || getText('[class*="total"], [class*="value"], [class*="balance"]');
        const change = getText('.day-change, .dayChange, #dayChange, [class*="change"]');
        const pct = getText('.day-change-pct, .dayChangePct, #dayChangePct, [class*="changePct"]');
        const name = getText('.account-name, .acct-name, #accountName');
        const acctNum = getText('.account-number, .acct-number, #accountNumber');

        return JSON.stringify({
            account_name: name,
            account_number: acctNum,
            total_value: value,
            day_change: change,
            day_change_pct: pct
        });
    })()
    """)

    try:
        data = json.loads(result.get("result", result.get("value", "{}")))
    except (json.JSONDecodeError, TypeError):
        data = result
    output(data, "Portfolio Summary")


@cli.command()
@handle_error
def positions():
    """List current stock positions."""
    _navigate_to(sel.POSITIONS_URL, "positions")
    bb.wait_for("table", timeout=10000)

    result = bb.evaluate(_extract_table_js(sel.POSITIONS_TABLE))

    try:
        data = json.loads(result.get("result", result.get("value", "{}")))
    except (json.JSONDecodeError, TypeError):
        data = result

    if _json_output:
        output(data)
    else:
        headers = data.get("headers", [])
        rows = data.get("rows", [])
        if headers and rows:
            from cli_anything.firstrade.utils.repl_skin import ReplSkin
            skin = ReplSkin()
            skin.table(headers, rows)
        elif data.get("error"):
            click.echo(f"Error: {data['error']}")
        else:
            click.echo("No positions found")


@cli.command()
@handle_error
def orders():
    """List open and recent orders."""
    _navigate_to(sel.ORDERS_URL, "orders")
    bb.wait_for("table", timeout=10000)

    result = bb.evaluate(_extract_table_js(sel.ORDERS_TABLE))

    try:
        data = json.loads(result.get("result", result.get("value", "{}")))
    except (json.JSONDecodeError, TypeError):
        data = result

    if _json_output:
        output(data)
    else:
        headers = data.get("headers", [])
        rows = data.get("rows", [])
        if headers and rows:
            from cli_anything.firstrade.utils.repl_skin import ReplSkin
            skin = ReplSkin()
            skin.table(headers, rows)
        else:
            click.echo("No orders found")


@cli.command()
@handle_error
def balances():
    """View account balances and buying power."""
    _navigate_to(sel.BALANCES_URL, "balances")

    result = bb.evaluate("""
    (() => {
        const getText = (sel) => {
            const el = document.querySelector(sel);
            return el ? el.textContent.trim() : '';
        };
        // Extract all visible balance-like values
        const cash = getText('.cash-balance, #cashBalance, [class*="cash"]');
        const buying = getText('.buying-power, #buyingPower, [class*="buying"]');
        const total = getText('.total-value, #totalValue, [class*="total"]');
        const margin = getText('.margin-balance, #marginBalance, [class*="margin"]');
        const settled = getText('.settled-cash, #settledCash, [class*="settled"]');

        // Also try to extract from a table
        const tables = document.querySelectorAll('table');
        const balanceRows = [];
        tables.forEach(t => {
            [...t.querySelectorAll('tr')].forEach(tr => {
                const cells = [...tr.querySelectorAll('td, th')].map(c => c.textContent.trim());
                if (cells.length >= 2) balanceRows.push(cells);
            });
        });

        return JSON.stringify({
            cash_balance: cash,
            buying_power: buying,
            total_value: total,
            margin_balance: margin,
            settled_cash: settled,
            details: balanceRows.length > 0 ? balanceRows : undefined
        });
    })()
    """)

    try:
        data = json.loads(result.get("result", result.get("value", "{}")))
    except (json.JSONDecodeError, TypeError):
        data = result
    output(data, "Account Balances")


@cli.command()
@handle_error
def history():
    """View transaction history."""
    _navigate_to(sel.HISTORY_URL, "history")
    bb.wait_for("table", timeout=10000)

    result = bb.evaluate(_extract_table_js(sel.HISTORY_TABLE))

    try:
        data = json.loads(result.get("result", result.get("value", "{}")))
    except (json.JSONDecodeError, TypeError):
        data = result

    if _json_output:
        output(data)
    else:
        headers = data.get("headers", [])
        rows = data.get("rows", [])
        if headers and rows:
            from cli_anything.firstrade.utils.repl_skin import ReplSkin
            skin = ReplSkin()
            skin.table(headers, rows)
        else:
            click.echo("No history found")


# ── Trade Commands ───────────────────────────────────────────────────
@cli.group()
def trade():
    """Place buy/sell orders."""
    pass


@trade.command()
@click.argument("symbol")
@click.argument("quantity", type=int)
@click.option("--type", "order_type", default="market",
              type=click.Choice(["market", "limit", "stop", "stop_limit"]),
              help="Order type")
@click.option("--price", type=float, default=None, help="Limit/stop price")
@click.option("--duration", default="day",
              type=click.Choice(["day", "gtc", "ext"]),
              help="Order duration")
@click.option("--confirm/--no-confirm", default=True,
              help="Require confirmation before submitting")
@handle_error
def buy(symbol, quantity, order_type, price, duration, confirm):
    """Buy shares. Example: firstrade trade buy AAPL 10 --type limit --price 150"""
    _place_order("buy", symbol, quantity, order_type, price, duration, confirm)


@trade.command()
@click.argument("symbol")
@click.argument("quantity", type=int)
@click.option("--type", "order_type", default="market",
              type=click.Choice(["market", "limit", "stop", "stop_limit"]),
              help="Order type")
@click.option("--price", type=float, default=None, help="Limit/stop price")
@click.option("--duration", default="day",
              type=click.Choice(["day", "gtc", "ext"]),
              help="Order duration")
@click.option("--confirm/--no-confirm", default=True,
              help="Require confirmation before submitting")
@handle_error
def sell(symbol, quantity, order_type, price, duration, confirm):
    """Sell shares. Example: firstrade trade sell AAPL 10"""
    _place_order("sell", symbol, quantity, order_type, price, duration, confirm)


def _place_order(action, symbol, quantity, order_type, price, duration, confirm):
    """Navigate to trade page and fill order form."""
    _navigate_to(sel.TRADE_URL, "trade")

    # Fill the order form
    try:
        bb.wait_for(f"{sel.TRADE_SYMBOL}", timeout=10000)
    except RuntimeError:
        pass

    # Clear and fill symbol
    bb.fill(sel.TRADE_SYMBOL, symbol.upper())

    # Select action (buy/sell)
    action_value = "B" if action == "buy" else "S"
    try:
        bb.select(sel.TRADE_ACTION, action_value)
    except RuntimeError:
        bb.evaluate(f"""
        (() => {{
            const sel = document.querySelector('{sel.TRADE_ACTION}');
            if (sel) {{
                for (let opt of sel.options) {{
                    if (opt.text.toLowerCase().includes('{action}')) {{
                        sel.value = opt.value;
                        sel.dispatchEvent(new Event('change', {{bubbles: true}}));
                        break;
                    }}
                }}
            }}
        }})()
        """)

    # Fill quantity
    bb.fill(sel.TRADE_QTY, str(quantity))

    # Set order type
    type_map = {"market": "Market", "limit": "Limit", "stop": "Stop", "stop_limit": "Stop Limit"}
    try:
        bb.select(sel.TRADE_ORDER_TYPE, type_map.get(order_type, "Market"))
    except RuntimeError:
        pass

    # Fill price for limit/stop orders
    if price is not None and order_type != "market":
        bb.fill(sel.TRADE_PRICE, str(price))

    # Set duration
    duration_map = {"day": "Day", "gtc": "GTC", "ext": "Ext"}
    try:
        bb.select(sel.TRADE_DURATION, duration_map.get(duration, "Day"))
    except RuntimeError:
        pass

    order_info = {
        "action": action,
        "symbol": symbol.upper(),
        "quantity": quantity,
        "order_type": order_type,
        "price": price,
        "duration": duration,
        "status": "form_filled",
    }

    if confirm and not _json_output:
        click.echo(f"\nOrder Preview:")
        click.echo(f"  Action:     {action.upper()}")
        click.echo(f"  Symbol:     {symbol.upper()}")
        click.echo(f"  Quantity:   {quantity}")
        click.echo(f"  Type:       {order_type}")
        if price:
            click.echo(f"  Price:      ${price:.2f}")
        click.echo(f"  Duration:   {duration}")
        click.echo()

        if not click.confirm("Submit this order?"):
            order_info["status"] = "cancelled"
            output(order_info, "Order cancelled")
            return

    # Click preview then submit
    try:
        bb.click(sel.TRADE_PREVIEW)
        import time
        time.sleep(1)
        bb.click(sel.TRADE_SUBMIT)
        order_info["status"] = "submitted"
        output(order_info, f"Order submitted: {action.upper()} {quantity} {symbol.upper()}")
    except RuntimeError as e:
        order_info["status"] = "error"
        order_info["error"] = str(e)
        output(order_info, f"Order may have failed: {e}")


# ── Quote Command ────────────────────────────────────────────────────
@cli.command()
@click.argument("symbol")
@handle_error
def quote(symbol):
    """Get a stock quote. Example: firstrade quote AAPL"""
    _ensure_on_firstrade()

    # Use Firstrade's quote mechanism or navigate to a quote page
    result = bb.evaluate(f"""
    (() => {{
        // Try to use the symbol search/quote feature
        const input = document.querySelector('input[name="symbol"], input.symbol-search, #quoteSymbol, input[placeholder*="Symbol"], input[placeholder*="symbol"]');
        if (input) {{
            input.value = '{symbol.upper()}';
            input.dispatchEvent(new Event('input', {{bubbles: true}}));
            input.dispatchEvent(new Event('change', {{bubbles: true}}));
            // Try to submit
            const form = input.closest('form');
            if (form) form.submit();
        }}
        return JSON.stringify({{symbol: '{symbol.upper()}', note: 'Check quote in browser'}});
    }})()
    """)

    # Wait a moment for quote data to load, then extract
    import time
    time.sleep(2)

    quote_result = bb.evaluate(f"""
    (() => {{
        const getText = (sel) => {{
            const el = document.querySelector(sel);
            return el ? el.textContent.trim() : '';
        }};
        // Try to find quote data anywhere on the page
        const price = getText('.quote-price, .last-price, .stock-price, [class*="lastPrice"], [class*="quote"]');
        const change = getText('.quote-change, .price-change, [class*="priceChange"]');
        const volume = getText('.quote-volume, [class*="volume"]');
        const high = getText('.quote-high, [class*="dayHigh"]');
        const low = getText('.quote-low, [class*="dayLow"]');
        const open_ = getText('.quote-open, [class*="openPrice"]');
        const bid = getText('.quote-bid, [class*="bid"]');
        const ask = getText('.quote-ask, [class*="ask"]');

        return JSON.stringify({{
            symbol: '{symbol.upper()}',
            price: price,
            change: change,
            volume: volume,
            high: high,
            low: low,
            open: open_,
            bid: bid,
            ask: ask
        }});
    }})()
    """)

    try:
        data = json.loads(quote_result.get("result", quote_result.get("value", "{}")))
    except (json.JSONDecodeError, TypeError):
        data = quote_result
    output(data, f"Quote: {symbol.upper()}")


# ── Cancel Order ─────────────────────────────────────────────────────
@cli.command("cancel-order")
@click.argument("order_id")
@handle_error
def cancel_order(order_id):
    """Cancel an open order by ID."""
    _navigate_to(sel.ORDERS_URL, "orders")
    bb.wait_for("table", timeout=10000)

    result = bb.evaluate(f"""
    (() => {{
        const rows = document.querySelectorAll('table tr');
        for (const row of rows) {{
            if (row.textContent.includes('{order_id}')) {{
                const cancelBtn = row.querySelector('button, a[href*="cancel"], .cancel-btn');
                if (cancelBtn) {{
                    cancelBtn.click();
                    return JSON.stringify({{status: 'cancel_requested', order_id: '{order_id}'}});
                }}
            }}
        }}
        return JSON.stringify({{status: 'not_found', order_id: '{order_id}'}});
    }})()
    """)

    try:
        data = json.loads(result.get("result", result.get("value", "{}")))
    except (json.JSONDecodeError, TypeError):
        data = result
    output(data)


# ── Browser Commands ─────────────────────────────────────────────────
@cli.group("browser")
def browser():
    """Low-level browser control commands."""
    pass


@browser.command("open")
@click.argument("url")
@handle_error
def browser_open(url):
    """Open a URL in the browser."""
    result = bb.navigate(url)
    get_session().set_url(url)
    output(result, f"Opened: {url}")


@browser.command("screenshot")
@click.option("--output-path", "-o", "output_file", default="/tmp/firstrade-screenshot.png",
              help="Output file path")
@handle_error
def browser_screenshot(output_file):
    """Take a screenshot of the current page."""
    result = bb.screenshot(output_file)
    output(result, f"Screenshot saved: {output_file}")


@browser.command("eval")
@click.argument("expression")
@handle_error
def browser_eval(expression):
    """Evaluate JavaScript in the page."""
    result = bb.evaluate(expression)
    output(result)


@browser.command("snapshot")
@handle_error
def browser_snapshot():
    """Get accessibility tree snapshot."""
    result = bb.snapshot()
    output(result)


@browser.command("tabs")
@handle_error
def browser_tabs():
    """List browser tabs."""
    result = bb.get_tabs()
    output(result)


@browser.command("click")
@click.argument("selector")
@handle_error
def browser_click(selector):
    """Click an element by CSS selector."""
    result = bb.click(selector)
    output(result, f"Clicked: {selector}")


@browser.command("fill")
@click.argument("selector")
@click.argument("value")
@handle_error
def browser_fill(selector, value):
    """Fill an input field."""
    result = bb.fill(selector, value)
    output(result, f"Filled: {selector}")


# ── Config Command ───────────────────────────────────────────────────
@cli.command()
@handle_error
def config():
    """Show current configuration and connection status."""
    sess = get_session()
    backend_config = bb.get_config()
    available, status_msg = bb.is_available()

    data = {
        "session": sess.status(),
        "backend": backend_config,
        "daemon_status": status_msg,
        "connected": available,
    }
    output(data, "Configuration")


# ── Status Command ───────────────────────────────────────────────────
@cli.command()
@handle_error
def status():
    """Show session status."""
    sess = get_session()
    output(sess.status(), "Session Status")


# ── REPL ─────────────────────────────────────────────────────────────
@cli.command()
@handle_error
def repl():
    """Start interactive REPL session."""
    from cli_anything.firstrade.utils.repl_skin import ReplSkin

    global _repl_mode
    _repl_mode = True

    skin = ReplSkin("firstrade", version="1.0.0")
    skin.print_banner()

    # Check connection
    available, msg = bb.is_available()
    if available:
        skin.success(f"Connected: {msg}")
    else:
        skin.warning(f"Not connected: {msg}")
        skin.info("Start bb-browser daemon: bb-browser daemon")

    pt_session = skin.create_prompt_session()

    _repl_commands = {
        "login":         "Log in or check auth status",
        "portfolio":     "View portfolio summary",
        "positions":     "List current positions",
        "orders":        "List open/recent orders",
        "balances":      "View account balances",
        "history":       "View transaction history",
        "trade buy":     "Buy shares (trade buy AAPL 10)",
        "trade sell":    "Sell shares (trade sell AAPL 10)",
        "quote":         "Get stock quote (quote TSLA)",
        "cancel-order":  "Cancel an order (cancel-order ID)",
        "browser":       "Low-level browser commands",
        "config":        "Show configuration",
        "status":        "Show session status",
        "help":          "Show this help",
        "quit":          "Exit REPL",
    }

    while True:
        try:
            sess = get_session()
            ctx = sess.current_view
            if sess.authenticated:
                ctx = f"{sess.account_id or 'auth'} {ctx}"

            line = skin.get_input(pt_session, context=ctx)
            if not line:
                continue
            if line.lower() in ("quit", "exit", "q"):
                skin.print_goodbye()
                break
            if line.lower() == "help":
                skin.help(_repl_commands)
                continue

            try:
                args = shlex.split(line)
            except ValueError:
                args = line.split()
            try:
                cli.main(args, standalone_mode=False)
            except SystemExit:
                pass
            except click.exceptions.UsageError as e:
                skin.warning(f"Usage error: {e}")
            except Exception as e:
                skin.error(f"{e}")

        except (EOFError, KeyboardInterrupt):
            skin.print_goodbye()
            break

    _repl_mode = False


# ── Entry Point ──────────────────────────────────────────────────────
def main():
    cli()


if __name__ == "__main__":
    main()
