"""
Unit tests for portfolios.services.alpaca_service.

All Alpaca SDK calls are mocked — no real HTTP calls are made.
Tests use a test Fernet key and never touch real credentials.
"""
from decimal import Decimal
from unittest.mock import MagicMock, patch

from alpaca.common.exceptions import APIError
from cryptography.fernet import Fernet
from django.test import TestCase, override_settings

from portfolios.models import AgentDecision, BotPauseLog, Trade
from portfolios.services.portfolio_service import create_portfolio
from portfolios.services.alpaca_service import (
    execute_trade,
    is_market_open,
    sync_account,
    sync_positions,
    validate_paper_keys,
    _validate_base_url,
)
from users.models import User
from users.services.key_service import encrypt_api_key

TEST_ENCRYPTION_KEY = Fernet.generate_key().decode()
PATCH_TRADING_CLIENT = "portfolios.services.alpaca_service.TradingClient"
PATCH_DATA_CLIENT = "portfolios.services.alpaca_service.StockHistoricalDataClient"


def _make_mock_account(cash="9000.00", portfolio_value="11000.00"):
    account = MagicMock()
    account.cash = cash
    account.portfolio_value = portfolio_value
    return account


def _make_mock_position(symbol="AAPL", qty="10", avg_entry="150.00",
                        current="160.00", market_value="1600.00",
                        unrealized_pl="100.00", side="long"):
    pos = MagicMock()
    pos.symbol = symbol
    pos.qty = qty
    pos.avg_entry_price = avg_entry
    pos.current_price = current
    pos.market_value = market_value
    pos.unrealized_pl = unrealized_pl
    pos.side = MagicMock()
    pos.side.value = side
    return pos


def _make_mock_order(order_id="abc-123", filled_price="155.00", filled_qty="10"):
    order = MagicMock()
    order.id = order_id
    order.filled_avg_price = filled_price
    order.filled_qty = filled_qty
    order.status = "filled"
    return order


def _make_api_error(status_code: int) -> "APIError":
    """
    Build an APIError whose .status_code property returns the given value.
    APIError.status_code reads from _http_error.response.status_code, so
    we mock that chain rather than passing a bare int.
    """
    from alpaca.common.exceptions import APIError
    http_error = MagicMock()
    http_error.response.status_code = status_code
    return APIError({"message": f"error {status_code}"}, http_error)


def _make_mock_quote(ask=151.0, bid=149.0):
    quote = MagicMock()
    quote.ask_price = ask
    quote.bid_price = bid
    return quote


@override_settings(
    FIELD_ENCRYPTION_KEY=TEST_ENCRYPTION_KEY,
    ALPACA_BASE_URL="https://paper-api.alpaca.markets",
)
class BaseAlpacaTestCase(TestCase):
    """Base class: creates a user with encrypted keys and an active portfolio."""

    def setUp(self):
        self.user = User.objects.create_user(username="trader", password="pass")
        self.user.alpaca_api_key_encrypted = encrypt_api_key("FAKE_KEY")
        self.user.alpaca_secret_key_encrypted = encrypt_api_key("FAKE_SECRET")
        self.user.save()
        self.portfolio = create_portfolio(self.user, "Test Portfolio", 10_000)


# ---------------------------------------------------------------------------
# _validate_base_url
# ---------------------------------------------------------------------------

class ValidateBaseUrlTests(TestCase):
    @override_settings(ALPACA_BASE_URL="https://paper-api.alpaca.markets")
    def test_paper_url_passes(self):
        _validate_base_url()  # Should not raise

    @override_settings(ALPACA_BASE_URL="https://api.alpaca.markets")
    def test_live_url_raises(self):
        from django.core.exceptions import ImproperlyConfigured
        with self.assertRaises(ImproperlyConfigured):
            _validate_base_url()

    @override_settings(ALPACA_BASE_URL="")
    def test_missing_url_raises(self):
        from django.core.exceptions import ImproperlyConfigured
        with self.assertRaises(ImproperlyConfigured):
            _validate_base_url()


