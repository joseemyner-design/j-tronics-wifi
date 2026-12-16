import os, time
from flask import Flask, request, jsonify, render_template_string
app = Flask(__name__)
PACKAGES = {"k5": {"name": "1 Hour - Ksh 5", "price": 5}, "k10": {"name": "2 Hours - Ksh 10", "price": 10}, "k20": {"name": "5 Hours - Ksh 20", "price": 20}, "k30": {"name": "1 Day - Ksh 30", "price": 30}, "k50": {"name": "2 Days - Ksh 50", "price": 50}, "k100": {"name": "5 Days - Ksh 100", "price": 100}, "k200": {"name": "14 Days - Ksh 200", "price": 200}, "k350": {"name": "30 Days - Ksh 350", "price": 350}}
payments = {}
HTML = "<html><head><meta name='viewport' content='width=device-width,initial-scale=1'></head><body style='font-family:Arial;text-align:center;padding:20px'><h1>J TRONICS WiFi</h1><p>Choose package, pay to Till <b>9806795</b></p>{% for k,v in pkgs.items() %}<div style='border:1px solid #ddd;border-radius:12px;padding:15px;margin:10px'><h3>{{v.name}} - KES {{v.price}}</h3><form action='/pay' method='POST'><input name='phone' placeholder='07XXXXXXXX' required><input type='hidden' name='pkg' value='{{k}}'><br><br><button style='background:#4CAF50;color:white;padding:12px 20px;border:none;border-radius:8px'>Select {{v.name}}</button></form></div>{% endfor %}</body></html>"
PAY_HTML = "<html><head><meta name='viewport' content='width=device-width,initial-scale=1'><meta http-equiv='refresh' content='5;url=/pay?phone={{ phone }}&pkg={{ pkg }}'></head><body style='font-family:Arial;text-align:center;padding:20px'><h2>Pay KES {{price}} for {{name}}</h2><p>1. Go to M-Pesa > Buy Goods<br>2. Till: <b>9806795</b><br>3. Amount: <b>{{price}}</b><br>4. Enter PIN</p><p>Waiting... Page refreshes.</p><p>Phone: {{phone}}</p>{% if paid %}<h1 style='color:green'>PAID! Internet ON</h1>{% endif %}</body></html>"
@app.route("/")
def home():
    return render_template_string(HTML, pkgs=PACKAGES)
@app.route("/pay", methods=["GET", "POST"])
def pay():
    phone = request.values.get("phone","").strip()
    pkg = request.values.get("pkg","k5")
    payments.setdefault(phone, {"pkg": pkg, "paid": False})
    v = PACKAGES[pkg]
    return render_template_string(PAY_HTML, price=v["price"], name=v["name"], phone=phone, pkg=pkg, paid=payments[phone]["paid"])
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
    import base64, requests
    key = os.environ.get("MPESA_CONSUMER_KEY", "")
    secret = os.environ.get("MPESA_CONSUMER_SECRET", "")
    shortcode = os.environ.get("MPESA_SHORTCODE", "7883146")
    base = os.environ.get("MPESA_CALLBACK_BASE", "https://j-tronics-wifi-2.onrender.com")
    auth = base64.b64encode(f"{key}:{secret}".encode()).decode()
    r = requests.get("https://api.safaricom.co.ke/oauth/v1/generate?grant_type=client_credentials", headers={"Authorization": f"Basic {auth}"}, timeout=20)
    token = r.json().get("access_token", "")
    r2 = requests.post("https://api.safaricom.co.ke/mpesa/c2b/v2/registerurl", headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"}, json={"ShortCode": shortcode, "ResponseType": "Completed", "ConfirmationURL": f"{base}/c2b/confirmation", "ValidationURL": f"{base}/c2b/validation"}, timeout=20)
    return r2.text
if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 10000)))
