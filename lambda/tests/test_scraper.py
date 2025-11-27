"""
Unit tests for web scraping infrastructure.

Tests the WebScraper, RateLimiter, and RobotsTxtChecker classes.
"""

import time
import pytest
from unittest.mock import Mock, patch, MagicMock
from datetime import datetime

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from shared.scraper import (
    WebScraper,
    RateLimiter,
    RobotsTxtChecker,
    ScrapedData,
    ScrapingError,
    RateLimitExceeded,
)


class TestRateLimiter:
    """Tests for RateLimiter class"""
    
    def test_rate_limiter_allows_first_request(self):
        """Test that rate limiter allows the first request immediately"""
        limiter = RateLimiter(min_interval_seconds=1.0)
        
        start = time.time()
        limiter.acquire("example.com")
        elapsed = time.time() - start
        
        # First request should be immediate (< 0.1s)
        assert elapsed < 0.1
    
    def test_rate_limiter_enforces_delay(self):
        """Test that rate limiter enforces minimum delay between requests"""
        limiter = RateLimiter(min_interval_seconds=0.5)
        
        limiter.acquire("example.com")
        
        start = time.time()
        limiter.acquire("example.com")
        elapsed = time.time() - start
        
        # Second request should be delayed by at least 0.5s
        assert elapsed >= 0.4  # Allow small margin for timing
    
    def test_rate_limiter_per_domain(self):
        """Test that rate limiter tracks domains separately"""
        limiter = RateLimiter(min_interval_seconds=1.0)
        
        limiter.acquire("example.com")
        
        # Request to different domain should be immediate
        start = time.time()
        limiter.acquire("other.com")
        elapsed = time.time() - start
        
        assert elapsed < 0.1


class TestRobotsTxtChecker:
    """Tests for RobotsTxtChecker class"""
    
    @patch('shared.scraper.RobotFileParser')
    def test_can_fetch_allowed_url(self, mock_parser_class):
        """Test that allowed URLs return True"""
        mock_parser = Mock()
        mock_parser.can_fetch.return_value = True
        mock_parser_class.return_value = mock_parser
        
        checker = RobotsTxtChecker()
        result = checker.can_fetch("https://example.com/page")
        
        assert result is True
        mock_parser.can_fetch.assert_called_once()
    
    @patch('shared.scraper.RobotFileParser')
    def test_can_fetch_disallowed_url(self, mock_parser_class):
        """Test that disallowed URLs return False"""
        mock_parser = Mock()
        mock_parser.can_fetch.return_value = False
        mock_parser_class.return_value = mock_parser
        
        checker = RobotsTxtChecker()
        result = checker.can_fetch("https://example.com/admin")
        
        assert result is False
    
    @patch('shared.scraper.RobotFileParser')
    def test_can_fetch_handles_missing_robots_txt(self, mock_parser_class):
        """Test that missing robots.txt is handled gracefully"""
        mock_parser = Mock()
        mock_parser.read.side_effect = Exception("404 Not Found")
        mock_parser_class.return_value = mock_parser
        
        checker = RobotsTxtChecker()
        # Should return True when robots.txt is missing
        result = checker.can_fetch("https://example.com/page")
        
        assert result is True


