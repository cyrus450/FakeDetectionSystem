"""Password reset delivery. Only the backend handles SMTP credentials."""
import os
import smtplib
import ssl
from contextlib import contextmanager
from dataclasses import dataclass, field
from email.message import EmailMessage
from email.utils import formatdate, make_msgid
from pathlib import Path

from email_validator import validate_email

GMAIL_ACCOUNT = Path(__file__).resolve().parents[2] / ".local" / "gmail-sender"
KEYCHAIN_SERVICE = "FakeDetectionSystem SMTP"


@dataclass(frozen=True)
class MailSettings:
    host: str
    port: int
    sender: str
    username: str = ""
    password: str = field(default="", repr=False)

    def __post_init__(self):
        if not self.host or not 1 <= self.port <= 65535:
            raise ValueError("Invalid SMTP server or port")
        validate_email(self.sender, check_deliverability=False)
        if bool(self.username) != bool(self.password):
            raise ValueError("SMTP username and password must be configured together")

    @contextmanager
    def connect(self):
        tls = ssl.create_default_context()
        if self.port == 465:
            server = smtplib.SMTP_SSL(self.host, self.port, timeout=10, context=tls)
        else:
            server = smtplib.SMTP(self.host, self.port, timeout=10)
        with server:
            if self.port != 465:
                server.starttls(context=tls)
            if self.username:
                server.login(self.username, self.password)
            yield server

    def send(self, recipient: str, subject: str, body: str):
        message = EmailMessage()
        message["From"] = self.sender
        message["To"] = recipient
        message["Date"] = formatdate(localtime=True)
        message["Message-ID"] = make_msgid(domain=self.sender.rsplit("@", 1)[1])
        message["Subject"] = subject
        message.set_content(body)
        with self.connect() as smtp:
            smtp.send_message(message, from_addr=self.sender, to_addrs=[recipient])


def gmail_settings(address: str, password: str) -> MailSettings:
    # Never pass a Keychain credential to a host supplied by a config file.
    return MailSettings("smtp.gmail.com", 587, address, address, password)


def mail_settings() -> MailSettings | None:
    if "SMTP_HOST" in os.environ:
        host = os.environ["SMTP_HOST"].strip()
        if not host:
            return None
        return MailSettings(host, int(os.getenv("SMTP_PORT", "587")),
                            os.getenv("SMTP_FROM", "").strip(), os.getenv("SMTP_USER", ""),
                            os.getenv("SMTP_PASSWORD", ""))
    if not GMAIL_ACCOUNT.exists():
        return None

    from keyring.backends.macOS import Keyring

    address = GMAIL_ACCOUNT.read_text(encoding="utf-8").strip()
    password = Keyring().get_password(KEYCHAIN_SERVICE, address)
    if not password:
        raise ValueError("Missing Gmail app password")
    return gmail_settings(address, password)
