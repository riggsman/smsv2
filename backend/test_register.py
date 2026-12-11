import requests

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
        print(f"Access token: {d.get('access_token', '')[:50]}...")
        print(f"User: {d.get('user')}")
    else:
        print(f"Error: {r.text}")
except Exception as e:
    print(f"Error: {e}")
