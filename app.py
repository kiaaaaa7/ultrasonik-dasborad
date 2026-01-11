from flask import Flask, request, jsonify, render_template
import mysql.connector
from datetime import datetime, timedelta

app = Flask(__name__)

DB = {
    "host": "localhost",
    "user": "root",
    "password": "",
    "database": "sensor"
}

latest_realtime = {}

def db():
    return mysql.connector.connect(**DB)


@app.route("/")
def index():
    return render_template("dashboard.html")


@app.route("/api/realtime", methods=["POST"])
def realtime_post():
    global latest_realtime
    data = request.get_json(force=True) or {}
    latest_realtime = data

    if "distance" in data:
        c = db()
        cur = c.cursor()
        cur.execute(
            "INSERT INTO ultrasonic (distance) VALUES (%s)",
            (data["distance"],)
        )
        c.commit()
        cur.close()
        c.close()

    return jsonify({"status": "ok"})


@app.route("/api/realtime", methods=["GET"])
def realtime_get():
    return jsonify(latest_realtime)


@app.route("/api/statistics")
def statistics():
    period = request.args.get("period", "24h")

    if period == "1h":
        delta = timedelta(hours=1)
        bucket = "%H:%i"
    elif period == "7d":
        delta = timedelta(days=7)
        bucket = "%Y-%m-%d"
    else:
        delta = timedelta(hours=24)
        bucket = "%H:%i"

    since = datetime.now() - delta

    c = db()
    cur = c.cursor(dictionary=True)

    cur.execute("""
        SELECT
            AVG(distance) AS avg_distance,
            MIN(distance) AS min_distance,
            MAX(distance) AS max_distance
        FROM ultrasonic
        WHERE timestamp >= %s
    """, (since,))
    stats = cur.fetchone()

    cur.execute(f"""
        SELECT
            DATE_FORMAT(timestamp, '{bucket}') AS time_bucket,
            AVG(distance) AS avg_distance
        FROM ultrasonic
        WHERE timestamp >= %s
        GROUP BY time_bucket
        ORDER BY time_bucket
    """, (since,))
    history = cur.fetchall()

    cur.close()
    c.close()

    return jsonify({
        "statistics": stats,
        "history": history
    })


@app.route("/api/alarms", methods=["GET"])
def get_alarms():
    c = db()
    cur = c.cursor(dictionary=True)
    cur.execute("""
        SELECT id, time_str, label AS medicine_name, enabled
        FROM alarms
        ORDER BY time_str
    """)
    rows = cur.fetchall()
    cur.close()
    c.close()
    return jsonify(rows)


@app.route("/api/alarms", methods=["POST"])
def create_alarm():
    d = request.get_json(force=True)

    c = db()
    cur = c.cursor()
    cur.execute(
        "INSERT INTO alarms (time_str, label, enabled) VALUES (%s,%s,1)",
        (d["time_str"], d["medicine_name"])
    )
    c.commit()
    cur.close()
    c.close()
    return jsonify({"status": "success"})


@app.route("/api/alarms/<int:i>/toggle", methods=["POST"])
def toggle_alarm(i):
    c = db()
    cur = c.cursor()
    cur.execute("UPDATE alarms SET enabled = NOT enabled WHERE id=%s", (i,))
    c.commit()
    cur.close()
    c.close()
    return jsonify({"status": "success"})


@app.route("/api/alarms/<int:i>", methods=["DELETE"])
def delete_alarm(i):
    c = db()
    cur = c.cursor()
    cur.execute("DELETE FROM alarms WHERE id=%s", (i,))
    c.commit()
    cur.close()
    c.close()
    return jsonify({"status": "success"})


@app.route("/api/alarms/active")
def active_alarms():
    c = db()
    cur = c.cursor(dictionary=True)
    cur.execute("""
        SELECT time_str, label AS medicine_name
        FROM alarms
        WHERE enabled = 1
        ORDER BY time_str
    """)
    rows = cur.fetchall()
    cur.close()
    c.close()
    return jsonify(rows)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)