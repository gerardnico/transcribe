from gerardnico.transcribe.api import Provider
from gerardnico.transcribe.context import context_builder
from pathlib import Path

def test_tiktok_url_request():
    context = context_builder(uri="https://www.tiktok.com/@beanulaegzo/video/7630306225086876959")
    assert context.request.provider == Provider.TIKTOK
    assert context.request.runtime_directory == Path(
        f"{context.service.home_directory}/tiktok/beanulaegzo-7630306225086876959")
    assert context.request.file_extension == "mp4"
