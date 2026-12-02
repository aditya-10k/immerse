import requests

teams = requests.get("https://site.api.espn.com/apis/site/v2/sports/soccer/ksa.1/teams", timeout=10).json()["sports"][0]["leagues"][0]["teams"]
for t in teams:
    tm = t["team"]
    print(tm["id"], tm["displayName"])

nassr = next((x["team"] for x in teams if "Nassr" in x["team"]["displayName"]), None)
if nassr:
    ros = requests.get(f"https://site.api.espn.com/apis/site/v2/sports/soccer/ksa.1/teams/{nassr['id']}/roster?season=2025", timeout=10).json()
    for a in ros.get("athletes", [])[:10]:
        print(" ", a.get("id"), a.get("fullName"), a.get("headshot"))
    ron = next((a for a in ros.get("athletes", []) if "Ronaldo" in a.get("fullName", "")), None)
    if ron:
        url = f"https://a.espncdn.com/i/headshots/soccer/players/full/{ron['id']}.png"
        print("Ronaldo ESPN headshot check:", url, requests.head(url, timeout=8).status_code)