# ---------------------------------------------------------------------------
# validate_paper_keys
# ---------------------------------------------------------------------------

@override_settings(
    FIELD_ENCRYPTION_KEY=TEST_ENCRYPTION_KEY,
    ALPACA_BASE_URL="https://paper-api.alpaca.markets",
)
class ValidatePaperKeysTests(TestCase):
    @patch(PATCH_TRADING_CLIENT)
    def test_valid_keys_do_not_raise(self, mock_client_class):
        mock_client = MagicMock()
        mock_client_class.return_value = mock_client
        mock_client.get_account.return_value = _make_mock_account()
        validate_paper_keys("GOOD_KEY", "GOOD_SECRET")  # Should not raise

    @patch(PATCH_TRADING_CLIENT)
    def test_invalid_keys_raise_value_error(self, mock_client_class):
        from alpaca.common.exceptions import APIError
        mock_client = MagicMock()
        mock_client_class.return_value = mock_client
        mock_client.get_account.side_effect = _make_api_error(403)
        with self.assertRaises(ValueError, msg="Should raise ValueError on 403"):
            validate_paper_keys("BAD_KEY", "BAD_SECRET")

    @patch(PATCH_TRADING_CLIENT)
    def test_non_auth_error_raises_value_error(self, mock_client_class):
        mock_client = MagicMock()
        mock_client_class.return_value = mock_client
        mock_client.get_account.side_effect = _make_api_error(500)
        with self.assertRaises(ValueError):
            validate_paper_keys("KEY", "SECRET")


# ---------------------------------------------------------------------------
# sync_account
# ---------------------------------------------------------------------------

class SyncAccountTests(BaseAlpacaTestCase):
    @patch(PATCH_TRADING_CLIENT)
    def test_updates_cash_and_total_value(self, mock_client_class):
        mock_client = MagicMock()
        mock_client_class.return_value = mock_client
        mock_client.get_account.return_value = _make_mock_account(
            cash="8500.00", portfolio_value="12500.00"
        )

        updated = sync_account(self.portfolio)

        self.assertEqual(updated.current_cash, Decimal("8500.00"))
        self.assertEqual(updated.total_value, Decimal("12500.00"))

    @patch(PATCH_TRADING_CLIENT)
    def test_saves_to_database(self, mock_client_class):
        mock_client = MagicMock()
        mock_client_class.return_value = mock_client
        mock_client.get_account.return_value = _make_mock_account(
            cash="7777.00", portfolio_value="9999.00"
        )

        sync_account(self.portfolio)
        self.portfolio.refresh_from_db()

        self.assertEqual(self.portfolio.current_cash, Decimal("7777.00"))
        self.assertEqual(self.portfolio.total_value, Decimal("9999.00"))

    @patch(PATCH_TRADING_CLIENT)
    def test_403_pauses_bot_and_reraises(self, mock_client_class):
        mock_client = MagicMock()
        mock_client_class.return_value = mock_client
        mock_client.get_account.side_effect = _make_api_error(403)

        with self.assertRaises(APIError):
            sync_account(self.portfolio)

        self.portfolio.botconfig.refresh_from_db()
        self.assertFalse(self.portfolio.botconfig.is_running)
        self.assertTrue(BotPauseLog.objects.filter(portfolio=self.portfolio).exists())


# ---------------------------------------------------------------------------
# sync_positions
# ---------------------------------------------------------------------------

