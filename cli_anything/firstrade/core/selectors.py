"""CSS selectors and URL constants for Firstrade website.

These selectors target the Firstrade web interface. They may need updating
if Firstrade changes their frontend.
"""

# ── URLs ──────────────────────────────────────────────────────────────

BASE_URL = "https://invest.firstrade.com"
LOGIN_URL = f"{BASE_URL}/cgi-bin/login"
HOME_URL = f"{BASE_URL}/cgi-bin/main#/cgi-bin/home"
POSITIONS_URL = f"{BASE_URL}/cgi-bin/main#/cgi-bin/acctpositions"
ORDERS_URL = f"{BASE_URL}/cgi-bin/main#/cgi-bin/orderstatus"
BALANCES_URL = f"{BASE_URL}/cgi-bin/main#/cgi-bin/acctbalances"
HISTORY_URL = f"{BASE_URL}/cgi-bin/main#/cgi-bin/accthistory"
TRADE_URL = f"{BASE_URL}/cgi-bin/main#/cgi-bin/enter_order"

# ── Login selectors ──────────────────────────────────────────────────

LOGIN_USERNAME = "#username"
LOGIN_PASSWORD = "#password"
LOGIN_SUBMIT = "#loginButton"
LOGIN_PIN = "input#pin, input[name='pin']"

# ── Navigation selectors ─────────────────────────────────────────────

NAV_HOME = "a[href*='home'], .nav-home"
NAV_POSITIONS = "a[href*='acctpositions'], .nav-positions"
NAV_ORDERS = "a[href*='orderstatus'], .nav-orders"
NAV_BALANCES = "a[href*='acctbalances'], .nav-balances"
NAV_HISTORY = "a[href*='accthistory'], .nav-history"
NAV_TRADE = "a[href*='enter_order'], .nav-trade"

# ── Account selectors ────────────────────────────────────────────────

ACCOUNT_VALUE = ".account-value, .total-value, #accountValue"
ACCOUNT_NAME = ".account-name, .acct-name, #accountName"
ACCOUNT_NUMBER = ".account-number, .acct-number, #accountNumber"

# ── Positions selectors ──────────────────────────────────────────────

POSITIONS_TABLE = "table.positions, #positionsTable, .positions-table"
POSITION_ROW = "table.positions tr, #positionsTable tr, .positions-table tr"
POSITION_SYMBOL = "td.symbol, .position-symbol"
POSITION_QTY = "td.quantity, .position-qty"
POSITION_PRICE = "td.price, .position-price"
POSITION_VALUE = "td.value, .position-value"
POSITION_GAIN = "td.gain, .position-gain"

# ── Orders selectors ─────────────────────────────────────────────────

ORDERS_TABLE = "table.orders, #ordersTable, .orders-table"
ORDER_ROW = "table.orders tr, #ordersTable tr, .orders-table tr"

# ── Trade form selectors ─────────────────────────────────────────────

TRADE_SYMBOL = "input#symbol, input[name='symbol'], #symbolInput"
TRADE_ACTION = "select#action, select[name='action'], #actionSelect"
TRADE_QTY = "input#quantity, input[name='quantity'], #quantityInput"
TRADE_ORDER_TYPE = "select#orderType, select[name='orderType'], #orderTypeSelect"
TRADE_PRICE = "input#price, input[name='price'], #priceInput"
TRADE_DURATION = "select#duration, select[name='duration'], #durationSelect"
TRADE_PREVIEW = "button#preview, #previewButton, button:has-text('Preview')"
TRADE_SUBMIT = "button#submit, #submitButton, button:has-text('Submit')"

# ── Balances selectors ───────────────────────────────────────────────

CASH_BALANCE = ".cash-balance, #cashBalance"
BUYING_POWER = ".buying-power, #buyingPower"
TOTAL_VALUE = ".total-value, #totalValue"

# ── History selectors ────────────────────────────────────────────────

HISTORY_TABLE = "table.history, #historyTable, .history-table"
HISTORY_ROW = "table.history tr, #historyTable tr, .history-table tr"

# ── General ──────────────────────────────────────────────────────────

# Detect if we're on the login page vs authenticated
AUTH_CHECK = ".main-content, #main-app, .account-value, nav.main-nav"
LOGIN_PAGE_CHECK = "#username, .login-form, #loginForm"
