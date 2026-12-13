from gerardnico.transcribe.api import Provider
from gerardnico.transcribe.context import context_builder


def test_third_uri():

    context = context_builder(
        uri="https://www.example.com/path1/path2"
    )
    assert context.request.provider == Provider.THIRD
    # assert context.request. == Provider.THIRD
    assert context.request.id == "path1-path2"
    assert context.request.runtime_directory.name == "path1-path2"
    assert context.request.runtime_directory.parent.name == "example-com"
