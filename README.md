# eBay Product Scraper

A robust, production-ready web scraping tool for extracting product data from eBay search results. Built with Selenium to handle JavaScript-rendered content and bypass bot detection.

![Python](https://img.shields.io/badge/Python-3.8+-blue.svg)
![Selenium](https://img.shields.io/badge/Selenium-4.0+-green.svg)
![License](https://img.shields.io/badge/License-MIT-yellow.svg)

## Features

- **JavaScript-Aware Extraction**: Waits for dynamic content to load, handles lazy loading
- **Bot Evasion**: Stealth mode with webdriver property masking, realistic user agents
- **Smart Detection**: Polls DOM via JavaScript to confirm products loaded before extraction
- **Anti-Detection Measures**: Cookie popup handling, human-like scrolling, randomized delays
- **Data Cleaning**: Extracts and formats prices, shipping costs, conditions
- **Pagination Support**: Scrapes multiple pages automatically
- **CSV Export**: Clean Excel-compatible output with timestamps

## Data Extracted

| Field | Description |
|-------|-------------|
| Title | Product listing title |
| Price ($) | Current price (numeric) |
| Shipping ($) | Shipping cost (0.0 if free) |
| Condition | New, Used, Refurbished, etc. |
| Product URL | Direct link to listing |
| Scraped At | Timestamp of extraction |

## Installation

```bash
# Clone the repository
git clone https://github.com/evughe/ebay-scraper.git
cd ebay-scraper

# Create virtual environment (recommended)
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate

# Install dependencies
pip install selenium webdriver-manager pandas
