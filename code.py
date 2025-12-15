import time
import pandas as pd
from tabulate import tabulate
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from webdriver_manager.chrome import ChromeDriverManager
from selenium.webdriver.chrome.options import Options
from colorama import init, Fore, Style
from datetime import datetime

# Initialize colorama
init()

class CryptoTracker:
    def __init__(self, headless=False):
        """Initialize the tracker with Chrome WebDriver."""
        self.driver = self.setup_driver(headless)
        self.history_file = "crypto_history.csv"
        self.price_log_file = "crypto_price_log.csv"
        
    def setup_driver(self, headless):
        """Set up Chrome WebDriver with options."""
        chrome_options = Options()
        if headless:
            chrome_options.add_argument("--headless")
        chrome_options.add_argument("--disable-gpu")
        chrome_options.add_argument("--no-sandbox")
        chrome_options.add_argument("--window-size=1920,1080")
        chrome_options.add_argument("--disable-notifications")
        chrome_options.add_argument("--disable-popup-blocking")
        chrome_options.add_argument("--disable-infobars")
        chrome_options.add_argument("--disable-extensions")
        chrome_options.add_argument("--disable-dev-shm-usage")
        chrome_options.add_argument("--remote-debugging-port=9222")
        chrome_options.add_argument("user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36")
        
        try:
            service = Service(ChromeDriverManager().install())
            return webdriver.Chrome(service=service, options=chrome_options)
        except Exception as e:
            print(f"{Fore.RED}Failed to initialize WebDriver: {e}{Style.RESET_ALL}")
            raise

    def accept_cookies(self):
        """Accept cookies if the banner appears."""
        try:
            cookie_btn = WebDriverWait(self.driver, 10).until(
                EC.element_to_be_clickable((By.CSS_SELECTOR, "button#onetrust-accept-btn-handler, button[class*='cookie'], button[class*='banner']"))
            )
            cookie_btn.click()
            time.sleep(1)
        except Exception as e:
            print(f"{Fore.YELLOW}No cookie banner found or could not accept cookies: {e}{Style.RESET_ALL}")

    def safe_find_text(self, element, selectors):
        """Safely find text in an element using multiple selectors."""
        for selector in selectors.split(','):
            try:
                return element.find_element(By.CSS_SELECTOR, selector.strip()).text.strip()
            except:
                continue
        return "N/A"

    def get_crypto_data(self, limit=10):
        """Scrape cryptocurrency data from CoinMarketCap."""
        max_retries = 3
        retry_delay = 5  # seconds
        
        for attempt in range(max_retries):
            try:
                # Check if driver is still active
                try:
                    self.driver.current_url
                except:
                    print(f"{Fore.YELLOW}Browser window was closed. Reinitializing...{Style.RESET_ALL}")
                    self.driver = self.setup_driver(False)

                print(f"{Fore.YELLOW}Loading CoinMarketCap... (Attempt {attempt + 1}/{max_retries}){Style.RESET_ALL}")
                self.driver.get("https://coinmarketcap.com/")
                
                # Wait for the page to load completely
                time.sleep(5)  # Increased initial wait time
                
                # Accept cookies if the banner appears
                self.accept_cookies()
                
                # Wait for the table to load with multiple possible selectors
                table_selectors = [
                    "table.sc-14cb040a-3",  # Newer versions
                    "table.h7vnx2-2",       # Some versions
                    "table.cmc-table"        # Older versions
                ]
                
                table = None
                for selector in table_selectors:
                    try:
                        table = WebDriverWait(self.driver, 15).until(
                            EC.presence_of_element_located((By.CSS_SELECTOR, selector))
                        )
                        print(f"{Fore.GREEN}Found table with selector: {selector}{Style.RESET_ALL}")
                        break
                    except:
                        continue
                
                if not table:
                    raise Exception("Could not find cryptocurrency table on the page")
                
                # Get all rows with a more flexible approach
                rows = table.find_elements(By.CSS_SELECTOR, "tbody tr")
                if not rows:
                    raise Exception("No rows found in the table")
                
                print(f"{Fore.GREEN}Found {len(rows)} rows of data{Style.RESET_ALL}")
                
                data = []
                
                for row in rows[:limit]:
                    try:
                        # Get all cells in the row
                        cols = row.find_elements(By.TAG_NAME, "td")
                        if len(cols) < 5:  # Minimum columns needed
                            continue
                        
                        # Extract data with more robust selectors
                        name = self.safe_find_text(cols[2], "p, a, span, div, p[class*='name'], a[class*='nameSymbol']")
                        price = self.safe_find_text(cols[3], "span, a, div, div[class*='price'], a[class*='priceValue']")
                        change = self.safe_find_text(cols[4], "span, div, span[class*='change'], div[class*='priceChange']")
                        
                        # Market cap might be in different columns depending on the view
                        market_cap_col = cols[7] if len(cols) > 7 else cols[-1]
                        market_cap = self.safe_find_text(market_cap_col, "span, p, div, p[class*='market'], span[class*='marketCap']")
                        
                        # Only add if we have valid name and price
                        if name and name != "N/A" and price and price != "N/A":
                            data.append([name, price, change, market_cap])
                            print(f"{Fore.GREEN}Processed: {name} - {price}{Style.RESET_ALL}")
                        else:
                            print(f"{Fore.YELLOW}Skipping row - missing data: name='{name}', price='{price}'{Style.RESET_ALL}")
                        
                    except Exception as e:
                        print(f"{Fore.YELLOW}Warning processing row: {e}{Style.RESET_ALL}")
                        continue
                
                if not data:
                    raise Exception("No valid data found in any row")
                
                return pd.DataFrame(data, columns=["Coin", "Price", "24h Change", "Market Cap"])
                
            except Exception as e:
                print(f"{Fore.RED}Attempt {attempt + 1} failed: {e}{Style.RESET_ALL}")
                if attempt < max_retries - 1:
                    print(f"{Fore.YELLOW}Retrying in {retry_delay} seconds...{Style.RESET_ALL}")
                    time.sleep(retry_delay)
                    # Refresh the page
                    try:
                        self.driver.refresh()
                    except:
                        pass
                else:
                    print(f"{Fore.RED}All {max_retries} attempts failed.{Style.RESET_ALL}")
                    self.driver.save_screenshot("error.png")
                    print(f"{Fore.YELLOW}Screenshot saved as error.png{Style.RESET_ALL}")
                    return pd.DataFrame(columns=["Coin", "Price", "24h Change", "Market Cap"])
        
        # If we get here, all retries failed
        return pd.DataFrame(columns=["Coin", "Price", "24h Change", "Market Cap"])

    def get_top_cryptos(self, limit=10):
        """Get top cryptocurrencies."""
        print(f"{Fore.YELLOW}Fetching top {limit} cryptocurrencies...{Style.RESET_ALL}")
        return self.get_crypto_data(limit)

    def filter_by_price(self, min_price, df=None):
        """Filter cryptocurrencies by minimum price."""
        try:
            if df is None:
                df = self.get_top_cryptos(100)  # Get more coins for filtering
            if df.empty:
                return df
                
            # Clean and convert price to float
            df['Price_Num'] = df['Price'].str.replace(r'[^\d.]', '', regex=True).astype(float)
            filtered = df[df['Price_Num'] >= min_price].drop('Price_Num', axis=1)
            return filtered
        except Exception as e:
            print(f"{Fore.RED}Error filtering by price: {e}{Style.RESET_ALL}")
            return pd.DataFrame()
    
    def get_top_gainers(self, n=5, df=None):
        """Get top n gainers based on 24h change."""
        try:
            if df is None:
                df = self.get_top_cryptos(100)  # Get more coins for better results
            if df.empty:
                return df
                
            # Clean and convert percentage to float
            df['Change_Num'] = df['24h Change'].str.replace(r'[^\d.-]', '', regex=True).astype(float)
            gainers = df.nlargest(n, 'Change_Num').drop('Change_Num', axis=1)
            return gainers
        except Exception as e:
            print(f"{Fore.RED}Error getting top gainers: {e}{Style.RESET_ALL}")
            return pd.DataFrame()
    
    def save_to_csv(self, df, filename=None):
        """Save data to CSV with timestamp."""
        if filename is None:
            filename = self.history_file
        try:
            if not df.empty:
                df['Timestamp'] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                df.to_csv(
                    filename,
                    mode='a',
                    header=not pd.io.common.file_exists(filename),
                    index=False
                )
                print(f"{Fore.GREEN}Data saved to {filename}{Style.RESET_ALL}")
                return True
            return False
        except Exception as e:
            print(f"{Fore.RED}Error saving to CSV: {e}{Style.RESET_ALL}")
            return False
    
    def close(self):
        """Close the WebDriver."""
        try:
            if hasattr(self, 'driver'):
                self.driver.quit()
                print(f"{Fore.GREEN}WebDriver closed successfully{Style.RESET_ALL}")
        except Exception as e:
            print(f"{Fore.RED}Error closing WebDriver: {e}{Style.RESET_ALL}")

