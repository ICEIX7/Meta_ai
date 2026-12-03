import re

FELINE_HEALTH_URL = "https://www.vet.cornell.edu/departments-centers-and-institutes/cornell-feline-health-center/health-information/feline-health-topics"
VETERINARY_ONCOLOGY_URL = "https://www.vet.cornell.edu/hospitals/services/oncology"


def health_subject(text: str) -> str:
    lowered = text.lower()
    if "แมว" in lowered or re.search(r"\b(cats?(?!\s+scans?\b)|kittens?|feline)\b", lowered):
        return "cat"
    if "สุนัข" in lowered or re.search(r"หมา(?!ย)", lowered) or re.search(r"\b(dogs?|puppies|puppy|canine)\b", lowered):
        return "dog"
    if "สัตว์เลี้ยง" in lowered or re.search(r"\b(pets?|animals?)\b", lowered):
        return "animal"
    return "unspecified"


def veterinary_url(text: str) -> str | None:
    subject = health_subject(text)
    if subject == "cat":
        return FELINE_HEALTH_URL
    if subject in {"dog", "animal"}:
        return VETERINARY_ONCOLOGY_URL if "มะเร็ง" in text or "cancer" in text.lower() else "https://www.vet.cornell.edu/hospitals"
    return None
