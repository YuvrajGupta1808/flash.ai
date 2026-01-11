"""Simple always-on voice streaming with ADK."""

import asyncio
import base64
import json
import logging
import struct
from pathlib import Path

from starlette.requests import Request
from dotenv import load_dotenv
from fastapi import FastAPI, UploadFile, File
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from google.adk.agents.live_request_queue import LiveRequestQueue
from google.adk.agents.run_config import RunConfig, StreamingMode
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

load_dotenv(Path(__file__).parent / ".env")

from google_search_agent.agent import agent

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

APP_NAME = "bidi-demo"

app = FastAPI()

session_service = InMemorySessionService()
runner = Runner(app_name=APP_NAME, agent=agent, session_service=session_service)


def resample_24k_to_16k(audio_data: bytes) -> bytes:
    """Resample 16-bit PCM from 24kHz to 16kHz."""
    if len(audio_data) < 4:
        return audio_data
    # Ensure even number of bytes
    audio_data = audio_data[:len(audio_data) - (len(audio_data) % 2)]
    num_samples = len(audio_data) // 2
    samples = struct.unpack(f'<{num_samples}h', audio_data)
    
    # 24kHz to 16kHz = take 2 samples for every 3
    ratio = 24000 / 16000  # 1.5
    out_len = int(num_samples / ratio)
    
    resampled = []
    for i in range(out_len):
        idx = int(i * ratio)
        if idx < num_samples:
            resampled.append(samples[idx])
    
    if not resampled:
        return audio_data
    return struct.pack(f'<{len(resampled)}h', *resampled)


# Global always-on stream
_stream: dict = {}


async def _ensure_stream():
    """Get or create the always-on stream."""
    global _stream
    
    if _stream.get("running"):
        return _stream
    
    logger.info("Starting always-on voice stream...")
    
    # Get or create session
    session = await session_service.get_session(app_name=APP_NAME, user_id="global", session_id="stream")
    if not session:
        await session_service.create_session(app_name=APP_NAME, user_id="global", session_id="stream")
    
    live_queue = LiveRequestQueue()
    response_queue = asyncio.Queue()
    
    run_config = RunConfig(
        streaming_mode=StreamingMode.BIDI,
        response_modalities=["AUDIO"],
        input_audio_transcription=types.AudioTranscriptionConfig(),
        output_audio_transcription=types.AudioTranscriptionConfig(),
        speech_config=types.SpeechConfig(
            voice_config=types.VoiceConfig(
                prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name="Puck")
            ),
        ),
    )
    
    async def collect_responses():
        try:
            logger.info("Starting to collect responses from Gemini...")
            async for event in runner.run_live(
                user_id="global", session_id="stream",
                live_request_queue=live_queue, run_config=run_config,
            ):
                event_dict = json.loads(event.model_dump_json(exclude_none=True, by_alias=True))
                logger.info(f"Got event: {list(event_dict.keys())}")
                await response_queue.put(event_dict)
        except Exception as e:
            logger.error(f"Stream error: {e}", exc_info=True)
            _stream["running"] = False
    
    asyncio.create_task(collect_responses())
    _stream = {"running": True, "queue": live_queue, "responses": response_queue}
    await asyncio.sleep(0.3)
    logger.info("Stream ready!")
    return _stream


@app.get("/")
async def root():
    return FileResponse(Path(__file__).parent / "static" / "index.html")


@app.post("/audio")
async def send_audio(request: Request):
    """Send audio - accepts multipart, raw bytes, or JSON."""
    stream = await _ensure_stream()
    
    content_type = request.headers.get("content-type", "")
    logger.info(f"Audio request content-type: {content_type}")
    
    audio_data = b""
    
    try:
        # Multipart form data
        if "multipart" in content_type:
            form = await request.form()
            for key in form:
                field = form[key]
                if hasattr(field, 'read'):
                    audio_data = await field.read()
                    logger.info(f"Got {len(audio_data)} bytes from multipart field '{key}'")
                    break
        # JSON
        elif "json" in content_type:
            data = await request.json()
            audio_b64 = data.get("audio") or data.get("data") or data.get("pcm")
            if audio_b64:
                audio_data = base64.b64decode(audio_b64)
                logger.info(f"Got {len(audio_data)} bytes from JSON")
        # Raw bytes
        else:
            audio_data = await request.body()
            logger.info(f"Got {len(audio_data)} raw bytes")
    except Exception as e:
        logger.error(f"Error parsing audio: {e}")
    
    if audio_data:
        stream["queue"].send_realtime(types.Blob(mime_type="audio/pcm;rate=16000", data=audio_data))
        return {"ok": True, "bytes": len(audio_data)}
    return {"ok": False, "error": "no audio data"}


