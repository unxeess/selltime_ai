from dataclasses import dataclass


@dataclass
class AdFeatures:
    title: str | None = None
    description: str | None = None
    price: float | None = None
    category_name: str | None = None
    parent_category_name: str | None = None
    region: str | None = None
    city: str | None = None
    user_type: str | None = None
    item_seq_number: float | None = None
    deal_probability: float | None = None
    has_image: int | None = None
    param_1: str | None = None
    param_2: str | None = None
    param_3: str | None = None
    activation_date: str | None = None
