"""Turn a short Graph-Explorer USER token into a Page token that does not expire.

Usage (on your own computer):
    pip install requests
    python tools/get_facebook_page_token.py APP_ID APP_SECRET USER_TOKEN

Prints FB_PAGE_ID and FB_PAGE_TOKEN for each Page you manage. Put the "Tech Generation" ones in GitHub Secrets.
Never share these values with anyone and never paste them in chats.
"""
import sys

import requests

VER = "v25.0"


def main():
    if len(sys.argv) != 4:
        print(__doc__)
        sys.exit(1)
    app_id, secret, user_token = sys.argv[1:]
    r = requests.get(f"https://graph.facebook.com/{VER}/oauth/access_token", params={
        "grant_type": "fb_exchange_token", "client_id": app_id, "client_secret": secret,
        "fb_exchange_token": user_token}, timeout=30).json()
    if "access_token" not in r:
        print("Could not get a long-lived user token:", r)
        sys.exit(1)
    long_user = r["access_token"]
    pages = requests.get(f"https://graph.facebook.com/{VER}/me/accounts",
                         params={"access_token": long_user, "fields": "id,name,access_token,tasks"}, timeout=30).json()
    if "data" not in pages or not pages["data"]:
        print("No Pages found. Did you tick your Page and give pages_show_list / pages_manage_posts?", pages)
        sys.exit(1)
    for p in pages["data"]:
        print("=" * 60)
        print("Page name     :", p["name"])
        print("FB_PAGE_ID    :", p["id"])
        print("FB_PAGE_TOKEN :", p["access_token"])
        dbg = requests.get(f"https://graph.facebook.com/{VER}/debug_token", params={
            "input_token": p["access_token"], "access_token": f"{app_id}|{secret}"}, timeout=30).json().get("data", {})
        exp = dbg.get("expires_at", "?")
        print("expires       :", "never" if exp == 0 else exp)
        print("permissions   :", ", ".join(dbg.get("scopes", [])))
    print("=" * 60)
    print("Copy the 'Tech Generation' FB_PAGE_ID and FB_PAGE_TOKEN into GitHub -> Settings -> Secrets -> Actions.")


if __name__ == "__main__":
    main()
