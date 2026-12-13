"""Data-only validation for the bilingual fallback handoff."""
import json
import re
from pathlib import Path
from string import Formatter


# Mirror ARIA templates.SAFETY_CLAIMS without requiring the backend at test time.
SAFETY_CLAIMS = (
    'safe', 'allergen-free', 'allergen free', 'allergy-free', 'allergy free',
    'hypoallergenic', 'no allergens', 'محفوظ', 'الرجی سے پاک',
)


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        assert key not in result, f'Duplicate JSON key: {key}'
        result[key] = value
    return result


def test_fallback_messages_contract():
    data = json.loads(Path(__file__).with_name('fallback-messages.json').read_text(encoding='utf-8'), object_pairs_hook=unique_object)
    assert data['schemaVersion'] == 1
    assert data['languages'] == ['en', 'ur']
    required = {'suggest_safe_dish', 'no_safe_dish', 'allergen_alert', 'cross_contact_caution', 'calorie_reply', 'calorie_over_budget', 'safe_within_budget', 'calorie_data_unavailable', 'safety_data_unavailable', 'unknown_question'}
    assert set(data['messages']) == required
    for key, message in data['messages'].items():
        assert set(message) == {'parameters', 'en', 'ur'}, key
        parameters = message['parameters']
        assert len(parameters) == len(set(parameters)), key
        for language in data['languages']:
            text = message[language]
            assert isinstance(text, str) and text.strip(), (key, language)
            fields = set()
            for _, field, spec, conversion in Formatter().parse(text):
                if field is not None:
                    assert re.fullmatch(r'[a-z_]+', field)
                    assert not spec and not conversion
                    fields.add(field)
            assert fields == set(parameters), (key, language)
            rendered = text.format(**{name: '123' for name in parameters})
            for claim in SAFETY_CLAIMS:
                assert claim not in rendered.casefold(), (key, language, claim)
            assert '{' not in rendered and '}' not in rendered
        assert re.search(r'[\u0600-\u06ff]', message['ur']), key
