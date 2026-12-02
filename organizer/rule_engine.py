
def evaluate_rules(filename: str, rules: list[dict]) -> dict | None:
    """
    Dosya adını aktif kurallarla karşılaştırır.

    Öncelik sırasına göre ilk eşleşen kuralı döndürür.
    Eşleşme yoksa None döndürür.
    """

    if not isinstance(filename, str):
        raise TypeError("filename must be a string.")

    if not filename.strip():
        raise ValueError("filename cannot be empty.")

    if not isinstance(rules, list):
        raise TypeError("rules must be a list.")

    filename = filename.casefold()

    # Önceliğe göre sırala (küçük sayı = yüksek öncelik)
    sorted_rules = sorted(
        rules,
        key=lambda rule: rule["priority"]
    )

    for rule in sorted_rules:

        if not isinstance(rule, dict):
            raise TypeError("Each rule must be a dictionary.")

        if not rule["enabled"]:
            continue

        keywords = rule["keywords"]

        for keyword in keywords:

            if not isinstance(keyword, str):
                raise TypeError("Keywords must be strings.")

            keyword = keyword.strip()

            if not keyword:
                continue

            if keyword.casefold() in filename:
                return rule.copy()

    return None
