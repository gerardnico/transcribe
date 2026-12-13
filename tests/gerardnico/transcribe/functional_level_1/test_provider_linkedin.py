from gerardnico.transcribe.api import Provider
from gerardnico.transcribe.context import context_builder


def test_linkedin():
    context = context_builder(
        uri="https://www.linkedin.com/posts/barackobama_on-my-first-morning-in-the-oval-office-there-ugcPost-7534678946664325120-TVfc/"
    )
    assert context.request.provider == Provider.LINKEDIN
