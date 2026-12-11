import requests

url = "http://localhost:8000/api/v1/auth/login"
data = {
    "identifier": "wireitapp@gmail.com",
    "password": "password1234",
    "language": "FR"
}

try:
    r = requests.post(url, json=data, timeout=10)
    print(f"Status: {r.status_code}")
    if r.status_code == 200:
        d = r.json()
        print("Login successful!")
        token = d.get("access_token", "")
        print(f"Access token: {token[:50]}...")
        print(f"User: {d.get('user')}")
    else:
        print(f"Error: {r.text}")
except Exception as e:
    print(f"Error: {e}")
