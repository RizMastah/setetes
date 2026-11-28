"""Regenerate the README screenshots.

Needs the local stack with seeded demo data (`manage.py seed_demo`):
the API on http://localhost:8000 and the web app on http://localhost:3000
(`npm run build && npm run start` for production-like output).

    pip install playwright        # uses the installed Google Chrome, no browser download
    python docs/screenshots/capture.py

Only the local demo accounts created by seed_demo are used.
"""

import json
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path

from playwright.sync_api import Page, sync_playwright

WEB = "http://localhost:3000"
API = "http://localhost:8000"
OUT = Path(__file__).resolve().parent
ROOT = OUT.parent.parent
PASSWORD = "setetes-demo-2026"  # seed_demo's shared demo password
DESKTOP = {"width": 1280, "height": 820}
MOBILE = {"width": 390, "height": 844}


def first_event_id() -> int:
    with urllib.request.urlopen(f"{API}/api/v1/events/?page_size=1") as res:
        return json.load(res)["results"][0]["id"]


def login(page: Page, email: str) -> None:
    page.goto(f"{WEB}/masuk", wait_until="networkidle")
    page.get_by_label("Email").fill(email)
    page.get_by_label("Kata sandi").fill(PASSWORD)
    page.get_by_role("button", name="Masuk").last.click()
    page.wait_for_url("**/dasbor")
    page.wait_for_load_state("networkidle")


def shoot(page: Page, name: str, path: str, *, full_page: bool = False) -> None:
    page.goto(WEB + path, wait_until="networkidle")
    page.wait_for_timeout(500)
    page.screenshot(path=str(OUT / f"{name}.png"), full_page=full_page)
    print("saved", name)


def email_html() -> str:
    """Render the urgent-request email with the backend's own templates."""
    code = (
        "from django.template.loader import render_to_string\n"
        "body = render_to_string('notifications/email/urgent_request.txt', {"
        "'bags_needed': 3, 'blood_type': 'O+', 'component': 'PRC', 'unit': 'UDD Demo Tangerang Selatan',"
        "'deadline_display': 'Selasa, 1 Desember 2026 17.00', 'unit_address': 'Jl. Contoh Raya No. 10, Serpong',"
        "'frontend_url': 'https://setetes.vercel.app'})\n"
        "print(render_to_string('notifications/email/layout.html', {"
        "'subject': 'Dibutuhkan segera: darah O+', 'body': body.split('\\n--\\n')[0].strip(),"
        "'action_url': 'https://setetes.vercel.app/dasbor#permintaan', 'action_label': 'Saya bisa datang'}))\n"
    )
    python = ROOT / "backend" / (".venv/Scripts/python.exe" if sys.platform == "win32" else ".venv/bin/python")
    return subprocess.run(
        [str(python), "manage.py", "shell", "--no-imports", "-c", code],
        cwd=ROOT / "backend",
        capture_output=True,
        text=True,
        check=True,
    ).stdout


def main() -> None:
    event_id = first_event_id()
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome")
        common = {"locale": "id-ID", "timezone_id": "Asia/Jakarta", "device_scale_factor": 2}

        desk = browser.new_context(viewport=DESKTOP, **common).new_page()
        shoot(desk, "home-desktop", "/", full_page=True)
        shoot(desk, "event-detail-desktop", f"/acara/{event_id}")

        phone = browser.new_context(viewport=MOBILE, is_mobile=True, has_touch=True, **common).new_page()
        shoot(phone, "home-mobile", "/")
        shoot(phone, "events-mobile", "/acara")
        shoot(phone, "register-mobile", "/daftar")
        login(phone, "donor@setetes.test")
        shoot(phone, "dashboard-mobile", "/dasbor")

        admin = browser.new_context(viewport=DESKTOP, **common).new_page()
        admin.goto(f"{API}/admin/login/", wait_until="networkidle")
        admin.fill("#id_username", "staf@setetes.test")
        admin.fill("#id_password", PASSWORD)
        admin.click("input[type=submit]")
        admin.goto(f"{API}/admin/events/booking/", wait_until="networkidle")
        admin.screenshot(path=str(OUT / "admin-bookings.png"))
        print("saved admin-bookings")

        with tempfile.NamedTemporaryFile("w", suffix=".html", delete=False, encoding="utf-8") as fh:
            fh.write(email_html())
        mail = browser.new_context(viewport={"width": 640, "height": 760}, **common).new_page()
        mail.goto(Path(fh.name).as_uri())
        mail.screenshot(path=str(OUT / "email-urgent.png"), full_page=True)
        print("saved email-urgent")
        browser.close()


if __name__ == "__main__":
    main()
