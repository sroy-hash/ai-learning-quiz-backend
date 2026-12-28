import os

os.environ.setdefault("JWT_SECRET", "test-secret-not-for-production-0123456789abcdef")
os.environ["SMTP_HOST"] = ""  # tests never send real email, whatever .env says
