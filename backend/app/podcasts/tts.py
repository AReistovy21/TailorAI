"""Text to speech of the podcasts: Amazon Polly behind a small Protocol."""

from typing import Protocol

# Standard voices (eu-north-1 has no neural ones), a woman and a man per language.
VOICES = {
    ("it", "A"): "Bianca",
    ("it", "B"): "Giorgio",
    ("en", "A"): "Joanna",
    ("en", "B"): "Matthew",
}
LANG_CODES = {"it": "it-IT", "en": "en-US"}


class Tts(Protocol):
    def synthesize(self, text: str, language: str, speaker: str) -> bytes:
        """One mp3 for one segment."""
        ...


class PollyTts:
    """Credentials come from the instance role (no keys in the app)."""

    def __init__(self, region: str) -> None:
        import boto3  # prod extra: only the server with Polly installs it

        self._client = boto3.client("polly", region_name=region)

    def synthesize(self, text: str, language: str, speaker: str) -> bytes:
        reply = self._client.synthesize_speech(
            Text=text,
            OutputFormat="mp3",
            Engine="standard",
            VoiceId=VOICES[(language, speaker)],
            LanguageCode=LANG_CODES[language],
        )
        data: bytes = reply["AudioStream"].read()
        return data
