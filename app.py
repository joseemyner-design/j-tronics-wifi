import os, time, base64, datetime, requests
from flask import Flask, request, jsonify, render_template_string
app = Flask(__name__)
PACKAGES = {"k5": {"name": "1 Hour - Ksh 5", "price": 5}, "k10": {"name": "2 Hours - Ksh 10", "price": 10}, "k20": {"name": "5 Hours - Ksh 20", "price": 20}, "k30": {"name": "1 Day - Ksh 30", "price": 30}, "k50": {"name": "2 Days - Ksh 50", "price": 50}, "k100": {"name": "5 Days - Ksh 100", "price": 100}, "k200": {"name": "14 Days - Ksh 200", "price": 200}, "k350": {"name": "30 Days - Ksh 350", "price": 350}}
payments = {}
paid_macs = {}
HTML = "<html><head><meta name='viewport' content='width=device-width,initial-scale=1'></head><body style='font-family:Arial;text-align:center;padding:20px'><h1>J TRONICS WiFi</h1><p>Choose package, pay via M-Pesa STK Push</p>{% for k,v in pkgs.items() %}<div style='border:1px solid #ddd;border-radius:12px;padding:15px;margin:10px'><h3>{{v.name}} - KES {{v.price}}</h3><form action='/pay' method='POST'><input name='phone' placeholder='07XXXXXXXX' required><input type='hidden' name='pkg' value='{{k}}'><br><br><button style='background:#4CAF50;color:white;padding:12px 20px;border:none;border-radius:8px'>Select {{v.name}}</button></form></div>{% endfor %}</body></html>"
PAY_HTML = "<html><head><meta name='viewport' content='width=device-width,initial-scale=1'><meta http-equiv='refresh' content='5;url=/pay?phone={{ phone }}&pkg={{ pkg }}'></head><body style='font-family:Arial;text-align:center;padding:20px'><h2>Pay KES {{price}} for {{name}}</h2><p>Check your phone - STK Push sent.<br>Enter your M-Pesa PIN to complete.</p><p>Waiting... Page refreshes.</p><p>Phone: {{phone}}</p>{% if paid %}<h1 style='color:green'>PAID! Internet ON</h1>{% endif %}</body></html>"

SHORTCODE = os.environ.get("MPESA_SHORTCODE", "7883146")
TILL = "9806795"
PASSKEY = os.environ.get("MPESA_PASSKEY", "")
BASE_URL = os.environ.get("MPESA_CALLBACK_BASE", "https://j-tronics-wifi-2.onrender.com")

def get_token():
    key = os.environ.get("MPESA_CONSUMER_KEY", "")
    secret = os.environ.get("MPESA_CONSUMER_SECRET", "")
    r = requests.get("https://api.safaricom.co.ke/oauth/v1/generate?grant_type=client_credentials", auth=(key, secret), timeout=20)
    return r.json().get("access_token", "")

def stk_push(phone07, amount):
    phone254 = "254" + phone07[1:] if phone07.startswith("0") else phone07
    ts = datetime.datetime.now().strftime("%Y%m%d%H%M%S")
    pwd = base64.b64encode(f"{SHORTCODE}{PASSKEY}{ts}".encode()).decode()
    token = get_token()
    r = requests.post("https://api.safaricom.co.ke/mpesa/stkpush/v1/processrequest",
        headers={"Authorization": f"Bearer {token}"},
        json={"BusinessShortCode": SHORTCODE, "Password": pwd, "Timestamp": ts,
              "TransactionType": "CustomerBuyGoodsOnline", "Amount": int(amount),
              "PartyA": phone254, "PartyB": TILL, "PhoneNumber": phone254,
              "CallBackURL": f"{BASE_URL}/stk-callback",
              "AccountReference": "WiFi", "TransactionDesc": "WiFi Payment"}, timeout=30)
    print("STK:", r.text, flush=True)
    return r.json()

@app.route("/")
def home():
    return render_template_string(HTML, pkgs=PACKAGES)
@app.route("/pay", methods=["GET", "POST"])
def pay():
    phone = request.values.get("phone","").strip()
    mac = request.values.get("mac","").upper()
    pkg = request.values.get("pkg","k5")
    payments.setdefault(phone, {"pkg": pkg, "paid": False})
    if mac: payments[phone]["mac"] = mac
    v = PACKAGES[pkg]
    if request.method == "POST":
        stk_push(phone, v["price"])
    return render_template_string(PAY_HTML, price=v["price"], name=v["name"], phone=phone, pkg=pkg, paid=payments[phone]["paid"])
@app.route("/stk-callback", methods=["POST"])
def stk_callback():
    data = request.get_json(force=True, silent=True) or {}
    print("STK CALLBACK:", data, flush=True)
    try:
        cb = data.get("Body", {}).get("stkCallback", {})
        if cb.get("ResultCode") == 0:
            meta = {x.get("Name"): x.get("Value") for x in cb.get("CallbackMetadata", {}).get("Item", [])}
            phone254 = str(meta.get("PhoneNumber", ""))
            phone07 = "0" + phone254[3:] if phone254.startswith("254") else phone254
            if phone07 in payments:
                payments[phone07]["paid"] = True
                m = payments[phone07].get("mac")
            if m:
                paid_macs[m] = {"phone": phone07, "pkg": payments[phone07]["pkg"], "expires": time.time() + 3600}
    except Exception as e:
        print("CB ERR", e, flush=True)
    return jsonify({"ResultCode": 0, "ResultDesc": "Accepted"})
@app.route("/c2b/validation", methods=["POST"])
def validation():
    return jsonify({"ResultCode": 0, "ResultDesc": "Accepted"})
@app.route("/c2b/confirmation", methods=["POST"])
def confirmation():
    data = request.get_json(force=True, silent=True) or {}
    phone = str(data.get("MSISDN",""))
    if phone.startswith("254"):
        phone = "0" + phone[3:]
    if phone in payments:
        payments[phone]["paid"] = True
    return jsonify({"ResultCode": 0, "ResultDesc": "Accepted"})
@app.route("/health")
def health():
    return "OK"
@app.route("/register-c2b")
def register_c2b():
    key = os.environ.get("MPESA_CONSUMER_KEY", "")
    secret = os.environ.get("MPESA_CONSUMER_SECRET", "")
    shortcode = os.environ.get("MPESA_SHORTCODE", "7883146")
    base = os.environ.get("MPESA_CALLBACK_BASE", "https://j-tronics-wifi-2.onrender.com")
    auth = base64.b64encode(f"{key}:{secret}".encode()).decode()
    r = requests.get("https://api.safaricom.co.ke/oauth/v1/generate?grant_type=client_credentials", headers={"Authorization": f"Basic {auth}"}, timeout=20)
    token = r.json().get("access_token", "")
    r2 = requests.post("https://api.safaricom.co.ke/mpesa/c2b/v2/registerurl", headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"}, json={"ShortCode": shortcode, "ResponseType": "Completed", "ConfirmationURL": f"{base}/c2b/confirmation", "ValidationURL": f"{base}/c2b/validation"}, timeout=20)
    return r2.text
@app.route("/paid-macs")
def paid_macs_list():
    now = time.time()
    out = []
    for mac, v in list(paid_macs.items()):
        if v["expires"] > now:
            out.append(mac)
    return "\n".join(out), 200, {"Content-Type": "text/plain"}

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 10000)))
