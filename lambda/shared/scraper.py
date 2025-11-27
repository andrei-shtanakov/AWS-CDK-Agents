"""
Web scraping service for the AI Market Research Platform.

This module provides utilities for scraping competitor websites with:
- robots.txt compliance checking
- Rate limiting per domain
- HTML parsing with BeautifulSoup
- Retry logic with exponential backoff
- User-agent rotation
"""

import time
import random
import logging
from typing import Optional, Dict, List, Any
from urllib.parse import urlparse, urljoin
from urllib.robotparser import RobotFileParser
from datetime import datetime, timedelta
from dataclasses import dataclass, field

import requests
from bs4 import BeautifulSoup

logger = logging.getLogger(__name__)


class RateLimitExceeded(Exception):
    """Raised when rate limit is exceeded for a domain"""
    pass


class ScrapingError(Exception):
    """Base exception for scraping errors"""
    pass


@dataclass
class ScrapedData:
    """Container for scraped data"""
    url: str
    html: str
    status_code: int
    headers: Dict[str, str]
    scraped_at: datetime = field(default_factory=datetime.utcnow)
    duration_ms: Optional[int] = None


@dataclass
class RateLimitState:
    """Rate limit state for a domain"""
    domain: str
    last_request_time: float = 0.0
    request_count: int = 0
    window_start: float = field(default_factory=time.time)


class RateLimiter:
    """
    Rate limiter that enforces minimum time between requests per domain.
    
    Implements a simple token bucket algorithm with per-domain tracking.
    """
    
    def __init__(self, min_interval_seconds: float = 2.0):
        """
        Initialize rate limiter.
        
        Args:
            min_interval_seconds: Minimum seconds between requests to same domain
        """
        self.min_interval_seconds = min_interval_seconds
        self._domain_states: Dict[str, RateLimitState] = {}
    
    def acquire(self, domain: str) -> None:
        """
        Acquire permission to make a request to the domain.
        
        Blocks until the rate limit allows the request.
        
        Args:
            domain: Domain to check rate limit for
            
        Raises:
            RateLimitExceeded: If rate limit would be exceeded
        """
        if domain not in self._domain_states:
            self._domain_states[domain] = RateLimitState(domain=domain)
        
        state = self._domain_states[domain]
        current_time = time.time()
        time_since_last = current_time - state.last_request_time
        
        if time_since_last < self.min_interval_seconds:
            wait_time = self.min_interval_seconds - time_since_last
            logger.debug(f"Rate limiting {domain}: waiting {wait_time:.2f}s")
            time.sleep(wait_time)
        
        state.last_request_time = time.time()
        state.request_count += 1


class RobotsTxtChecker:
    """
    Checks robots.txt compliance for websites.
    
    Caches robots.txt files to avoid repeated fetches.
    """
    
    def __init__(self, user_agent: str = "BuildLearn-Research-Bot/1.0"):
        """
        Initialize robots.txt checker.
        
        Args:
            user_agent: User agent string to check permissions for
        """
        self.user_agent = user_agent
        self._parsers: Dict[str, RobotFileParser] = {}
        self._cache_expiry: Dict[str, datetime] = {}
        self._cache_duration = timedelta(hours=24)
    
    def can_fetch(self, url: str) -> bool:
        """
        Check if the URL can be fetched according to robots.txt.
        
        Args:
            url: URL to check
            
        Returns:
            True if URL can be fetched, False otherwise
        """
        parsed = urlparse(url)
        domain = f"{parsed.scheme}://{parsed.netloc}"
        
        # Check cache expiry
        if domain in self._cache_expiry:
            if datetime.utcnow() > self._cache_expiry[domain]:
                # Cache expired, remove it
                del self._parsers[domain]
                del self._cache_expiry[domain]
        
        # Fetch and parse robots.txt if not cached
        if domain not in self._parsers:
            robots_url = urljoin(domain, "/robots.txt")
            parser = RobotFileParser()
            parser.set_url(robots_url)
            
            try:
                parser.read()
                self._parsers[domain] = parser
                self._cache_expiry[domain] = datetime.utcnow() + self._cache_duration
                logger.info(f"Loaded robots.txt for {domain}")
            except Exception as e:
                logger.warning(f"Failed to load robots.txt for {domain}: {e}")
                # If we can't load robots.txt, assume we can fetch
                # (some sites don't have robots.txt)
                return True
        
        parser = self._parsers[domain]
        can_fetch = parser.can_fetch(self.user_agent, url)
        
        if not can_fetch:
            logger.warning(f"robots.txt disallows fetching {url}")
        
        return can_fetch


