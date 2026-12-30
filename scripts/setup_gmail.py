"""One-time Gmail sender setup on macOS. No reset codes or passwords in logs."""
import os
import smtplib
import subprocess
import sys
import tempfile
import webbrowser
from pathlib import Path

from email_validator import EmailNotValidError, validate_email

from backend.services.recovery_mail import GMAIL_ACCOUNT, KEYCHAIN_SERVICE, gmail_settings


def dialog(script: str, *args: str) -> str:
    # Only non-secret prompts are passed as arguments. The answer stays in a pipe.
    result = subprocess.run(
        ["/usr/bin/osascript", "-", *args],
        input=script, text=True, capture_output=True, check=False,
    )
    if result.returncode:
        if "(-128)" in result.stderr:
            raise SystemExit("Setup cancelled.")
        raise SystemExit("Could not display Gmail setup. Open it in a signed-in Mac desktop session.")
    return result.stdout.strip()


def notice(message: str):
    dialog('''on run argv
        display dialog (item 1 of argv) with title "Fake Detection System" buttons {"OK"} default button "OK"
    end run''', message)


def save_sender(address: str, password: str):
    from keyring.backends.macOS import Keyring

    GMAIL_ACCOUNT.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=GMAIL_ACCOUNT.parent,
                                     delete=False) as marker:
        marker.write(address + "\n")
    path = Path(marker.name)
    try:
        Keyring().set_password(KEYCHAIN_SERVICE, address, password)
        path.replace(GMAIL_ACCOUNT)
    finally:
        path.unlink(missing_ok=True)


def main():
    if sys.platform != "darwin" or "SMTP_HOST" in os.environ:
        raise SystemExit("Use this setup on macOS without an SMTP_HOST override.")
    initial = GMAIL_ACCOUNT.read_text().strip() if GMAIL_ACCOUNT.exists() else ""
    address = dialog('''on run argv
        set choice to display dialog "Which Gmail account should send password reset codes? Use an account you control." default answer (item 1 of argv) with title "Set up recovery email"
        return text returned of choice
    end run''', initial)
    try:
        address = validate_email(address, check_deliverability=False).normalized
    except EmailNotValidError:
        notice("Enter a valid email address and start setup again.")
        return 1

    action = dialog('''return button returned of (display dialog "You need a Google app password for this account. If needed, enable 2-Step Verification and create an app password named Fake Detection System." buttons {"Cancel", "I have one", "Open Google"} default button "Open Google" cancel button "Cancel" with title "Gmail setup")''')
    if action == "Open Google":
        webbrowser.open("https://myaccount.google.com/apppasswords")
    password = dialog('''return text returned of (display dialog "Paste the 16-character Google app password here. Do not enter your regular Google password. After Gmail verifies it, the app password will be saved in this Mac’s Keychain." default answer "" with hidden answer with title "Fake Detection System")''')
    password = "".join(password.split())
    if len(password) != 16 or not password.isascii():
        notice("Expected a 16-character app password. Nothing was saved.")
        return 1
    settings = gmail_settings(address, password)
    try:
        with settings.connect() as smtp:
            if smtp.noop()[0] != 250:
                raise smtplib.SMTPException()
    except smtplib.SMTPAuthenticationError:
        notice("Google rejected the sender or app password. Check the Google account and create a new app password.")
        return 1
    except (OSError, smtplib.SMTPException):
        notice("Gmail could not be reached securely. Check your network and try again.")
        return 1
    try:
        save_sender(address, password)
    except Exception:
        notice("Could not save Gmail settings. Check Keychain access and project folder permissions.")
        return 1

    action = dialog('''return button returned of (display dialog "Gmail is connected. Would you like to send one delivery check to the sender’s own inbox?" buttons {"Finish", "Send test"} default button "Finish" with title "Recovery email")''')
    if action == "Send test":
        try:
            settings.send(address, "Fake Detection System delivery check",
                          "This is a test of password recovery email delivery. No password was changed.")
        except (OSError, smtplib.SMTPException):
            notice("Settings saved, but Gmail did not confirm the test message. Check your Gmail settings.")
            return 1
        notice("Gmail accepted the test. Check your inbox and spam folder for the delivery check.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
