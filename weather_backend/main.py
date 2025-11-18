from fastapi import FastAPI
from pydantic import BaseModel
import requests
from fastapi.middleware.cors import CORSMiddleware
from typing import List
import threading
import time

app = FastAPI()

# Allow your React Native app to access this API
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

API_KEY = "5d9d4e05ec5c48b9c71efb980ca4632c"
CITY = "Manila"
URL = f"https://api.openweathermap.org/data/2.5/weather?q={CITY}&appid={API_KEY}&units=metric"

last_condition = None
device_tokens: List[str] = []


class DeviceToken(BaseModel):
    token: str


def send_expo_push(messages: List[dict]):
    """Send push notifications via Expo Push API.

    messages: list of dicts with keys 'to', 'title', 'body', etc.
    """
    try:
        r = requests.post("https://exp.host/--/api/v2/push/send", json=messages, timeout=10)
        r.raise_for_status()
        return r.json()
    except Exception as e:
        print("Failed to send push notifications:", e)
        return None


# Background poller control
_poller_stop_event = threading.Event()
_poller_thread: threading.Thread | None = None


def poll_weather_periodically(interval_seconds: int = 300):
    """Background loop to poll weather and send pushes on change.

    Runs until _poller_stop_event is set. Default interval 300s (5 minutes).
    """
    global last_condition
    while not _poller_stop_event.is_set():
        try:
            r = requests.get(URL, timeout=10)
            r.raise_for_status()
            data = r.json()
            if not data or "weather" not in data or not isinstance(data["weather"], list) or not data["weather"]:
                print("Poller: unexpected response", data)
            else:
                condition = data["weather"][0].get("main")
                if condition is None:
                    print("Poller: no condition in response")
                else:
                    if last_condition != condition:
                        print(f"Poller: detected condition change {last_condition} -> {condition}")
                        last_condition = condition
                        # send pushes
                        if device_tokens:
                            title = f"Weather changed in {data.get('name', CITY)}"
                            body = ""
                            if condition == "Clear":
                                body = "It's a sunny day!"
                            elif condition == "Clouds":
                                body = "Mild clouds today."
                            elif condition == "Rain":
                                body = "Rain showers!"
                            elif condition == "Thunderstorm":
                                body = "Heavy rain and thunder!"
                            else:
                                body = f"Weather is {condition}"

                            msgs = [{"to": t, "sound": "default", "title": title, "body": body} for t in device_tokens]
                            send_expo_push(msgs)
        except Exception as e:
            print("Poller: exception while polling weather:", e)

        # wait with early exit
        for _ in range(int(interval_seconds)):
            if _poller_stop_event.is_set():
                break
            time.sleep(1)


@app.on_event("startup")
def start_poller():
    global _poller_thread, _poller_stop_event
    if _poller_thread is None or not _poller_thread.is_alive():
        _poller_stop_event.clear()
        _poller_thread = threading.Thread(target=poll_weather_periodically, kwargs={"interval_seconds": 300}, daemon=True)
        _poller_thread.start()
        print("Started weather poller thread")


@app.on_event("shutdown")
def stop_poller():
    global _poller_thread, _poller_stop_event
    _poller_stop_event.set()
    if _poller_thread is not None:
        _poller_thread.join(timeout=5)
        print("Stopped weather poller thread")

@app.get("/weather")
def get_weather():
    global last_condition
    try:
        response = requests.get(URL, timeout=10)
        response.raise_for_status()
    except Exception as e:
        print("Error fetching weather:", e)
        return {"error": "failed to fetch weather"}

    data = response.json()

    # defensive checks
    if not data or "weather" not in data or not isinstance(data["weather"], list) or not data["weather"]:
        print("Unexpected weather response:", data)
        return {"error": "unexpected weather response"}

    condition = data["weather"][0].get("main")
    message = ""

    if condition == "Clear":
        message = "It's a sunny day!"
    elif condition == "Clouds":
        message = "Mild clouds today."
    elif condition == "Rain":
        message = "Rain showers!"
    elif condition == "Thunderstorm":
        message = "Heavy rain and thunder!"
    else:
        message = f"Weather is {condition}"

    changed = last_condition != condition
    last_condition = condition

    # If condition changed, notify registered devices via Expo push
    if changed and device_tokens:
        msgs = []
        title = f"Weather changed in {data.get('name', CITY)}"
        body = message
        for token in device_tokens:
            msgs.append({"to": token, "sound": "default", "title": title, "body": body})
        resp = send_expo_push(msgs)
        if resp is None:
            print("Push send returned no response")

    return {
        "city": data.get("name", CITY),
        "temp": data.get("main", {}).get("temp"),
        "condition": condition,
        "message": message,
        "changed": changed,
    }


@app.post("/register-device")
def register_device(token_in: DeviceToken):
    """Register an Expo push token for notifications.

    In production persist tokens to a database. This simple endpoint stores them in memory.
    """
    token = token_in.token
    if token not in device_tokens:
        device_tokens.append(token)
        print("Registered device token:", token)
    return {"registered": True, "token": token}


@app.get("/devices")
def list_devices():
    """Debug endpoint: return currently registered device tokens."""
    return {"count": len(device_tokens), "tokens": device_tokens}


class TestMessage(BaseModel):
    token: str
    title: str | None = None
    body: str | None = None


@app.post("/send-test")
def send_test(msg: TestMessage):
    """Send a single push message to the provided token (debug/testing).

    Body JSON: { "token": "ExpoPushToken[xxx]", "title": "Hi", "body": "Test" }
    """
    to = msg.token
    title = msg.title or "Test Notification"
    body = msg.body or "This is a test"
    if not to:
        return {"error": "no token provided"}
    resp = send_expo_push([{"to": to, "sound": "default", "title": title, "body": body}])
    return {"sent": True, "response": resp}
