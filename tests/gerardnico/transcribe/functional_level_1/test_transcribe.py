from pathlib import Path

from gerardnico.transcribe.api import TRANSCRIPT_PREFIX
from gerardnico.transcribe.context import context_builder
from gerardnico.transcribe.error import AppError
from gerardnico.transcribe.lang import YOUTUBE_LANG_ORIGIN
from gerardnico.transcribe.transcribe import get_transcript_from_request
from tests.helpers.test_utils import get_tests_dir_transcribe_home

import pytest
def test_get_already_downloaded_with_known_lang():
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


def test_get_already_downloaded_with_unknown_lang():
    # An already downloaded transcript with origin as lang should be found
    # It just returns the first one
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
        uri=uri
    )
    if not context.request:
        raise Exception("Request should not be null")
    response = get_transcript_from_request(context.request)
    assert response.error is None


def test_post_processing_unknown_lang():
    # Post-processing should work on unknown lang
    # It just returns the first one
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
        uri=uri
    )
    if not context.request:
        raise Exception("Request should not be null")
    response = get_transcript_from_request(context.request)
    assert response.error is None


def test_post_processing_bad_lang():
    # On a bad lang, if the transcript for this lang is not found,
    # it should try to download it again and returns the first one found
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
        lang=YOUTUBE_LANG_ORIGIN
    )
    if not context.request:
        raise Exception("Request should not be null")

    response = get_transcript_from_request(context.request)
    # found the file
    assert response.path == expected_path
    # Tried to download from example.com
    assert response.error is not None
    assert str(response.error).__contains__("Failed to resolve")
