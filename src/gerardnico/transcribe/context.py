import logging
import os
from pathlib import Path
from typing import Optional

from _pytest import pathlib

from gerardnico.transcribe import env
from gerardnico.transcribe.api import McpTransport, localhost, Context, Service, Request, Provider, TRANSCRIPT_PREFIX
from gerardnico.transcribe.lang import LANG_ORIGINE
from gerardnico.transcribe.url.url import Url

logger = logging.getLogger(__name__)
from urllib.parse import parse_qs
import gerardnico.transcribe.lang as lang_package

TRANSCRIBE_ENV_PREFIX = "TRANSCRIBE"


def context_builder(
    verbose: bool = False,
    uri: str | None = None,
    transcribe_home: Path | None = None,
    lang: Optional[str] = None,
    may_download_source: bool = False,
    transport: McpTransport = McpTransport.stdio,
    host: str = localhost,
    port: int = 8206,
    origin: str | None = None,
    session_id: str | None = None,
    dry_run: bool = False
):
    """

    :param dry_run: run without executing any command
    :param verbose: add more info
    :param uri: the location of the transcript to download
    :param transcribe_home: the transcribe home
    :param lang: the lang of the transcript to download.
    :param may_download_source: Can we download the source file if no transcript is present
    :param transport: Mcp Transport
    :param host: Mcp host
    :param port: Mcp port - not 8000 because it's too common and will clash with already started process (such as kubelogin for instance)
    :param origin:
    :param session_id:
    :return:
    """
    verbose = verbose
    logging_level = logging.INFO
    if verbose:
        logging_level = logging.DEBUG
    logging.basicConfig(
        level=logging_level,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    logger.info(f"Logging level set to {logging_level}")

    """
    Build a request object from cli/tool arguments
    """

    # Determine the runtime directory (download for social url)
    # Note that if we want to add a timestamp, we
    # * need to get the info.json first
    # or, we can add `%(upload_date>%Y-%m-%d)s` in a template

    transcribe_home = transcribe_home
    if not transcribe_home:
        transcribe_home_env = os.environ.get(f"{TRANSCRIBE_ENV_PREFIX}_HOME")
        if transcribe_home_env:
            transcribe_home = Path(transcribe_home_env)
        else:
            transcribe_home = pathlib.Path.home() / ".transcribe"

    ssl_key_file = None
    ssl_cert_file = None

    # Oauth
    client_id = os.environ.get("OAUTH_CLIENT_ID", "").strip()
    client_secret = os.environ.get("OAUTH_CLIENT_SECRET", "").strip()
    # origin for oauth
    origin = origin
    if not origin:
        origin = os.environ.get("OAUTH_ORIGIN", "").strip()
        if not origin:
            if host == "0.0.0.0":  # docker run
                # Mcp do not allow a non-local origin without https
                # ie this url is not allowed: http://0.0.0.0:8206
                origin = f"http://127.0.0.1:{port}"
            else:
                # noinspection HttpUrlsUsage
                origin = f"http://{host}:{port}"
    raw_emails = os.environ.get("AUTHORIZED_EMAILS", "").strip()
    authorized_emails = {
        email.strip().lower()
        for email in raw_emails.split(",")
        if email.strip()
    }
    # resources directory
    project_root = Path(__file__).resolve().parents[3]
    resources_directory = (project_root / "resources")

    # certificates for ssl
    # mandatory for local test because the server needs to be in ssl
    ssl_certs_dir = Path(resources_directory, "ssl-certs")
    expected_cert_path = Path(ssl_certs_dir, "cert.pem")
    if expected_cert_path.exists():
        ssl_cert_file = expected_cert_path
        expected_key_path = Path(ssl_certs_dir, "key.pem")
        if not expected_key_path.exists():
            raise ValueError(
                f"When a cert exists, a key file should be available and was not found at {expected_key_path}")
        ssl_key_file = expected_key_path

    service = Service(
        home_directory=Path(transcribe_home),
        oauth2_client_id=client_id,
        oauth2_client_secret=client_secret,
        oauth2_authorized_emails=authorized_emails,
        oauth2_origin=origin,
        mcp_transport=transport,
        ssl_cert_file=ssl_cert_file,
        ssl_key_file=ssl_key_file,
        binding_host=host,
        binding_port=port
    )

    # If we start the mcp server, there is no uri
    if not uri:
        return Context(service)

    parsed_uri: Url = Url(uri)
    provider: Provider
    service_name: str
    if not parsed_uri.scheme or parsed_uri.scheme == "file":
        provider = Provider.FILE
        id_value = f'{parsed_uri.path}'
        service_name = "file"
    else:
        apex_name = parsed_uri.apex_host  # authority
        if apex_name is None:
            raise ValueError(f"Url has no apex - {uri} not yet supported")

        # service name is the first part before the dot
        service_name = apex_name.split('.')[0]

        # proxy
        match service_name:
            case "tiktok":
                provider = Provider.TIKTOK
                # TikTok ID is made of username (without @) + last part of path
                path_parts = [p for p in parsed_uri.path.split('/') if p]
                if len(path_parts) != 3 or (not path_parts[0].startswith('@')) or path_parts[1] != 'video':
                    raise ValueError("The tiktok url is not valid")
                username = path_parts[0][1:]  # remove @
                video_id = path_parts[2]
                id_value = f"{username}-{video_id}"
            case "youtube":
                provider = Provider.YOUTUBE
                # YouTube video ID is usually in the 'v' query parameter
                query_params = parse_qs(parsed_uri.query)
                id_value = query_params.get('v', [''])[0]
            case "x" | "twitter":
                provider = Provider.TWITTER
                # https://x.com/forrestpknight/status/2012561898097594545
                path_parts = [p for p in parsed_uri.path.split('/') if p]
                if len(path_parts) != 3 and path_parts[1] != 'status':
                    raise ValueError("The x url is not valid")
                username = path_parts[0]
                video_id = path_parts[2]
                id_value = f"{username}-{video_id}"
            case "linkedin":
                provider = Provider.LINKEDIN
                # https://www.linkedin.com/posts/barackobama_on-my-first-morning-in-the-oval-office-there-ugcPost-7534678946664325120-TVfc/
                path_parts = [p for p in parsed_uri.path.split('/') if p]
                if len(path_parts) != 2 and path_parts[0] != 'posts':
                    raise ValueError("The linkedin url is not a valid post url")
                post_parts = path_parts[1].split("_", 1)
                username = post_parts[0]
                video_id = post_parts[1]
                id_value = f"{username}-{video_id}"
            case _:
                provider = Provider.THIRD
                path_parts = [p for p in parsed_uri.path.split('/') if p]
                video_id = path_parts[len(path_parts) - 1]
                if len(path_parts) > 1:
                    username = path_parts[len(path_parts) - 2]
                else:
                    username = "anonymous"
                id_value = f"{username}-{video_id}"
                service_name = apex_name.replace(".", "-")

    runtime_directory = Path(f"{transcribe_home}/{service_name}/{id_value}")
    runtime_directory.mkdir(parents=True, exist_ok=True)

    # Proxy
    proxy: Url | None = None
    proxy_envs = [
        f"{TRANSCRIBE_ENV_PREFIX}_{service_name.upper()}_PROXY",
        f"{TRANSCRIBE_ENV_PREFIX}_{service_name.upper()}_PROXY"
    ]
    proxy_env = env.get_first_env(proxy_envs)
    if proxy_env is not None:
        proxy = Url(proxy_env)

    if lang is None:
        if provider == Provider.YOUTUBE:
            lang = LANG_ORIGINE
        else:
            # we let yt-dlp decide, normally the spoken language of the video
            lang = None
    else:
        lang = lang_package.normalize_lang(lang)

    # Compute derived properties
    # file type
    if parsed_uri.scheme != 'file':
        # social media request
        file_extension = "mp4"
        file_name = f"video.{file_extension}"
        video_path = Path(f"{runtime_directory}/{file_name}")
        audio_path = Path(f"{runtime_directory}/audio.wav")
    else:
        raise ValueError(f"File Scheme not yet implemented")

    return Context(
        service,
        Request(
            uri=uri,
            id=id_value,
            lang=lang,
            runtime_directory=runtime_directory,
            resource_directory=resources_directory,
            file_extension=file_extension,
            file_name=file_name,
            video_path=video_path,
            audio_path=audio_path,
            provider=provider,
            may_download_source=may_download_source,
            verbose=verbose,
            session_id=session_id,
            dry_run=dry_run,
            proxy=proxy
        )
    )
