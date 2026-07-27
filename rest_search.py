print("=== Checking curl_cffi ===")
try:
    from curl_cffi import requests as httpx
    USE_CFFI = True
    print("curl_cffi is installed OK")
except Exception as e:
    import requests as httpx
    USE_CFFI = False
    print("curl_cffi NOT available, using plain requests. Reason:", e)

from urllib.parse import quote
q = "Cooper Teare tfrrs athletes"
url = "https://html.duckduckgo.com/html/?q=" + quote(q)

kwargs = {"headers": {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                      "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"},
          "timeout": 20}
if USE_CFFI:
    kwargs["impersonate"] = "chrome120"

print("\n=== Making the search request ===")
try:
    r = httpx.post(url, **kwargs)
    print("STATUS:", r.status_code)
    print("BYTES RETURNED:", len(r.text))
    print("Contains 'result__a' links:", "result__a" in r.text)
    print("Contains any tfrrs link:", "tfrrs.org/athletes" in r.text)
    print("Looks blocked/anomaly:", "anomaly" in r.text.lower() or len(r.text) < 500)
    print("\n--- first 400 chars of response ---")
    print(r.text[:400])
except Exception as e:
    print("REQUEST FAILED:", type(e).__name__, e)
    