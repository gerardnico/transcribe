from gerardnico.transcribe.api import Provider
from gerardnico.transcribe.context import context_builder


def test_file_url_request():
    context = context_builder(
        uri="file.mp"
    )
    assert context.request.provider == Provider.FILE
