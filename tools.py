"""Tools that let the agent look up US FDA drug labels via the public openFDA API."""

import requests

OPENFDA_URL = "https://api.fda.gov/drug/label.json"
MAX_SECTION_CHARS = 4000

# Top-level label keys that are metadata, not label text the agent should read.
NON_SECTION_KEYS = {
    "openfda",
    "id",
    "set_id",
    "version",
    "effective_time",
    "spl_product_data_elements",
}


def _list_sections(label: dict) -> list[str]:
    return [
        key for key, value in label.items()
        if key not in NON_SECTION_KEYS and isinstance(value, list)
    ]


def _join_unique(values: list[str]) -> str:
    # openFDA sometimes repeats the same name; dict.fromkeys dedupes while keeping order.
    return ", ".join(dict.fromkeys(values))


def search_drug_label(drug_name: str) -> dict:
    """Search US FDA drug labels by brand or generic name.

    Returns up to 3 matching labels with brand name, generic name, set_id, and available sections.
    """
    params = {
        # A space between clauses means OR in openFDA's query syntax.
        "search": f'openfda.brand_name:"{drug_name}" openfda.generic_name:"{drug_name}"',
        # More than one match, so the agent can tell e.g. plain Advil from combination products.
        "limit": 3,
    }
    try:
        response = requests.get(OPENFDA_URL, params=params, timeout=10)
    except requests.RequestException as e:
        return {"status": "error", "message": str(e)}

    # openFDA returns 404, not an empty list, when nothing matches.
    if response.status_code == 404:
        return {"status": "error", "message": f"No FDA label found for '{drug_name}'."}
    if not response.ok:
        return {"status": "error", "message": f"openFDA returned HTTP {response.status_code}."}

    matches = []
    for label in response.json().get("results", []):
        # Some labels have no "openfda" block at all.
        openfda = label.get("openfda", {})
        matches.append({
            "brand_name": _join_unique(openfda.get("brand_name", [])),
            "generic_name": _join_unique(openfda.get("generic_name", [])),
            "set_id": label.get("set_id", ""),
            "sections": _list_sections(label),
        })
    return {"status": "success", "matches": matches}


def get_label_section(set_id: str, section: str) -> dict:
    """Get the text of one section (e.g. 'warnings') of an FDA drug label, by its set_id.

    Use search_drug_label first to find the set_id and the available section names.
    """
    params = {"search": f'set_id:"{set_id}"', "limit": 1}
    try:
        response = requests.get(OPENFDA_URL, params=params, timeout=10)
    except requests.RequestException as e:
        return {"status": "error", "message": str(e)}

    if response.status_code == 404:
        return {"status": "error", "message": f"No label found with set_id '{set_id}'."}
    if not response.ok:
        return {"status": "error", "message": f"openFDA returned HTTP {response.status_code}."}

    results = response.json().get("results", [])
    if not results:
        return {"status": "error", "message": f"No label found with set_id '{set_id}'."}
    label = results[0]

    available_sections = _list_sections(label)
    if section not in available_sections:
        # Returning the valid names lets the agent correct itself and retry.
        return {
            "status": "error",
            "message": f"Section '{section}' is not on this label.",
            "available_sections": available_sections,
        }

    text = "\n".join(label[section])
    # Cap the size to control token cost; the flag tells the agent it saw only part.
    truncated = len(text) > MAX_SECTION_CHARS
    return {
        "status": "success",
        "set_id": set_id,
        "section": section,
        "text": text[:MAX_SECTION_CHARS],
        "truncated": truncated,
    }


if __name__ == "__main__":
    import json

    IBUPROFEN_SET_ID = "00653b7c-7099-487e-9a01-e89781c21323"
    checks = {
        "search: ibuprofen": search_drug_label("ibuprofen"),
        "search: Advil": search_drug_label("Advil"),
        "search: fake drug": search_drug_label("zyxquor"),
        "section: valid": get_label_section(IBUPROFEN_SET_ID, "warnings"),
        "section: invalid name": get_label_section(IBUPROFEN_SET_ID, "made_up_section"),
        "section: fake set_id": get_label_section("not-a-real-id-12345", "warnings"),
    }
    for name, result in checks.items():
        print(f"\n=== {name} ===")
        print(json.dumps(result, indent=2)[:600])
