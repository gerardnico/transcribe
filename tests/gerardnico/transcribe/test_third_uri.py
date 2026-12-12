from gerardnico.transcribe.api import Provider
from gerardnico.transcribe.context import context_builder


def test_third_uri():
    context = context_builder(
        uri="https://www.ted.com/talks/wendy_suzuki_how_to_calm_your_anxiety_from_a_neuroscientist"
    )
    assert context.request.provider == Provider.THIRD
