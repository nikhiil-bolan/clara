import re

_NUMBER = re.compile(r"(?<!\w)(?:[$€£₹]\s*)?\d+(?:[,.]\d+)*(?:\s?(?:%|kg|g|mg|km|m|cm|mm|°c|°f|usd|inr|eur|gbp))?(?!\w)", re.IGNORECASE)
_NEGATION = re.compile(r"\b(?:no|not|never|without|cannot|can't|won't|isn't|aren't|doesn't|don't|didn't|mustn't|neither|nor|unless|except)\b", re.IGNORECASE)
_QUOTED = re.compile(r"[\"“”]([^\"“”]{3,300})[\"“”]")
_URL = re.compile(r"\bhttps?://[^\s)\]}>,]+")


def _normalize_number(value: str) -> str:
    return re.sub(r"[\s,]", "", value).lower()


def protected_detail_warnings(source: str, output: str) -> list[str]:
    """Flag high-risk omissions; this is a conservative warning, not a semantic proof."""
    warnings = []
    source_numbers = {_normalize_number(x) for x in _NUMBER.findall(source)}
    output_numbers = {_normalize_number(x) for x in _NUMBER.findall(output)}
    for missing in sorted(source_numbers - output_numbers):
        warnings.append("A numeric value, date, unit or currency from the source may be missing.")
        break
    source_negations = _NEGATION.findall(source)
    output_negations = _NEGATION.findall(output)
    if len(output_negations) < len(source_negations):
        warnings.append("The source contains a negation or exception that is absent from the revised text.")
    output_lower = output.casefold()
    for quoted in _QUOTED.findall(source):
        if quoted.casefold() not in output_lower:
            warnings.append("A quoted passage may have changed or been omitted.")
            break
    for url in _URL.findall(source):
        if url.rstrip(".,;:") not in output:
            warnings.append("A source URL may have changed or been omitted.")
            break
    return warnings
