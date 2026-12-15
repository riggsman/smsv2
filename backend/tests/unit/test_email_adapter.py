from app.adapters import email as email_module
from app.adapters.email import EmailAdapter


class FakeSMTP:
    instances = []

    def __init__(self, host, port, timeout=None):
        self.host = host
        self.port = port
        self.timeout = timeout
        self.tls = False
        self.login_args = None
        self.message = None
        FakeSMTP.instances.append(self)

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False

    def starttls(self):
        self.tls = True

    def login(self, username, password):
        self.login_args = (username, password)

    def send_message(self, message):
        self.message = message


def test_email_adapter_sets_deliverability_headers(monkeypatch):
    FakeSMTP.instances = []
    monkeypatch.setattr(email_module.smtplib, "SMTP", FakeSMTP)

    adapter = EmailAdapter(
        smtp_host="smtp.gmail.com",
        smtp_port=587,
        smtp_username="wireitapp@gmail.com",
        smtp_password="secret",
        from_email="wireitapp@gmail.com",
        from_name="EduSphere",
    )
    sent = adapter.send(
        to_email="eyamberigobert2017@gmail.com",
        subject="Your EduSphere invitation",
        body_text="Complete registration",
        body_html="<p>Complete registration</p>",
    )

    assert sent is True
    server = FakeSMTP.instances[-1]
    assert server.tls is True
    assert server.login_args == ("wireitapp@gmail.com", "secret")
    message = server.message
    assert message["Date"]
    assert message["Message-ID"].endswith("@gmail.com>")
    assert "EduSphere" in message["From"]
    assert "wireitapp@gmail.com" in message["From"]
    assert message["Reply-To"] == "wireitapp@gmail.com"
    assert message["To"] == "eyamberigobert2017@gmail.com"
    assert message.get_content_type() == "multipart/mixed"
    assert any(part.get_content_type() == "multipart/alternative" for part in message.walk())
