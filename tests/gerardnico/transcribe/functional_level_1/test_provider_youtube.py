from gerardnico.transcribe.api import Provider
from gerardnico.transcribe.context import context_builder
from pathlib import Path

def test_tiktok_url_request():
    context = context_builder(uri="https://youtube.com/watch?v=ukytNKJyRbM")
    assert context.request.provider == Provider.YOUTUBE
    assert context.request.runtime_directory == Path(
        f"{context.service.home_directory}/youtube/ukytNKJyRbM")
    assert context.request.lang is None
