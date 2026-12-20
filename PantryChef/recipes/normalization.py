MEAL_TYPE_NAMES = {
    "sniadanie": "śniadanie",
    "śniadanie": "śniadanie",
    "obiad": "obiad",
    "kolacja": "kolacja",
    "deser": "deser",
    "przekaska": "przekąska",
    "przekąska": "przekąska",
}

API_MEAL_TYPE_NAMES = {
    "śniadanie": "sniadanie",
    "obiad": "obiad",
    "kolacja": "kolacja",
    "deser": "deser",
    "przekąska": "przekaska",
}


def canonical_meal_type(value):
    normalized = value.strip().lower()
    return MEAL_TYPE_NAMES.get(normalized, normalized)


def api_meal_type_name(value):
    canonical = canonical_meal_type(value)
    return API_MEAL_TYPE_NAMES.get(canonical, canonical)
