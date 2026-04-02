"""Unit tests for portfolios.services.portfolio_service."""
from cryptography.fernet import Fernet
from django.test import TestCase, override_settings

from users.models import User
from portfolios.models import AgentDecision, BotConfig, Portfolio, RiskLevel
from portfolios.services.portfolio_service import (
    approve_decision,
    create_portfolio,
    get_active_portfolio,
    reject_decision,
    rotate_bot_token,
    start_bot,
    stop_bot,
    update_bot_config,
    verify_bot_token,
)

TEST_ENCRYPTION_KEY = Fernet.generate_key().decode()


@override_settings(FIELD_ENCRYPTION_KEY=TEST_ENCRYPTION_KEY)
class CreatePortfolioTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="testuser", password="pass")

    def test_creates_portfolio_and_botconfig(self):
        portfolio = create_portfolio(self.user, "My Portfolio", 10_000)
        self.assertIsNotNone(portfolio.pk)
        self.assertTrue(hasattr(portfolio, "botconfig"))

    def test_starting_capital_equals_current_cash_and_total_value(self):
        portfolio = create_portfolio(self.user, "My Portfolio", 10_000)
        self.assertEqual(portfolio.current_cash, portfolio.starting_capital)
        self.assertEqual(portfolio.total_value, portfolio.starting_capital)

    def test_second_portfolio_deactivates_first(self):
        first = create_portfolio(self.user, "First", 5_000)
        second = create_portfolio(self.user, "Second", 10_000)
        first.refresh_from_db()
        self.assertFalse(first.is_active)
        self.assertTrue(second.is_active)

    def test_default_risk_level_is_conservative(self):
        portfolio = create_portfolio(self.user, "My Portfolio", 10_000)
        self.assertEqual(portfolio.botconfig.risk_level, RiskLevel.CONSERVATIVE)


@override_settings(FIELD_ENCRYPTION_KEY=TEST_ENCRYPTION_KEY)
class GetActivePortfolioTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="testuser", password="pass")

    def test_returns_none_when_no_portfolio(self):
        self.assertIsNone(get_active_portfolio(self.user))

    def test_returns_active_portfolio(self):
        portfolio = create_portfolio(self.user, "Mine", 1_000)
        result = get_active_portfolio(self.user)
        self.assertEqual(result.pk, portfolio.pk)


@override_settings(FIELD_ENCRYPTION_KEY=TEST_ENCRYPTION_KEY)
class BotStartStopTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="testuser", password="pass")
        self.portfolio = create_portfolio(self.user, "Mine", 1_000)

    def test_start_bot_requires_alpaca_keys(self):
        with self.assertRaises(ValueError):
            start_bot(self.portfolio)

    def test_stop_bot_sets_is_running_false(self):
        self.portfolio.botconfig.is_running = True
        self.portfolio.botconfig.save()
        config = stop_bot(self.portfolio)
        self.assertFalse(config.is_running)


@override_settings(FIELD_ENCRYPTION_KEY=TEST_ENCRYPTION_KEY)
class BotTokenTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="testuser", password="pass")
        self.portfolio = create_portfolio(self.user, "Mine", 1_000)

    def test_rotate_returns_raw_token(self):
        token = rotate_bot_token(self.portfolio)
        self.assertTrue(token)

    def test_verify_correct_token(self):
        token = rotate_bot_token(self.portfolio)
        self.portfolio.botconfig.refresh_from_db()
        self.assertTrue(verify_bot_token(self.portfolio, token))

    def test_verify_wrong_token(self):
        rotate_bot_token(self.portfolio)
        self.portfolio.botconfig.refresh_from_db()
        self.assertFalse(verify_bot_token(self.portfolio, "wrong-token"))


@override_settings(FIELD_ENCRYPTION_KEY=TEST_ENCRYPTION_KEY)
class DecisionApprovalTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="testuser", password="pass")
        self.portfolio = create_portfolio(self.user, "Mine", 1_000)
        self.decision = AgentDecision.objects.create(
            portfolio=self.portfolio,
            ticker="AAPL",
            action="buy",
            quantity=1,
            confidence="high",
            reasoning="RSI oversold.",
            status=AgentDecision.Status.PENDING,
        )

    def test_approve_sets_status(self):
        decision = approve_decision(self.decision)
        self.assertEqual(decision.status, AgentDecision.Status.APPROVED)
        self.assertIsNotNone(decision.resolved_at)

    def test_reject_sets_status(self):
        decision = reject_decision(self.decision)
        self.assertEqual(decision.status, AgentDecision.Status.REJECTED)

    def test_cannot_approve_already_resolved(self):
        approve_decision(self.decision)
        self.decision.refresh_from_db()
        with self.assertRaises(ValueError):
            approve_decision(self.decision)
