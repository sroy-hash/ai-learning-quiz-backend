"""Send one test email with the settings in .env and say exactly what failed.

    python -m scripts.email_check you@example.com
"""

import asyncio
import sys

from app.core.config import settings
from app.services.email import send_test_email


async def main(to_email: str) -> int:
    if settings.email_api_key:
        print(f"Sending over HTTPS with {settings.email_api_provider}")
    elif settings.smtp_configured:
        print(f"Sending through {settings.smtp_host}, port {settings.smtp_port}")
    sent, reason = await send_test_email(to_email)
    print("Sent. Check the inbox and the spam folder." if sent else f"Not sent: {reason}")
    return 0 if sent else 1


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    sys.exit(asyncio.run(main(sys.argv[1])))
