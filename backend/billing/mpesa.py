import base64
from datetime import datetime

import requests
from django.conf import settings


def _base():
    return getattr(settings, "MPESA_BASE_URL", "https://sandbox.safaricom.co.ke")


def _token():
    r = requests.get(
        f"{_base()}/oauth/v1/generate?grant_type=client_credentials",
        auth=(settings.MPESA_CONSUMER_KEY, settings.MPESA_CONSUMER_SECRET), timeout=15,
    )
    r.raise_for_status()
    return r.json()["access_token"]


def stk_push(phone, amount, reference, description="Hospital bill"):
    """phone: +2547XXXXXXXX. Returns the CheckoutRequestID."""
    ts = datetime.now().strftime("%Y%m%d%H%M%S")
    password = base64.b64encode(
        f"{settings.MPESA_SHORTCODE}{settings.MPESA_PASSKEY}{ts}".encode()
    ).decode()
    callback = settings.MPESA_CALLBACK_URL
    token = getattr(settings, "MPESA_CALLBACK_TOKEN", "")
    if token:
        callback += ("&" if "?" in callback else "?") + f"token={token}"
    msisdn = phone.lstrip("+")
    payload = {
        "BusinessShortCode": settings.MPESA_SHORTCODE, "Password": password, "Timestamp": ts,
        "TransactionType": "CustomerPayBillOnline", "Amount": int(amount),
        "PartyA": msisdn, "PartyB": settings.MPESA_SHORTCODE, "PhoneNumber": msisdn,
        "CallBackURL": callback, "AccountReference": reference[:12],
        "TransactionDesc": description[:13],
    }
    r = requests.post(
        f"{_base()}/mpesa/stkpush/v1/processrequest", json=payload,
        headers={"Authorization": f"Bearer {_token()}"}, timeout=20,
    )
    data = r.json()
    if r.status_code != 200 or data.get("ResponseCode") != "0":
        raise RuntimeError(data.get("errorMessage") or data.get("ResponseDescription") or "STK push failed")
    return data["CheckoutRequestID"]