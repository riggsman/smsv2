import requests

url = "http://localhost:8000/api/v1/auth/login"
data = {
    "identifier": "wireitapp@gmail.com",
    "password": "password1234",
    "language": "FR"
}

try:
    r = requests.post(url, json=data, timeout=10)
    print("Status:", r.status_code)
    if r.status_code == 200:
        d = r.json()
        print("Login successful!")
        token = d.get("access_token", "")
        print("Access token:", token[:50] + "..." if token else "None")
        print("User:", d.get("user"))
    else:
        print(f"Error: {r.text}")
except Exception as e:
    print(f"Error: {e}")
