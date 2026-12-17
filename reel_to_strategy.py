import ast
import os
import shutil
import subprocess

import requests


WHISPER_MODEL = "small"
AUDIO_FILENAME = "temp_reel_audio.mp3"
OUTPUT_SCRIPT = "generated_strategy.py"


def setup_ffmpeg() -> str:
    """Find the bundled FFmpeg binary and expose it to Whisper and yt-dlp."""
    import imageio_ffmpeg

    ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
    ffmpeg_dir = os.path.dirname(ffmpeg_exe)
    standard_ffmpeg = os.path.join(ffmpeg_dir, "ffmpeg.exe")
    if os.name == "nt" and not os.path.exists(standard_ffmpeg):
        shutil.copyfile(ffmpeg_exe, standard_ffmpeg)
    os.environ["PATH"] = ffmpeg_dir + os.pathsep + os.environ.get("PATH", "")
    return standard_ffmpeg if os.name == "nt" else ffmpeg_exe


def clean_generated_code(code: str) -> str:
    """Remove a matching outer Markdown fence and require syntactically valid Python."""
    lines = code.strip().splitlines()
    if not lines:
        raise ValueError("The model returned empty code")
    if lines[0].startswith("```"):
        if len(lines) < 2 or lines[-1].strip() != "```":
            raise ValueError("The model returned an unclosed Markdown code fence")
        lines = lines[1:-1]
    cleaned = "\n".join(lines).strip()
    if not cleaned:
        raise ValueError("The model returned empty code")
    ast.parse(cleaned)
    return cleaned


def download_reel_audio(reel_url: str, output_path: str) -> str:
    """Download a public Reel and extract its audio as an MP3."""
    print(f"[1/3] Downloading audio from: {reel_url}")
    if os.path.exists(output_path):
        os.remove(output_path)

    command = [
        "yt-dlp",
        "--ffmpeg-location",
        setup_ffmpeg(),
        "-x",
        "--audio-format",
        "mp3",
        "--quiet",
        "--no-warnings",
        "-o",
        output_path,
        reel_url,
    ]
    try:
        subprocess.run(command, check=True)
    except subprocess.CalledProcessError as error:
        raise RuntimeError(
            "Failed to download Reel. Ensure the Reel is public and the URL is valid."
        ) from error
    return output_path


def transcribe_audio(audio_path: str, model_size: str) -> str:
    """Transcribe Hindi, Hinglish, or English audio using Whisper."""
    import whisper

    print(f"[2/3] Loading Whisper ({model_size}) and transcribing audio...")
    model = whisper.load_model(model_size)
    result = model.transcribe(audio_path)
    return result["text"].strip()


def _lm_studio_url() -> str:
    return (os.environ.get("LM_STUDIO_BASE_URL") or os.environ.get("AI_PROVIDER_LM_STUDIO_BASE_URL", "")).rstrip("/")


def _lm_studio_complete(prompt: str) -> str:
    r = requests.post(
        f"{_lm_studio_url()}/chat/completions",
        headers={"Authorization": f"Bearer {os.environ.get('LM_STUDIO_API_KEY') or os.environ.get('AI_PROVIDER_LM_STUDIO_API_KEY', 'sk-lmstudio')}"},
        json={
            "model": os.environ.get("LM_STUDIO_MODEL") or os.environ.get("AI_PROVIDER_LM_STUDIO_MODEL", ""),
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.2,
        },
        timeout=900,
    )
    r.raise_for_status()
    return r.json()["choices"][0]["message"]["content"]


def generate_python_strategy(transcript: str, api_key: str = "") -> str:
    """Ask the local LM Studio model (Gemini only when LM Studio is unconfigured) for Python
    code and validate its syntax before returning it."""
    if not _lm_studio_url() and not api_key.strip():
        raise ValueError("Set LM_STUDIO_BASE_URL (or GEMINI_API_KEY) before requesting code generation")

    print("[3/3] Converting transcript into Python trading strategy...")
    prompt = f"""
    You are an expert algorithmic trading developer.
    Read the following audio transcript from a trading Reel. It may be in Hindi,
    Hinglish, or English.

    Extract the stated entry rules, exit rules, technical indicators, and risk
    management. Return a complete, syntactically valid Python strategy using
    pandas and numpy. Summarize the extracted rules in English comments.
    Clearly label any defaults not stated in the transcript. Return only Python
    source code, optionally enclosed in one outer Markdown code fence.

    Transcript:
    "{transcript}"
    """
    if _lm_studio_url():
        text = _lm_studio_complete(prompt)
    else:
        from google import genai

        text = genai.Client(api_key=api_key).models.generate_content(
            model="gemini-3.5-flash-lite", contents=prompt,
        ).text
    if not text:
        raise ValueError("The model returned no strategy code")
    return clean_generated_code(text)


def main() -> None:
    api_key = os.environ.get("GEMINI_API_KEY", "")
    if not api_key and not _lm_studio_url():
        raise RuntimeError("Set LM_STUDIO_BASE_URL (or GEMINI_API_KEY) in the environment")

    reel_url = "https://www.instagram.com/reel/DgmHjZ4spQ4/?jplx=MXc0ZnNlenN2NjBoZA=="
    try:
        audio_file = download_reel_audio(reel_url, AUDIO_FILENAME)
        transcript = transcribe_audio(audio_file, WHISPER_MODEL)
        print("\n--- Extracted Transcript ---")
        print(transcript)
        print("----------------------------\n")
        strategy_code = generate_python_strategy(transcript, api_key)
        with open(OUTPUT_SCRIPT, "w", encoding="utf-8") as output:
            output.write(strategy_code + "\n")
        print(f"Strategy saved to '{OUTPUT_SCRIPT}'.")
    finally:
        if os.path.exists(AUDIO_FILENAME):
            os.remove(AUDIO_FILENAME)


if __name__ == "__main__":
    main()