@app.post("/audio/raw")
async def send_audio_raw(request: Request):
    """Send raw audio bytes directly. curl -X POST http://localhost:8000/audio/raw --data-binary @chunk.raw """
    stream = await _ensure_stream()
    audio_data = await request.body()
    stream["queue"].send_realtime(types.Blob(mime_type="audio/pcm;rate=16000", data=audio_data))
    logger.info(f"Sent {len(audio_data)} raw bytes")
    return {"ok": True, "bytes": len(audio_data)}


@app.post("/audio/json")
async def send_audio_json(request: Request):
    """Send base64 audio in JSON. {"audio": "base64data"} """
    stream = await _ensure_stream()
    data = await request.json()
    audio_b64 = data.get("audio") or data.get("data") or data.get("pcm")
    if audio_b64:
        audio_data = base64.b64decode(audio_b64)
        stream["queue"].send_realtime(types.Blob(mime_type="audio/pcm;rate=16000", data=audio_data))
        logger.info(f"Sent {len(audio_data)} bytes from JSON")
        return {"ok": True, "bytes": len(audio_data)}
    return {"ok": False, "error": "no audio field"}


@app.get("/response")
async def get_response():
    """Get response audio (16kHz). curl http://localhost:8000/response -o response.raw """
    try:
        logger.info("Getting response...")
        stream = await _ensure_stream()
        logger.info(f"Stream status: running={stream.get('running')}")
        
        audio = bytearray()
        transcript = []
        event_count = 0
        
        while True:
            try:
                event = stream["responses"].get_nowait()
                event_count += 1
                logger.info(f"Processing event {event_count}: {list(event.keys())}")
                
                if event.get("content"):
                    logger.info("Found content in event")
                    for part in event["content"].get("parts", []):
                        if part.get("inlineData") and "audio" in part["inlineData"].get("mimeType", ""):
                            logger.info(f"Found audio part: {part['inlineData'].get('mimeType')}")
                            b64 = part["inlineData"]["data"]
                            b64 += '=' * (4 - len(b64) % 4) if len(b64) % 4 else ''
                            try:
                                raw = base64.urlsafe_b64decode(b64)
                                logger.info(f"Decoded {len(raw)} bytes of audio")
                                # Resample from 24kHz to 16kHz
                                resampled = resample_24k_to_16k(raw)
                                audio.extend(resampled)
                                logger.info(f"Resampled to {len(resampled)} bytes")
                            except Exception as e:
                                logger.error(f"Audio processing error: {e}")
                                
                if event.get("outputTranscription", {}).get("text"):
                    text = event["outputTranscription"]["text"]
                    logger.info(f"Output transcript: {text}")
                    transcript.append(text)
                if event.get("inputTranscription", {}).get("text"):
                    text = event["inputTranscription"]["text"]
                    logger.info(f"Input transcript: {text}")
                    transcript.append(f"[you]: {text}")
            except asyncio.QueueEmpty:
                logger.info("No more events in queue")
                break
        
        logger.info(f"Processed {event_count} events, returning {len(audio)} bytes audio")
        
        return Response(
            content=bytes(audio),
            media_type="audio/pcm",
            headers={"X-Transcript": " ".join(transcript)[:500]}
        )
    except Exception as e:
        logger.error(f"Response endpoint error: {e}", exc_info=True)
        return Response(content=b"", media_type="audio/pcm")


@app.post("/image")
async def send_image(request: Request):
    """Send image to the stream. Accepts JSON with base64 image data."""
    stream = await _ensure_stream()
    
    content_type = request.headers.get("content-type", "")
    logger.info(f"Image request content-type: {content_type}")
    
    try:
        if "json" in content_type:
            data = await request.json()
            image_b64 = data.get("data") or data.get("image")
            mime_type = data.get("mimeType", "image/jpeg")
            
            if image_b64:
                image_data = base64.b64decode(image_b64)
                stream["queue"].send_content(
                    types.Content(
                        role="user",
                        parts=[types.Part.from_bytes(data=image_data, mime_type=mime_type)]
                    )
                )
                logger.info(f"Sent image: {len(image_data)} bytes, mime: {mime_type}")
                return {"ok": True, "bytes": len(image_data)}
        else:
            # Raw image bytes
            image_data = await request.body()
            stream["queue"].send_content(
                types.Content(
                    role="user",
                    parts=[types.Part.from_bytes(data=image_data, mime_type="image/jpeg")]
                )
            )
            logger.info(f"Sent raw image: {len(image_data)} bytes")
            return {"ok": True, "bytes": len(image_data)}
    except Exception as e:
        logger.error(f"Error processing image: {e}")
        return {"ok": False, "error": str(e)}
    
    return {"ok": False, "error": "no image data"}


@app.post("/reset")
async def reset():
    """Reset stream. curl -X POST http://localhost:8000/reset """
    global _stream
    if _stream.get("queue"):
        _stream["queue"].close()
    _stream = {}
    logger.info("Stream reset")
    return {"ok": True}


# Mount static files AFTER routes (so routes take priority)
app.mount("/static", StaticFiles(directory=Path(__file__).parent / "static"), name="static")
