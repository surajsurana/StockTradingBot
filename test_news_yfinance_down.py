"""Yahoo's news feed failing must read as "no news", never crash the daily AI books.

From 2026-11-02 yfinance's news call raised YFDataException ("YAHOO! FINANCE IS CURRENTLY DOWN")
while prices still worked, and it ran up through Portfolio B's and C's daily runs -- B saved nothing
for 40 days."""
import unittest
from unittest.mock import patch

from news import news_agent


class _DownTicker:
    def __init__(self, symbol):
        self.symbol = symbol

    @property
    def news(self):
        from yfinance.exceptions import YFDataException
        raise YFDataException("*** YAHOO! FINANCE IS CURRENTLY DOWN! ***")


class TestYahooNewsDown(unittest.TestCase):
    def test_a_failing_feed_is_no_news(self):
        with patch.object(news_agent.yf, "Ticker", _DownTicker):
            self.assertEqual(news_agent.fetch_yfinance_news("RELIANCE.NS"), [])

    def test_rss_still_feeds_the_combined_list(self):
        rss = [{"title": "Reliance wins order", "publisher": "Moneycontrol"}]
        with patch.object(news_agent.yf, "Ticker", _DownTicker), \
             patch.object(news_agent, "fetch_rss_news_for_symbol", return_value=rss):
            titles = [a["title"] for a in news_agent.fetch_recent_news("RELIANCE.NS")]
        self.assertEqual(titles, ["Reliance wins order"])


if __name__ == "__main__":
    unittest.main()