class WebScraper:
    """
    Web scraper with robots.txt compliance, rate limiting, and retry logic.
    
    Features:
    - Respects robots.txt files
    - Rate limiting (max 1 request per 2 seconds per domain by default)
    - User-agent rotation
    - Retry logic with exponential backoff
    - Timeout handling
    """
    
    # User agents to rotate through
    USER_AGENTS = [
        "BuildLearn-Research-Bot/1.0",
        "BuildLearn-Research-Bot/1.0 (Educational Toy Market Research)",
        "Mozilla/5.0 (compatible; BuildLearn-Research-Bot/1.0; +https://buildlearn.com/bot)",
    ]
    
    def __init__(
        self,
        rate_limit_seconds: float = 2.0,
        timeout_seconds: int = 30,
        max_retries: int = 3,
        initial_backoff: float = 1.0,
        backoff_multiplier: float = 2.0,
        max_backoff: float = 60.0,
        jitter: float = 0.2
    ):
        """
        Initialize web scraper.
        
        Args:
            rate_limit_seconds: Minimum seconds between requests to same domain
            timeout_seconds: Request timeout in seconds
            max_retries: Maximum number of retry attempts
            initial_backoff: Initial backoff delay in seconds
            backoff_multiplier: Multiplier for exponential backoff
            max_backoff: Maximum backoff delay in seconds
            jitter: Jitter factor (±percentage) to add randomness to backoff
        """
        self.rate_limiter = RateLimiter(min_interval_seconds=rate_limit_seconds)
        self.robots_checker = RobotsTxtChecker(user_agent=self.USER_AGENTS[0])
        self.timeout_seconds = timeout_seconds
        self.max_retries = max_retries
        self.initial_backoff = initial_backoff
        self.backoff_multiplier = backoff_multiplier
        self.max_backoff = max_backoff
        self.jitter = jitter
        self.session = requests.Session()
    
    def _get_user_agent(self) -> str:
        """Get a random user agent from the pool."""
        return random.choice(self.USER_AGENTS)
    
    def _calculate_backoff(self, attempt: int) -> float:
        """
        Calculate backoff delay with exponential backoff and jitter.
        
        Args:
            attempt: Current attempt number (0-indexed)
            
        Returns:
            Backoff delay in seconds
        """
        # Exponential backoff
        delay = min(
            self.initial_backoff * (self.backoff_multiplier ** attempt),
            self.max_backoff
        )
        
        # Add jitter
        jitter_amount = delay * self.jitter
        delay += random.uniform(-jitter_amount, jitter_amount)
        
        return max(0, delay)
    
    def check_robots_txt(self, url: str) -> bool:
        """
        Check if URL can be fetched according to robots.txt.
        
        Args:
            url: URL to check
            
        Returns:
            True if URL can be fetched, False otherwise
        """
        return self.robots_checker.can_fetch(url)
    
    def scrape_page(
        self,
        url: str,
        respect_robots_txt: bool = True,
        headers: Optional[Dict[str, str]] = None
    ) -> ScrapedData:
        """
        Scrape a web page with rate limiting, robots.txt compliance, and retry logic.
        
        Args:
            url: URL to scrape
            respect_robots_txt: Whether to check robots.txt before scraping
            headers: Additional headers to send with request
            
        Returns:
            ScrapedData object containing the scraped content
            
        Raises:
            ScrapingError: If scraping fails after all retries
            RateLimitExceeded: If rate limit is exceeded
        """
        # Check robots.txt
        if respect_robots_txt and not self.check_robots_txt(url):
            raise ScrapingError(f"robots.txt disallows fetching {url}")
        
        # Extract domain for rate limiting
        parsed = urlparse(url)
        domain = parsed.netloc
        
        # Apply rate limiting
        self.rate_limiter.acquire(domain)
        
        # Prepare headers
        request_headers = {
            "User-Agent": self._get_user_agent(),
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.5",
            "Accept-Encoding": "gzip, deflate",
            "Connection": "keep-alive",
        }
        if headers:
            request_headers.update(headers)
        
        # Retry loop
        last_exception = None
        for attempt in range(self.max_retries):
            try:
                start_time = time.time()
                
                response = self.session.get(
                    url,
                    headers=request_headers,
                    timeout=self.timeout_seconds,
                    allow_redirects=True
                )
                
                duration_ms = int((time.time() - start_time) * 1000)
                
                # Check for HTTP errors
                response.raise_for_status()
                
                logger.info(f"Successfully scraped {url} (attempt {attempt + 1}, {duration_ms}ms)")
                
                return ScrapedData(
                    url=response.url,  # Final URL after redirects
                    html=response.text,
                    status_code=response.status_code,
                    headers=dict(response.headers),
                    duration_ms=duration_ms
                )
                
            except requests.exceptions.Timeout as e:
                last_exception = e
                logger.warning(f"Timeout scraping {url} (attempt {attempt + 1}/{self.max_retries})")
                
            except requests.exceptions.HTTPError as e:
                # Don't retry on 4xx errors (client errors)
                if 400 <= e.response.status_code < 500:
                    raise ScrapingError(f"HTTP {e.response.status_code} error for {url}") from e
                last_exception = e
                logger.warning(f"HTTP error scraping {url} (attempt {attempt + 1}/{self.max_retries}): {e}")
                
            except requests.exceptions.RequestException as e:
                last_exception = e
                logger.warning(f"Request error scraping {url} (attempt {attempt + 1}/{self.max_retries}): {e}")
            
            # Backoff before retry (except on last attempt)
            if attempt < self.max_retries - 1:
                backoff_delay = self._calculate_backoff(attempt)
                logger.debug(f"Backing off for {backoff_delay:.2f}s before retry")
                time.sleep(backoff_delay)
        
        # All retries exhausted
        raise ScrapingError(f"Failed to scrape {url} after {self.max_retries} attempts") from last_exception
    
    def parse_html(self, html: str, parser: str = "lxml") -> BeautifulSoup:
        """
        Parse HTML content with BeautifulSoup.
        
        Args:
            html: HTML content to parse
            parser: Parser to use (lxml, html.parser, etc.)
            
        Returns:
            BeautifulSoup object
        """
        return BeautifulSoup(html, parser)
    
    def scrape_and_parse(
        self,
        url: str,
        respect_robots_txt: bool = True,
        headers: Optional[Dict[str, str]] = None,
        parser: str = "lxml"
    ) -> tuple[ScrapedData, BeautifulSoup]:
        """
        Scrape a page and parse the HTML in one call.
        
        Args:
            url: URL to scrape
            respect_robots_txt: Whether to check robots.txt before scraping
            headers: Additional headers to send with request
            parser: Parser to use for BeautifulSoup
            
        Returns:
            Tuple of (ScrapedData, BeautifulSoup)
        """
        scraped_data = self.scrape_page(url, respect_robots_txt, headers)
        soup = self.parse_html(scraped_data.html, parser)
        return scraped_data, soup
