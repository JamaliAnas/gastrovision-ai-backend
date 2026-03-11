from dataclasses import dataclass


@dataclass
class Principal:
    id: str
    email: str | None = None
    is_active: bool = True
