'''
Objective:  
- Extract information of the top 50 movies with the best average rating from a web link (https://web.archive.org/web/20230902185655/https://en.everybodywiki.com/100_Most_Highly-Ranked_Films)

- Save information to csv file and sql db

Information to extract:
- Average Rank
- Film
- Year

Tools required:
- pandas
- BeautifulSoup
- requests
- Sqlite3 
'''

import requests
import sqlite3
import pandas as pd
from bs4 import BeautifulSoup
import logging
import os
import sys
from requests.exceptions import RequestException, Timeout, ConnectionError
from urllib.parse import urlparse

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('webscraping.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Configuration
url = 'https://web.archive.org/web/20230902185655/https://en.everybodywiki.com/100_Most_Highly-Ranked_Films'
db_name = 'Movies.db'
table_name = 'Top_50'
csv_path = 'top_50_films.csv'  # Changed to relative path for better compatibility
TIMEOUT_SECONDS = 30
MAX_RETRIES = 3


def validate_url(url):
    """Validate URL format"""
    try:
        parsed = urlparse(url)
        return all([parsed.scheme, parsed.netloc])
    except Exception as e:
        logger.error(f"URL validation failed: {e}")
        return False


def fetch_webpage(url, timeout=TIMEOUT_SECONDS, max_retries=MAX_RETRIES):
    """Fetch webpage content with error handling and retries"""
    if not validate_url(url):
        raise ValueError(f"Invalid URL format: {url}")

    for attempt in range(max_retries):
        try:
            logger.info(
                f"Fetching webpage (attempt {attempt + 1}/{max_retries}): {url}")
            response = requests.get(url, timeout=timeout)
            response.raise_for_status()  # Raises an HTTPError for bad responses
            logger.info("Webpage fetched successfully")
            return response.text
        except Timeout:
            logger.warning(f"Timeout occurred on attempt {attempt + 1}")
        except ConnectionError:
            logger.warning(f"Connection error on attempt {attempt + 1}")
        except RequestException as e:
            logger.error(f"Request error on attempt {attempt + 1}: {e}")
        except Exception as e:
            logger.error(f"Unexpected error on attempt {attempt + 1}: {e}")

        if attempt < max_retries - 1:
            logger.info("Retrying...")

    raise Exception(f"Failed to fetch webpage after {max_retries} attempts")


def parse_html(html_content):
    """Parse HTML content with error handling"""
    try:
        logger.info("Parsing HTML content")
        soup = BeautifulSoup(html_content, 'html.parser')
        return soup
    except Exception as e:
        logger.error(f"Failed to parse HTML: {e}")
        raise


def extract_movie_data(soup, target_count=50):
    """Extract movie data from parsed HTML with comprehensive error handling"""
    try:
        logger.info("Starting data extraction")
        df = pd.DataFrame(columns=["Average Rank", "Film", "Year"])
        count = 0

        # Find all tables
        tables = soup.find_all('tbody')
        if not tables:
            raise ValueError("No tables found on the webpage")

        logger.info(f"Found {len(tables)} tables")

        # Get rows from the first table
        rows = tables[0].find_all('tr')
        if not rows:
            raise ValueError("No rows found in the first table")

        logger.info(f"Found {len(rows)} rows in the first table")

        for row_index, row in enumerate(rows):
            if count >= target_count:
                break

            try:
                col = row.find_all('td')
                if len(col) >= 3:  # Ensure we have at least 3 columns
                    # Extract data with validation
                    rank = col[0].get_text(
                        strip=True) if col[0].contents else "N/A"
                    film = col[1].get_text(
                        strip=True) if col[1].contents else "N/A"
                    year = col[2].get_text(
                        strip=True) if col[2].contents else "N/A"

                    # Validate extracted data
                    if rank and film and year:
                        data_dict = {
                            "Average Rank": rank,
                            "Film": film,
                            "Year": year
                        }
                        df1 = pd.DataFrame(data_dict, index=[0])
                        df = pd.concat([df, df1], ignore_index=True)
                        count += 1
                        logger.debug(
                            f"Extracted movie {count}: {film} ({year})")
                    else:
                        logger.warning(
                            f"Incomplete data in row {row_index}: rank='{rank}', film='{film}', year='{year}'")

            except Exception as e:
                logger.warning(f"Error processing row {row_index}: {e}")
                continue

        if count == 0:
            raise ValueError("No valid movie data could be extracted")

        logger.info(f"Successfully extracted {count} movies")
        return df

    except Exception as e:
        logger.error(f"Data extraction failed: {e}")
        raise


def save_to_csv(df, csv_path):
    """Save DataFrame to CSV with error handling"""
    try:
        logger.info(f"Saving data to CSV: {csv_path}")

        # Create directory if it doesn't exist
        os.makedirs(os.path.dirname(csv_path) if os.path.dirname(
            csv_path) else '.', exist_ok=True)

        # Set index name and save
        df.index.name = 'S/N'
        df.to_csv(csv_path)
        logger.info(f"Data successfully saved to {csv_path}")

    except PermissionError:
        logger.error(f"Permission denied: Cannot write to {csv_path}")
        raise
    except OSError as e:
        logger.error(f"OS error while saving CSV: {e}")
        raise
    except Exception as e:
        logger.error(f"Unexpected error while saving CSV: {e}")
        raise


def save_to_database(df, db_name, table_name):
    """Save DataFrame to SQLite database with error handling"""
    conn = None
    try:
        logger.info(f"Saving data to database: {db_name}")

        # Create directory if it doesn't exist
        os.makedirs(os.path.dirname(db_name) if os.path.dirname(
            db_name) else '.', exist_ok=True)

        conn = sqlite3.connect(db_name)
        df.to_sql(table_name, conn, if_exists='replace', index=False)
        logger.info(
            f"Data successfully saved to database table '{table_name}'")

    except sqlite3.Error as e:
        logger.error(f"Database error: {e}")
        raise
    except Exception as e:
        logger.error(f"Unexpected error while saving to database: {e}")
        raise
    finally:
        if conn:
            conn.close()
            logger.debug("Database connection closed")


def main():
    """Main function with comprehensive error handling"""
    try:
        logger.info("Starting movie data scraping process")

        # Fetch webpage
        html_content = fetch_webpage(url)

        # Parse HTML
        soup = parse_html(html_content)

        # Extract movie data
        df = extract_movie_data(soup)

        if df.empty:
            raise ValueError("No data was extracted")

        logger.info(f"Extracted {len(df)} movies")
        print(f"\nExtracted {len(df)} movies:")
        print(df.head())

        # Save to CSV
        save_to_csv(df, csv_path)

        # Save to database
        save_to_database(df, db_name, table_name)

        logger.info("Movie data scraping completed successfully")
        print(f"\nSuccess! Data saved to:")
        print(f"- CSV file: {csv_path}")
        print(f"- Database: {db_name} (table: {table_name})")

    except KeyboardInterrupt:
        logger.info("Process interrupted by user")
        print("\nProcess interrupted by user")
        sys.exit(1)
    except Exception as e:
        logger.error(f"Script execution failed: {e}")
        print(f"\nError: {e}")
        print("Check the log file 'webscraping.log' for detailed error information")
        sys.exit(1)


if __name__ == "__main__":
    main()