class SyncPositionsTests(BaseAlpacaTestCase):
    @patch(PATCH_TRADING_CLIENT)
    def test_returns_list_of_position_dicts(self, mock_client_class):
        mock_client = MagicMock()
        mock_client_class.return_value = mock_client
        mock_client.get_all_positions.return_value = [
            _make_mock_position("AAPL", qty="10", current="160.00"),
            _make_mock_position("TSLA", qty="5", current="200.00"),
        ]

        positions = sync_positions(self.portfolio)

        self.assertEqual(len(positions), 2)
        self.assertEqual(positions[0]["symbol"], "AAPL")
        self.assertEqual(positions[1]["symbol"], "TSLA")

    @patch(PATCH_TRADING_CLIENT)
    def test_returns_empty_list_when_no_positions(self, mock_client_class):
        mock_client = MagicMock()
        mock_client_class.return_value = mock_client
        mock_client.get_all_positions.return_value = []

        positions = sync_positions(self.portfolio)
        self.assertEqual(positions, [])

    @patch(PATCH_TRADING_CLIENT)
    def test_position_dict_has_expected_keys(self, mock_client_class):
        mock_client = MagicMock()
        mock_client_class.return_value = mock_client
        mock_client.get_all_positions.return_value = [
            _make_mock_position()
        ]

        positions = sync_positions(self.portfolio)
        expected_keys = {"symbol", "qty", "avg_entry_price", "current_price",
                         "market_value", "unrealized_pl", "side"}
        self.assertEqual(set(positions[0].keys()), expected_keys)

    @patch(PATCH_TRADING_CLIENT)
    def test_decimal_values_are_decimal_type(self, mock_client_class):
        mock_client = MagicMock()
        mock_client_class.return_value = mock_client
        mock_client.get_all_positions.return_value = [_make_mock_position()]

        positions = sync_positions(self.portfolio)
        for key in ("qty", "avg_entry_price", "current_price", "market_value", "unrealized_pl"):
            self.assertIsInstance(positions[0][key], Decimal, f"{key} should be Decimal")

    @patch(PATCH_TRADING_CLIENT)
    def test_403_pauses_bot_and_reraises(self, mock_client_class):
        mock_client = MagicMock()
        mock_client_class.return_value = mock_client
        mock_client.get_all_positions.side_effect = _make_api_error(403)

        with self.assertRaises(APIError):
            sync_positions(self.portfolio)

        self.portfolio.botconfig.refresh_from_db()
        self.assertFalse(self.portfolio.botconfig.is_running)


# ---------------------------------------------------------------------------
# execute_trade
# ---------------------------------------------------------------------------

