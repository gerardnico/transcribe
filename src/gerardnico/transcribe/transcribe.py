import logging
from pathlib import Path
import json
from gerardnico.transcribe import social, ffmpeg, vtt, lang, pillow_image
from gerardnico.transcribe.api import Response, Request, TRANSCRIPT_PREFIX, Provider
from gerardnico.transcribe.error import AppError

DATA_INFO_JSON_FILE_NAME = "data.info.json"

logger = logging.getLogger(__name__)


def get_transcript_from_yt_dlp(request, video_download: bool | None = None) -> tuple[Path | None, AppError | None]:
    final_error = None
    try:
        # Download subtitle and optionally the video
        social.execute_yt_dlp(request, video_download=video_download)
    except AppError as e:
        # We capture it as the error could be after that the transcript as been downloaded
        # example: processing thumbnail: ERROR: Preprocessing: Error opening output files: Invalid argument
        final_error = e
    # Post processing (vtt file, transcribe)
    post_processing(request)
    # Return any transcript (case of bad lang requested)
    strict_lang = False
    return get_transcript_from_runtime_dir(request, strict_lang=strict_lang), final_error


def get_transcript_from_request(request: Request) -> Response:
    if request.provider == "file":
        raise Exception("File processing is not yet implemented")

    # Check if we have it locally
    actual_transcript_path = get_transcript_from_runtime_dir(request, strict_lang=True)
    if actual_transcript_path:
        logger.debug("Returning the transcript found in the runtime directory")
        return Response(path=actual_transcript_path)

    # Trying by downloading only the transcript
    logger.info("Download the transcript")
    transcript_path, final_error = get_transcript_from_yt_dlp(request)

    # Trying by downloading the video
    if transcript_path is None and not Path(request.video_path).exists():
        if request.may_download_source:

            # Check the info file
            # We may have an error and still have subtitle in the data info file
            # If this is the case, we error
            data_info_path = request.runtime_directory / DATA_INFO_JSON_FILE_NAME
            if data_info_path.exists():
                with Path(data_info_path).open(encoding="utf-8") as f:
                    data = json.load(f)
                    subtitles = data.get("subtitles")
                    if bool(subtitles):
                        return Response(
                            path=None,
                            error=AppError(
                                "Subtitles are present in the %s file but none were downloaded." % DATA_INFO_JSON_FILE_NAME,
                                500)
                        )
                    logger.info("No subtitle in the %s file" % DATA_INFO_JSON_FILE_NAME)

            logger.info("No transcript found, download the video")
            transcript_path, final_error = get_transcript_from_yt_dlp(request, True)
        else:
            if final_error is None:
                final_error = AppError("No transcript found and download mode is disabled", 404)

    return Response(
        path=transcript_path,
        error=final_error
    )


def get_transcript_from_runtime_dir(request: Request, strict_lang: bool) -> Path | None:
    """
    :param strict_lang: the lang is part of the filter
    :param request: the request data
    :return: the local transcript path or empty if none was found
    """
    subtitle_path: Path | None = None
    """The subtitle in the requested lang"""
    subtitle_path_other_lang: Path | None = None
    """The subtitle in another lang (case of subtitle downloaded but bad lang requested)"""
    for item in request.runtime_directory.iterdir():
        item: Path
        if not item.is_file():
            continue
        if not item.name.startswith(TRANSCRIPT_PREFIX):
            # not a transcript
            continue
        if not item.suffix.lower() == '.txt':
            continue
        subtitle_path_other_lang = item
        if request.lang is not None:
            subtitle_language = Path(item.name).stem.split(".", )[2]
            if request.lang != subtitle_language:
                continue
        subtitle_path = item
        break
    if subtitle_path is not None:
        return subtitle_path
    if strict_lang:
        return None
    return subtitle_path_other_lang


def list_transcripts(request: Request):
    """
    :param request:
    :return: a list of local transcripts path
    """
    directory = request.runtime_directory
    if not directory.exists():
        print("No transcript found")
        return
    for item in directory.iterdir():
        item: Path
        if not item.is_file():
            continue
        if not item.name.startswith(TRANSCRIPT_PREFIX):
            # not a subtitle
            continue
        # print all available subtitle file
        print(item)


