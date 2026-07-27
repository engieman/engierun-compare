import pandas as pd
import numpy as np
import requests
import json
import time
from typing import Optional
import asyncio
import aiohttp
from tqdm.asyncio import tqdm

def search_propublica_eins(q: Optional[str] = "St. James Hospital", state: Optional[str] = None, ntee: Optional[int] = None) -> tuple[list[str], int]:
    """Searches the ProPublica Non-profit API for organizations and retrieves their EINs.

    Args:
        q (Optional[str]): A keyword string to search for.
        state (Optional[str]): A two-letter U.S. Postal Service abbreviation.
        ntee (Optional[int]): An NTEE Major Group integer code (1-10).

    Returns:
        tuple[list[str], int]: A tuple containing:
            - A list of all EINs found across all pages.
            - The total number of results reported by the API on the first page.
    """
    url = "https://projects.propublica.org/nonprofits/api/v2/search.json"
    
    page_number = 0
    all_eins = []


    while True:
        params = {}
        if q:
            params["q"] = q
        if state:
            params["state[id]"] = state
        if ntee:
            params["ntee[id]"] = ntee
        params["page"] = page_number
        
        if not any([q, state, ntee]):
            print("Error: At least one search parameter must be provided.")
            return []

        try:
            print(f"Requesting page {page_number}...")
            response = requests.get(url, params=params, verify=False)
            response.raise_for_status()
            data = response.json()
            if page_number == 0:
                total_results = data.get("total_results", 0)
            organizations_on_this_page = data.get("organizations", [])

            if not organizations_on_this_page:
                print("No more results found. Exiting loop.")
                break

            eins_on_this_page = [org["ein"] for org in organizations_on_this_page]
            all_eins.extend(eins_on_this_page)
            print(f" -> Found {len(eins_on_this_page)} EINs on this page.")
            page_number += 1
            time.sleep(1)

        except requests.exceptions.RequestException as e:
            print(f"An API request error occurred: {e}")
            break 
    return all_eins, total_results

async def fetch_one(session, ein, url_template, semaphore, pbar, delay=0.5):
    """Asynchronously fetches data for a single EIN with rate limiting and retries.

    Helper function designed to be run concurrently. It enforces a mandatory delay 
    before execution and attempts the request up to two times to handle temporary 
    rate limits or connection drops.

    Args:
        session (aiohttp.ClientSession): The active client session for making requests.
        ein (int): The Employer Identification Number to fetch.
        url_template (str): The formatted string template for the API URL.
        semaphore (asyncio.Semaphore): Concurrency limit to prevent overwhelming the API.
        pbar (tqdm.tqdm): A progress bar instance to update upon completion.
        delay (float, optional): Mandatory wait time in seconds before requesting. Defaults to 0.5.

    Returns:
        tuple[dict | None, int | None]: A tuple containing:
            - The parsed JSON data as a dictionary if successful, otherwise None.
            - The EIN if the request failed after all retries, otherwise None.
    """
    async with semaphore:
        # Mandatory wait to ensure we don't exceed X requests per second
        await asyncio.sleep(delay)
        
        url = url_template.format(ein)
        for attempt in range(2):  # Try twice
            try:
                async with session.get(url, ssl=False, timeout=45) as response:
                    if response.status == 200:
                        data = await response.json()
                        pbar.update(1)
                        return data, None
                    
                    elif response.status == 429:
                        # If rate limited, wait longer before the second attempt
                        await asyncio.sleep(5)
                        continue 
                    
                    else:
                        pbar.update(1)
                        return None, ein
            except Exception:
                if attempt == 1: # On the second failure, give up
                    pbar.update(1)
                    return None, ein
                await asyncio.sleep(2) # Wait before retrying

async def get_propublica_data(eins: list[int]) -> tuple[pd.DataFrame, pd.DataFrame, list[int]]:
    """Asynchronously fetches and processes organization and Form 990 data from ProPublica.

    An asynchronous implementation of the data fetcher that uses `aiohttp` to request 
    multiple EINs concurrently while respecting rate limits via a semaphore and delays.

    Args:
        eins (list[int]): A list of EINs to look up.

    Returns:
        tuple[pd.DataFrame, pd.DataFrame, list[int]]: A tuple containing:
            - A DataFrame of organization-level data, indexed by EIN.
            - A DataFrame of Form 990 filing data, indexed by EIN.
            - A list of EINs that failed to fetch after all retries.
    """
    url_template = "https://projects.propublica.org/nonprofits/api/v2/organizations/{}.json"
    
    # We keep the semaphore low but rely on the 'delay' in fetch_one to pace us
    semaphore = asyncio.Semaphore(3) 
    
    # Set a custom header so ProPublica knows who is requesting (standard practice)
    headers = {'User-Agent': 'DataAnalysisProject/1.0 (contact: your@email.com)'}
    
    async with aiohttp.ClientSession(headers=headers) as session:
        # We increase the 'delay' to 1.0 if it's still failing
        with tqdm(total=len(eins), desc="Fetching Data") as pbar:
            tasks = [fetch_one(session, ein, url_template, semaphore, pbar, delay=1.0) for ein in eins]
            results = await asyncio.gather(*tasks)

    # --- Processing logic remains the same ---
    successful_data = [res[0] for res in results if res[0] is not None]
    failed_eins = [res[1] for res in results if res[1] is not None]

    if not successful_data: return pd.DataFrame(), pd.DataFrame(), failed_eins

    all_orgs = [data['organization'] for data in successful_data if 'organization' in data]
    filings_flat = [f for d in successful_data if 'filings_with_data' in d for f in d['filings_with_data']]

    return pd.DataFrame(all_orgs).set_index('ein'), pd.DataFrame(filings_flat).set_index('ein'), failed_eins