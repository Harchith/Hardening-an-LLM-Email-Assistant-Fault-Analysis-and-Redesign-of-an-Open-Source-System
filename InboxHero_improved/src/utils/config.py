"""Settings read from the environment or a .env file. Nothing personal is hard-coded."""
import os
from dataclasses import dataclass

from dateutil.tz import gettz, tzlocal
from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class Settings:
    model: str = "openai/gpt-oss-20b"
    user_name: str = "the mailbox owner"
    timezone: str = ""          # empty means the time zone of this machine
    workers: int = 4            # model requests made at the same time
    body_chars: int = 1000      # how much of each message body is sent for triage

    @property
    def tz(self):
        return (gettz(self.timezone) if self.timezone else None) or tzlocal()


def load_settings() -> Settings:
    return Settings(
        model=os.getenv("INBOXHERO_MODEL") or Settings.model,
        user_name=os.getenv("INBOXHERO_USER_NAME") or Settings.user_name,
        timezone=os.getenv("INBOXHERO_TIMEZONE", ""),
        workers=max(1, int(os.getenv("INBOXHERO_WORKERS") or Settings.workers)),
    )
