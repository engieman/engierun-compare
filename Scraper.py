import requests
from bs4 import BeautifulSoup

def get_athlete(url):
    headers = {"User-Agent": "Mozilla/5.0"}  # TFRRS blocks bare requests
    page = requests.get(url, headers=headers)
    soup = BeautifulSoup(page.text, "html.parser")

    # Print the raw page structure first so you can SEE what you're working with
    print(soup.prettify()[:3000])

# Paste a real TFRRS athlete URL here
get_athlete("https://www.tfrrs.org/athletes/XXXXX")