class ExecuteTradeTests(BaseAlpacaTestCase):
    def setUp(self):
        super().setUp()
        self.portfolio.botconfig.watchlist = ["AAPL", "TSLA"]
        self.portfolio.botconfig.is_running = True
        self.portfolio.botconfig.max_position_size_pct = Decimal("10")
        self.portfolio.botconfig.save()

        self.decision = AgentDecision.objects.create(
            portfolio=self.portfolio,
            ticker="AAPL",
            action="buy",
            quantity=Decimal("5"),
            confidence="high",
            reasoning="RSI oversold at 28.",
            status=AgentDecision.Status.APPROVED,
        )

    @patch(PATCH_DATA_CLIENT)
    @patch(PATCH_TRADING_CLIENT)
    def test_creates_trade_record(self, mock_trading_class, mock_data_class):
        mock_trading = MagicMock()
        mock_trading_class.return_value = mock_trading
        mock_trading.submit_order.return_value = _make_mock_order(filled_price="150.00")

        mock_data = MagicMock()
        mock_data_class.return_value = mock_data
        mock_data.get_stock_latest_quote.return_value = {
            "AAPL": _make_mock_quote(ask=151.0, bid=149.0)
        }

        trade = execute_trade(self.portfolio, self.decision)

        self.assertIsNotNone(trade.pk)
        self.assertEqual(trade.ticker, "AAPL")
        self.assertEqual(trade.action, "buy")
        self.assertEqual(trade.quantity, Decimal("5"))
        self.assertEqual(trade.alpaca_order_id, "abc-123")

    @patch(PATCH_DATA_CLIENT)
    @patch(PATCH_TRADING_CLIENT)
    def test_uses_filled_price_from_order(self, mock_trading_class, mock_data_class):
        mock_trading = MagicMock()
        mock_trading_class.return_value = mock_trading
        mock_trading.submit_order.return_value = _make_mock_order(filled_price="155.50")

        mock_data = MagicMock()
        mock_data_class.return_value = mock_data
        mock_data.get_stock_latest_quote.return_value = {
            "AAPL": _make_mock_quote(ask=151.0, bid=149.0)
        }

        trade = execute_trade(self.portfolio, self.decision)
        self.assertEqual(trade.price_at_execution, Decimal("155.50"))

    def test_raises_if_bot_not_running(self):
        self.portfolio.botconfig.is_running = False
        self.portfolio.botconfig.save()
        with self.assertRaises(ValueError, msg="Should raise when bot is stopped"):
            execute_trade(self.portfolio, self.decision)

    def test_raises_if_ticker_not_in_watchlist(self):
        self.decision.ticker = "MSFT"
        with self.assertRaises(ValueError, msg="Should raise for ticker outside watchlist"):
            execute_trade(self.portfolio, self.decision)

    @patch(PATCH_DATA_CLIENT)
    @patch(PATCH_TRADING_CLIENT)
    def test_raises_if_position_too_large(self, mock_trading_class, mock_data_class):
        # total_value is 10000, max_position_size_pct is 10% = $1000 max
        # price=300, qty=5 => $1500 = 15% > 10%
        mock_data = MagicMock()
        mock_data_class.return_value = mock_data
        mock_data.get_stock_latest_quote.return_value = {
            "AAPL": _make_mock_quote(ask=301.0, bid=299.0)
        }

        self.decision.quantity = Decimal("5")  # 5 × 300 = 1500, 15% of 10000

        with self.assertRaises(ValueError, msg="Should raise when position exceeds max size"):
            execute_trade(self.portfolio, self.decision)

    @patch(PATCH_DATA_CLIENT)
    @patch(PATCH_TRADING_CLIENT)
    def test_403_pauses_bot_and_reraises(self, mock_trading_class, mock_data_class):
        mock_data = MagicMock()
        mock_data_class.return_value = mock_data
        mock_data.get_stock_latest_quote.return_value = {
            "AAPL": _make_mock_quote(ask=151.0, bid=149.0)
        }

        mock_trading = MagicMock()
        mock_trading_class.return_value = mock_trading
        mock_trading.submit_order.side_effect = _make_api_error(403)

        with self.assertRaises(APIError):
            execute_trade(self.portfolio, self.decision)

        self.portfolio.botconfig.refresh_from_db()
        self.assertFalse(self.portfolio.botconfig.is_running)


# ---------------------------------------------------------------------------
# is_market_open
# ---------------------------------------------------------------------------

class IsMarketOpenTests(BaseAlpacaTestCase):
    @patch(PATCH_TRADING_CLIENT)
    def test_returns_true_when_open(self, mock_client_class):
        mock_client = MagicMock()
        mock_client_class.return_value = mock_client
        mock_clock = MagicMock()
        mock_clock.is_open = True
        mock_client.get_clock.return_value = mock_clock

        self.assertTrue(is_market_open(self.portfolio))

    @patch(PATCH_TRADING_CLIENT)
    def test_returns_false_when_closed(self, mock_client_class):
        mock_client = MagicMock()
        mock_client_class.return_value = mock_client
        mock_clock = MagicMock()
        mock_clock.is_open = False
        mock_client.get_clock.return_value = mock_clock

        self.assertFalse(is_market_open(self.portfolio))

    @patch(PATCH_TRADING_CLIENT)
    def test_returns_false_on_api_error(self, mock_client_class):
        """Fail safe: unknown state should be treated as closed."""
        from alpaca.common.exceptions import APIError
        mock_client = MagicMock()
        mock_client_class.return_value = mock_client
        mock_client.get_clock.side_effect = _make_api_error(500)

        self.assertFalse(is_market_open(self.portfolio))
