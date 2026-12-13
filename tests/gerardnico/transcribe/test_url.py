from gerardnico.transcribe.url.url import Url


def test_credential_in_uri():
    """
    A credential in a uri should work
    """
    raw = "https://user:pass@127.0.0.1:1080"
    url = Url(raw)
    assert raw == str(url)
