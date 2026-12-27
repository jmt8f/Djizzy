from flask import Flask, jsonify, render_template, request
from config import APP_HOST, APP_PORT, state_lock, metrics, activity_log
from services import (
    load_saved_accounts, append_account,
    start_sessions_background, trigger_action, record_event
)

app = Flask(__name__)


@app.route("/")
def home():
    return render_template("index.html")


@app.route("/api/state")
def api_state():
    with state_lock:
        return jsonify({
            "metrics": dict(metrics),
            "logs": list(activity_log[:40]),
        })


@app.route("/api/session", methods=["POST"])
def api_session():
    body = request.get_json(silent=True) or {}
    active = bool(body.get("active", False))
    target_uid = str(body.get("target_uid", "")).strip()
    if active and target_uid and not target_uid.isdigit():
        return jsonify({"ok": False, "error": "Target UID يجب أن يكون أرقاماً"}), 400
    with state_lock:
        metrics["active_session"] = active
        metrics["target_uid"] = target_uid if active and target_uid else None
    record_event("info", f"تحديث حالة الجلسة: {'تشغيل' if active else 'إيقاف'}")
    return jsonify({"ok": True, "active": active, "target_uid": target_uid or None})


@app.route("/api/accounts", methods=["POST"])
def api_accounts():
    body = request.get_json(silent=True) or {}
    uid = str(body.get("uid", "")).strip()
    pw = str(body.get("password", "")).strip()
    if not uid.isdigit() or not pw:
        return jsonify({"ok": False, "error": "أدخل UID صحيحاً وكلمة مرور"}), 400
    accs = append_account(uid, pw)
    record_event("info", f"تم حفظ الحساب {uid}")
    return jsonify({"ok": True, "count": len(accs)})


@app.route("/api/connect", methods=["POST"])
def api_connect():
    start_sessions_background()
    return jsonify({"ok": True, "message": "بدأ الاتصال بالخلفية"})


@app.route("/api/action", methods=["POST"])
def api_action():
    body = request.get_json(silent=True) or {}
    action = str(body.get("action", "")).strip()
    ok, msg = trigger_action(action, body)
    return jsonify({"ok": ok, "message": msg}), (200 if ok else 400)


if __name__ == "__main__":
    load_saved_accounts()
    app.run(host=APP_HOST, port=APP_PORT, threaded=True, use_reloader=False)