def post_processing(request: Request) -> None:
    """
    Scan all files in a directory
    * extract clean text, and save as .txt files.
    * transcribe if needed

    Args:
        request: The context object
    """
    directory_path = request.runtime_directory

    if not directory_path.exists():
        raise ValueError(f"Runtime Directory does not exist: {directory_path}")

    vtt_file_count = 0
    for original_path in directory_path.iterdir():

        # Check normalize the lang in the transcript
        path = lang.normalize_transcript_path(original_path)
        if path != original_path and not path.exists():
            original_path.rename(path)
            logger.info(f"Renamed {original_path.name} -> {path.name}")

        # TikTok bug
        # ie extension is not the content type but the last path in the url
        if request.provider == Provider.TIKTOK and path.suffix == ".image":
            image_extension = pillow_image.get_image_extension(path)
            if image_extension is not None:
                new_path = path.with_suffix(image_extension)
                path.rename(new_path)
                path = new_path

        # Check if it's a file and has .vtt extension
        if path.is_file() and path.suffix.lower() == '.vtt':
            vtt.post_processing_vtt(path)
            vtt_file_count += 1

    if vtt_file_count == 0:
        logger.info(f"No .vtt files found in {directory_path}")
    else:
        logger.info(f"Processed {vtt_file_count} VTT file(s)")

    logger.info(f"Trying to transcribe")
    if execute_speech_to_text(request, vtt_file_count):
        ffmpeg.video_to_audio(request)
        # Whisper is optional in production, so import it only when needed.
        try:
            from gerardnico.transcribe.whisper_processing_lib import transcribe_with_openai_whisper
        except ModuleNotFoundError as e:
            raise AppError(
                "Speech-to-text backend is unavailable. Install optional dependency with "
                "`pip install .[whisper]` (or `uv sync --extra whisper`) to enable transcription "
                "when subtitles are missing."
            ) from e
        transcribe_with_openai_whisper(request)


def execute_speech_to_text(request: Request, vtt_file_count):
    if not vtt_file_count == 0:
        logger.debug(f"  * Subtitle file found, no speech to text needed")
        return False
    if not Path(request.video_path).exists():
        logger.debug(f"  * Video is not present, no transcription")
        return False
    return True


def clean_duplicate_lines(lines):
    """Remove consecutive duplicate lines"""
    if not lines:
        return []

    cleaned = [lines[0]]
    for line in lines[1:]:
        if line.strip() and line.strip() != cleaned[-1].strip():
            cleaned.append(line)
    return cleaned


def detect_paragraphs(lines, time_gap_threshold=2.0):
    """
    Detect paragraph breaks based on timing gaps
    Returns list of paragraphs (each paragraph is a list of lines)
    """
    if not lines:
        return []

    paragraphs = []
    current_paragraph = []

    for i, line in enumerate(lines):
        current_paragraph.append(line['text'])

        # Check if there's a significant time gap to next line
        if i < len(lines) - 1:
            time_gap = lines[i + 1]['start'] - line['end']
            if time_gap > time_gap_threshold:
                # End current paragraph
                paragraphs.append(current_paragraph)
                current_paragraph = []

    # Add the last paragraph
    if current_paragraph:
        paragraphs.append(current_paragraph)

    return paragraphs


def format_transcript(subtitles, include_timestamps=False, detect_para=True):
    """
    Format transcript with optional timestamps and paragraph detection
    """
    if not subtitles:
        return "No transcript available"

    # Parse subtitle data
    lines = []
    for item in subtitles:
        if 'text' in item and item['text'].strip():
            lines.append({
                'text': item['text'].strip(),
                'start': item.get('start', 0),
                'end': item.get('end', 0)
            })

    if not lines:
        return "No transcript content found"

    # Remove duplicates first
    unique_lines = []
    seen = set()
    for line in lines:
        text = line['text'].lower()
        if text not in seen:
            seen.add(text)
            unique_lines.append(line)

    if include_timestamps:
        # Format with timestamps
        result = []
        for line in unique_lines:
            timestamp = format_timestamp(line['start'])
            result.append(f"[{timestamp}] {line['text']}")
        return '\n'.join(result)
    else:
        # Format without timestamps
        if detect_para:
            # Detect paragraphs based on timing
            paragraphs = detect_paragraphs(unique_lines)
            # Join lines within paragraphs with space, separate paragraphs with double newline
            formatted_paragraphs = [' '.join(para) for para in paragraphs]
            return '\n\n'.join(formatted_paragraphs)
        else:
            # Simple line-by-line format
            return '\n'.join([line['text'] for line in unique_lines])


def format_timestamp(seconds):
    """Convert seconds to MM:SS format"""
    minutes = int(seconds // 60)
    secs = int(seconds % 60)
    return f"{minutes:02d}:{secs:02d}"