def display_menu():
    """Display the main menu and get user choice."""
    print(f"\n{Fore.CYAN}================= Cryptocurrency Price Tracker =================")
    print("1. Get Live Top 10 Cryptocurrencies")
    print("2. Filter Coins by Minimum Price")
    print("3. Show Top 5 Gainers (24h)")
    print("4. Export Data to CSV")
    print("5. Exit")
    return input(f"{Style.RESET_ALL}Enter your choice (1-5): ").strip()

def main():
    tracker = None
    current_data = None
    
    try:
        print(f"{Fore.YELLOW}Initializing WebDriver...{Style.RESET_ALL}")
        headless = input("Run in headless mode? (y/n, default: n): ").strip().lower() == 'y'
        tracker = CryptoTracker(headless=headless)
        
        while True:
            choice = display_menu()
            
            if choice == "1":
                current_data = tracker.get_top_cryptos(10)
                if not current_data.empty:
                    print(f"\n{Fore.GREEN}=== LIVE TOP 10 CRYPTOCURRENCIES ===")
                    print(tabulate(current_data, headers='keys', tablefmt='grid', showindex=False))
                    tracker.save_to_csv(current_data)
                else:
                    print(f"{Fore.RED}No data available{Style.RESET_ALL}")
                    
            elif choice == "2":
                try:
                    min_price = float(input("Enter minimum price ($): "))
                    filtered = tracker.filter_by_price(min_price, current_data)
                    if not filtered.empty:
                        print(f"\n{Fore.GREEN}=== FILTERED COINS (Price >= ${min_price}) ===")
                        print(tabulate(filtered, headers='keys', tablefmt='grid', showindex=False))
                    else:
                        print(f"{Fore.YELLOW}No coins found above ${min_price}{Style.RESET_ALL}")
                except ValueError:
                    print(f"{Fore.RED}Please enter a valid number{Style.RESET_ALL}")
                    
            elif choice == "3":
                gainers = tracker.get_top_gainers(5, current_data)
                if not gainers.empty:
                    print(f"\n{Fore.GREEN}=== TOP 5 GAINERS (24h) ===")
                    print(tabulate(gainers, headers='keys', tablefmt='grid', showindex=False))
                else:
                    print(f"{Fore.RED}No gainers data available{Style.RESET_ALL}")
                    
            elif choice == "4":
                if current_data is not None and not current_data.empty:
                    filename = input("Enter filename (default: crypto_history.csv): ").strip() or "crypto_history.csv"
                    if tracker.save_to_csv(current_data, filename):
                        print(f"{Fore.GREEN}Data exported to {filename}{Style.RESET_ALL}")
                else:
                    print(f"{Fore.YELLOW}No data to export. Please fetch data first.{Style.RESET_ALL}")
                    
            elif choice == "5":
                print(f"{Fore.YELLOW}Thank you for using the Cryptocurrency Tracker!{Style.RESET_ALL}")
                break
                
            else:
                print(f"{Fore.RED}Invalid choice. Please try again.{Style.RESET_ALL}")
                
    except KeyboardInterrupt:
        print(f"\n{Fore.YELLOW}Program interrupted by user.{Style.RESET_ALL}")
    except Exception as e:
        print(f"{Fore.RED}An error occurred: {e}{Style.RESET_ALL}")
    finally:
        if tracker:
            tracker.close()

if __name__ == "__main__":
    main()