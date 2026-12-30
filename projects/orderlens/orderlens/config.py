import os
from dataclasses import dataclass, field

DEMO_KEY = "orderlens-local-demo-key"


@dataclass(frozen=True)
class Settings:
    database_url: str = field(default="sqlite:///./orderlens.db", repr=False)
    api_key: str = field(default=DEMO_KEY, repr=False)
    read_only_api_key: str | None = field(default=None, repr=False)

    def __post_init__(self):
        if self.read_only_api_key is None:
            return
        keys = (self.api_key, self.read_only_api_key)
        if self.api_key == self.read_only_api_key or DEMO_KEY in keys:
            raise ValueError("권한을 구분할 때는 데모 키와 다른 두 개의 서로 다른 키가 필요합니다.")
        if any(
            len(key) < 16 or not key.isascii() or not key.isprintable() or " " in key
            for key in keys
        ):
            raise ValueError("각 API 키는 공백 없는 출력 가능 ASCII 16자 이상이어야 합니다.")

    @classmethod
    def from_env(cls) -> "Settings":
        key = os.getenv("ORDERLENS_API_KEY", DEMO_KEY)
        if len(key) < 16:
            raise ValueError("ORDERLENS_API_KEY는 16자 이상이어야 합니다.")
        return cls(
            database_url=os.getenv("ORDERLENS_DATABASE_URL", "sqlite:///./orderlens.db"),
            api_key=key,
            read_only_api_key=os.getenv("ORDERLENS_READ_ONLY_API_KEY") or None,
        )
