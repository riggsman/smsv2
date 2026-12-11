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
    print("Response:", r.text[:500])
except Exception as e:
    print(f"Error: {e}")
