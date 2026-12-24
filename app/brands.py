"""Per-brand rules. Add a brand here to override the default."""
from dataclasses import dataclass

@dataclass(frozen=True)
class BrandConfig:
    allowed_actions: frozenset = frozenset({"reattempt", "address", "payment-mode", "rto"})

BRANDS: dict[str, BrandConfig] = {}

def config_for(brand):
    return BRANDS.get(brand, BrandConfig())
