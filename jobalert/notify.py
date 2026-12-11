"""Alerts about new jobs (Windows toast, Telegram, email) and the jobs.html report."""

import base64
import datetime as dt
import html
import logging
import smtplib
import subprocess
import urllib.parse
import urllib.request
from email.mime.text import MIMEText

from jobalert import paths

log = logging.getLogger(__name__)


def job_line(j):
    return f"{j['title']} — {j['company']} ({j['source']})"


def notify_desktop(title, message, url):
    x = lambda s: html.escape(s, quote=True)
    xml = (f'<toast activationType="protocol" launch="{x(url)}"><visual><binding template="ToastGeneric">'
           f'<text>{x(title)}</text><text>{x(message)}</text></binding></visual></toast>')
    ps = f"""
[Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType=WindowsRuntime] | Out-Null
[Windows.Data.Xml.Dom.XmlDocument, Windows.Data.Xml.Dom.XmlDocument, ContentType=WindowsRuntime] | Out-Null
$doc = New-Object Windows.Data.Xml.Dom.XmlDocument
$doc.LoadXml(@'
{xml}
'@)
$app = '{{1AC14E77-02E7-4E5D-B744-2EB1AE5198B7}}\\WindowsPowerShell\\v1.0\\powershell.exe'
[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier($app).Show([Windows.UI.Notifications.ToastNotification]::new($doc))
"""
    encoded = base64.b64encode(ps.encode("utf-16-le")).decode()
    subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-EncodedCommand", encoded],
                   check=True, capture_output=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


def notify_telegram(tg, jobs, header):
    lines = [f"<b>{html.escape(header)}</b>"]
    for j in jobs:
        lines.append(f'• <a href="{html.escape(j["url"])}">{html.escape(j["title"])}</a>'
                     f' — {html.escape(j["company"])} <i>({j["source"]})</i>')
    # Telegram caps messages at 4096 chars; send in chunks.
    chunk = ""
    for line in lines:
        if len(chunk) + len(line) > 3800:
            _tg_send(tg, chunk)
            chunk = ""
        chunk += line + "\n"
    if chunk:
        _tg_send(tg, chunk)


def _tg_send(tg, text):
    data = urllib.parse.urlencode({"chat_id": tg["chat_id"], "text": text,
                                   "parse_mode": "HTML", "disable_web_page_preview": "true"}).encode()
    urllib.request.urlopen(f"https://api.telegram.org/bot{tg['bot_token']}/sendMessage", data, timeout=30)


def notify_email(em, jobs, header):
    body = "\n\n".join(f"{job_line(j)}\n{j['location']}  {j['salary']}\n{j['url']}" for j in jobs)
    msg = MIMEText(body, "plain", "utf-8")
    msg["Subject"], msg["From"], msg["To"] = header, em["username"], em["to"]
    with smtplib.SMTP(em["smtp_host"], em["smtp_port"], timeout=30) as s:
        s.starttls()
        s.login(em["username"], em["app_password"])
        s.send_message(msg)


def notify(cfg, jobs, header):
    n = cfg["notify"]
    if n.get("desktop"):
        if len(jobs) == 1:
            msg, url = job_line(jobs[0]), jobs[0]["url"]
        else:
            msg = "\n".join(job_line(j) for j in jobs[:3])
            if len(jobs) > 3:
                msg += f"\n+{len(jobs) - 3} more"
            url = paths.REPORT_PATH.as_uri()
        try:
            notify_desktop(header, msg, url)
        except Exception:
            log.exception("Desktop notification failed")
    if (n.get("telegram") or {}).get("enabled"):
        try:
            notify_telegram(n["telegram"], jobs, header)
        except Exception:
            log.exception("Telegram notification failed")
    if (n.get("email") or {}).get("enabled"):
        try:
            notify_email(n["email"], jobs, header)
        except Exception:
            log.exception("Email notification failed")



def write_report(con, new_ids):
    # applied and archived jobs are done with: they're left out, as on the main lists in the UI
    rows = con.execute("SELECT * FROM jobs WHERE archived_at='' AND status<>'applied'"
                       " ORDER BY first_seen DESC, posted DESC").fetchall()
    e = html.escape
    trs = "".join(
        f'<tr class="{"new" if r["id"] in new_ids else ""}"><td>{e(r["first_seen"][:16].replace("T", " "))}</td>'
        f'<td><a href="{e(r["url"])}" target="_blank">{e(r["title"])}</a></td><td>{e(r["company"])}</td>'
        f'<td>{e(r["location"])}</td><td>{e(r["salary"])}</td><td>{e(r["deadline"])}</td><td>{e(r["source"])}</td></tr>'
        for r in rows)
    paths.REPORT_PATH.write_text(f"""<!doctype html><html><head><meta charset="utf-8"><title>Tech jobs</title>
<style>body{{font-family:Segoe UI,sans-serif;margin:24px;background:#fff;color:#222}}
table{{border-collapse:collapse;width:100%}}td,th{{padding:6px 10px;border-bottom:1px solid #ddd;text-align:left;font-size:14px}}
tr.new{{background:#fff6d6}}a{{color:#0a58ca}}</style></head><body>
<h2>Tech jobs in Bangladesh — {len(rows)} tracked</h2>
<p>Updated {dt.datetime.now():%Y-%m-%d %H:%M}. Highlighted rows are new since the last check.</p>
<table><tr><th>First seen</th><th>Title</th><th>Company</th><th>Location</th><th>Salary</th><th>Deadline</th><th>Source</th></tr>
{trs}</table></body></html>""", encoding="utf-8")
