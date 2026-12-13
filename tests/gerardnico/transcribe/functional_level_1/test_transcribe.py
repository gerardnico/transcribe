from pathlib import Path

from gerardnico.transcribe.api import TRANSCRIPT_PREFIX
from gerardnico.transcribe.context import context_builder
from gerardnico.transcribe.transcribe import get_transcript_from_request
from tests.helpers.test_utils import get_tests_dir_transcribe_home


def test_get_already_downloaded():
    # An already downloaded transcript should be found
    user_id = "anonymous"
    resource_id = "resource-id"
    uri = f"https://www.example.com/{resource_id}"
    transcribe_home = get_tests_dir_transcribe_home()
    assert transcribe_home.exists(), f"{transcribe_home} does exist"
    expected_path = Path(
        transcribe_home,
        "example-com",
        f"{user_id}-{resource_id}",
        TRANSCRIPT_PREFIX + ".subtitle.en.txt")
    assert expected_path.exists()

    context = context_builder(
        transcribe_home=transcribe_home,
        uri=uri,
        lang="eng-US"
    )
    if not context.request:
        raise Exception("Request should not be null")
    response = get_transcript_from_request(context.request)
    assert response.error is None
