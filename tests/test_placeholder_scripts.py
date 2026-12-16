"""A script whose on-screen words are a stub fails validation, so the call tries again (2026-12-16, 21:30)."""
import json

import pytest
from pydantic import ValidationError

from newsroom.models import BulletinScript, FieldReportScript

# The reply that aired at 21:30 on 2026-12-16, word for word.
AIRED = ('{"lines":[{"speaker":"anchor","text":"Good evening. Port Wexley\'s Sixth Form cookery group has... "}],'
         '"headline":"Placeholder","lower_third":"Placeholder","thread_id":null,"thread_status":null,"tip_used":null}')


def _bulletin(**over):
    d = {"lines": [{"speaker": "anchor", "text": "The parade is on Saturday."}],
         "headline": "Harbour of Lights Parade Set for Saturday", "lower_third": "The Harbour of Lights"}
    return {**d, **over}


def test_the_aired_reply_fails():
    with pytest.raises(ValidationError, match="placeholder"):
        BulletinScript.model_validate_json(AIRED)


@pytest.mark.parametrize("stub", ["Placeholder", "[placeholder]", "TBD", "Headline", "Lower third", "Lorem ipsum dolor",
                                  "Placeholder headline"])
def test_stub_headlines_and_captions_fail(stub):
    with pytest.raises(ValidationError):
        BulletinScript.model_validate(_bulletin(headline=stub))
    with pytest.raises(ValidationError):
        BulletinScript.model_validate(_bulletin(lower_third=stub))


def test_a_field_report_location_is_checked_too():
    d = {"lines": [{"speaker": "anchor", "text": "a"}, {"speaker": "anchor", "text": "b"}],
         "headline": "Allotment Gates Oiled in the Night", "location": "Placeholder", "backdrop": "harbour",
         "lower_third": "The allotments"}
    with pytest.raises(ValidationError):
        FieldReportScript.model_validate(d)


@pytest.mark.parametrize("real", ["Title Race Goes to the Last Night", "Headline Act for the Parade",
                                  "Harbour of Lights Parade Set for Saturday"])
def test_real_words_pass(real):
    assert BulletinScript.model_validate(_bulletin(headline=real)).headline == real


def test_schema_unchanged_for_the_model():
    """The check is in code only: the JSON schema the model sees (and its prompt cache) is as it was."""
    s = json.dumps(BulletinScript.model_json_schema())
    assert "placeholder" not in s.lower()
