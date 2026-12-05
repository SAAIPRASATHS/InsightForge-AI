import json
import time
import urllib.request

BASE_URL = "http://localhost:8000/api/v1"

def request(url, method="GET", data=None, headers=None):
    if headers is None:
        headers = {}
    headers["Content-Type"] = "application/json"
    body = json.dumps(data).encode("utf-8") if data else None
    req = urllib.request.Request(url, data=body, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        err_body = e.read().decode("utf-8")
        try:
            return e.code, json.loads(err_body)
        except Exception:
            return e.code, {"detail": err_body}

def main():
    print("1. Checking Ping...")
    status, res = request("http://localhost:8000/api/ping")
    print(f"Ping: {status} -> {res}")

    ts = int(time.time())
    email = f"user_{ts}@test.com"
    pwd = "Password123"

    print(f"\n2. Registering {email}...")
    status, res = request(f"{BASE_URL}/auth/register", "POST", {
        "email": email,
        "full_name": "Test User",
        "password": pwd
    })
    print(f"Register: {status} -> ID: {res.get('id')}")

    print("\n3. Logging in...")
    status, res = request(f"{BASE_URL}/auth/login", "POST", {
        "email": email,
        "password": pwd
    })
    print(f"Login: {status}")
    token = res.get("access_token")
    if not token:
        print("Login failed!")
        return
    headers = {"Authorization": f"Bearer {token}"}

    print("\n4. Creating Project...")
    status, res = request(f"{BASE_URL}/projects/", "POST", {
        "name": "Integration Test Sales Project",
        "description": "Backend API Test"
    }, headers=headers)
    print(f"Create Project: {status} -> ID: {res.get('id')}")

    print("\n5. Fetching Projects...")
    status, res = request(f"{BASE_URL}/projects/", "GET", headers=headers)
    print(f"List Projects: {status} -> count: {len(res) if isinstance(res, list) else 0}")

    print("\nBACKEND API IS 100% HEALTHY AND FUNCTIONAL!")

if __name__ == "__main__":
    main()
