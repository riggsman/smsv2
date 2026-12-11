import requests
import json

# Test 1: Login endpoint
print("=== Testing Login Endpoint ===")
url = "http://localhost:8000/api/v1/auth/login"
data = {"identifier": "wireitapp@gmail.com", "password": "password1234", "language": "FR"}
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
        print("Error:", r.text)
except Exception as e:
    print(f"Error: {e}")

print()

# Test 2: Registration endpoint
print("=== Testing Register Endpoint ===")
url = "http://localhost:8000/api/v1/auth/register"
data = {
    "school_name": "Test School",
    "section": "FR",
    "city": "Douala",
    "admin_name": "Test Admin",
    "admin_phone": "682835599",
    "admin_email": "admin@testschool.cm",
    "password": "password1234",
    "language": "FR"
}
try:
    r = requests.post(url, json=data, timeout=10)
    print("Status:", r.status_code)
    if r.status_code == 201:
        d = r.json()
        print("Registration successful!")
        print("Token:", d.get("access_token", "")[:50] + "...")
        print("User:", d.get("user"))
    else:
        print("Error:", r.text)
except Exception as e:
    print(f"Error: {e}")
