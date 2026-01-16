from __future__ import annotations

from functools import total_ordering

from pydantic import BaseModel


@total_ordering
class Version(BaseModel):
    """资产版本值对象。

    - 通过 :meth:`from_str` 可从字符串如 "v1.0" 或 "1.0" 解析。
    - 支持比较运算符，用于版本排序与状态计算。
    """

    major: int
    minor: int

    def __eq__(self, other: object) -> bool:  # type: ignore[override]
        if not isinstance(other, Version):
            return NotImplemented
        return (self.major, self.minor) == (other.major, other.minor)

    def __lt__(self, other: "Version") -> bool:
        if not isinstance(other, Version):
            return NotImplemented
        return (self.major, self.minor) < (other.major, other.minor)

    def __str__(self) -> str:
        """统一序列化格式为 "v{major}.{minor}"。"""

        return f"v{self.major}.{self.minor}"

    def __repr__(self) -> str:
        return f"Version(major={self.major}, minor={self.minor})"

    def __hash__(self) -> int:
        return hash((self.major, self.minor))

    @classmethod
    def from_str(cls, value: str) -> "Version":
        """从字符串解析版本。

        接受 "v1.0" 或 "1.0" 形式；内部统一转为 major/minor 整数。
        """

        text = value.strip()
        if not text:
            raise ValueError("Version string must not be empty")

        if text.lower().startswith("v"):
            text = text[1:]

        parts = text.split(".")
        if len(parts) != 2:
            raise ValueError(f"Invalid version string: {value!r}")

        try:
            major = int(parts[0])
            minor = int(parts[1])
        except ValueError as exc:  # 非数字将触发
            raise ValueError(f"Invalid version string: {value!r}") from exc

        if major < 0 or minor < 0:
            raise ValueError("Version numbers must be non-negative")

        return cls(major=major, minor=minor)


__all__ = ["Version"]