class TestWebScraper:
    """Tests for WebScraper class"""
    
    @patch('shared.scraper.requests.Session')
    def test_scrape_page_success(self, mock_session_class):
        """Test successful page scraping"""
        # Mock response
        mock_response = Mock()
        mock_response.text = "<html><body>Test</body></html>"
        mock_response.status_code = 200
        mock_response.url = "https://example.com/page"
        mock_response.headers = {"Content-Type": "text/html"}
        
        mock_session = Mock()
        mock_session.get.return_value = mock_response
        mock_session_class.return_value = mock_session
        
        scraper = WebScraper(rate_limit_seconds=0.1)
        
        # Mock robots.txt check
        with patch.object(scraper.robots_checker, 'can_fetch', return_value=True):
            result = scraper.scrape_page("https://example.com/page")
        
        assert isinstance(result, ScrapedData)
        assert result.url == "https://example.com/page"
        assert result.html == "<html><body>Test</body></html>"
        assert result.status_code == 200
        assert result.duration_ms is not None
    
    @patch('shared.scraper.requests.Session')
    def test_scrape_page_respects_robots_txt(self, mock_session_class):
        """Test that scraper respects robots.txt"""
        scraper = WebScraper()
        
        # Mock robots.txt to disallow
        with patch.object(scraper.robots_checker, 'can_fetch', return_value=False):
            with pytest.raises(ScrapingError, match="robots.txt disallows"):
                scraper.scrape_page("https://example.com/admin")
    
    @patch('shared.scraper.requests.Session')
    def test_scrape_page_retry_on_timeout(self, mock_session_class):
        """Test that scraper retries on timeout"""
        import requests
        
        mock_session = Mock()
        # First two attempts timeout, third succeeds
        mock_response = Mock()
        mock_response.text = "<html>Success</html>"
        mock_response.status_code = 200
        mock_response.url = "https://example.com/page"
        mock_response.headers = {}
        
        mock_session.get.side_effect = [
            requests.exceptions.Timeout(),
            requests.exceptions.Timeout(),
            mock_response
        ]
        mock_session_class.return_value = mock_session
        
        scraper = WebScraper(
            rate_limit_seconds=0.1,
            max_retries=3,
            initial_backoff=0.1
        )
        
        with patch.object(scraper.robots_checker, 'can_fetch', return_value=True):
            result = scraper.scrape_page("https://example.com/page")
        
        assert result.html == "<html>Success</html>"
        assert mock_session.get.call_count == 3
    
    @patch('shared.scraper.requests.Session')
    def test_scrape_page_fails_after_max_retries(self, mock_session_class):
        """Test that scraper fails after max retries"""
        import requests
        
        mock_session = Mock()
        mock_session.get.side_effect = requests.exceptions.Timeout()
        mock_session_class.return_value = mock_session
        
        scraper = WebScraper(
            rate_limit_seconds=0.1,
            max_retries=2,
            initial_backoff=0.1
        )
        
        with patch.object(scraper.robots_checker, 'can_fetch', return_value=True):
            with pytest.raises(ScrapingError, match="Failed to scrape"):
                scraper.scrape_page("https://example.com/page")
        
        assert mock_session.get.call_count == 2
    
    @patch('shared.scraper.requests.Session')
    def test_scrape_page_no_retry_on_4xx(self, mock_session_class):
        """Test that scraper doesn't retry on 4xx errors"""
        import requests
        
        mock_response = Mock()
        mock_response.status_code = 404
        mock_response.raise_for_status.side_effect = requests.exceptions.HTTPError(response=mock_response)
        
        mock_session = Mock()
        mock_session.get.return_value = mock_response
        mock_session_class.return_value = mock_session
        
        scraper = WebScraper(rate_limit_seconds=0.1, max_retries=3)
        
        with patch.object(scraper.robots_checker, 'can_fetch', return_value=True):
            with pytest.raises(ScrapingError, match="HTTP 404"):
                scraper.scrape_page("https://example.com/notfound")
        
        # Should only try once for 4xx errors
        assert mock_session.get.call_count == 1
    
    def test_parse_html(self):
        """Test HTML parsing"""
        scraper = WebScraper()
        html = "<html><body><h1>Title</h1></body></html>"
        
        soup = scraper.parse_html(html)
        
        assert soup.find('h1').text == "Title"
    
    @patch('shared.scraper.requests.Session')
    def test_scrape_and_parse(self, mock_session_class):
        """Test combined scrape and parse"""
        mock_response = Mock()
        mock_response.text = "<html><body><h1>Test</h1></body></html>"
        mock_response.status_code = 200
        mock_response.url = "https://example.com/page"
        mock_response.headers = {}
        
        mock_session = Mock()
        mock_session.get.return_value = mock_response
        mock_session_class.return_value = mock_session
        
        scraper = WebScraper(rate_limit_seconds=0.1)
        
        with patch.object(scraper.robots_checker, 'can_fetch', return_value=True):
            scraped_data, soup = scraper.scrape_and_parse("https://example.com/page")
        
        assert isinstance(scraped_data, ScrapedData)
        assert soup.find('h1').text == "Test"
    
    def test_user_agent_rotation(self):
        """Test that user agents are rotated"""
        scraper = WebScraper()
        
        agents = set()
        for _ in range(10):
            agent = scraper._get_user_agent()
            agents.add(agent)
        
        # Should have used multiple user agents
        assert len(agents) > 1
    
    def test_backoff_calculation(self):
        """Test exponential backoff calculation"""
        scraper = WebScraper(
            initial_backoff=1.0,
            backoff_multiplier=2.0,
            max_backoff=10.0,
            jitter=0.0  # No jitter for predictable testing
        )
        
        # Test exponential growth
        backoff0 = scraper._calculate_backoff(0)
        backoff1 = scraper._calculate_backoff(1)
        backoff2 = scraper._calculate_backoff(2)
        
        assert backoff0 == 1.0
        assert backoff1 == 2.0
        assert backoff2 == 4.0
        
        # Test max backoff
        backoff10 = scraper._calculate_backoff(10)
        assert backoff10 == 10.0
