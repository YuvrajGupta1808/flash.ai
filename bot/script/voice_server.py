#!/usr/bin/env python3
"""
Voice server with streaming audio support.
Receives audio chunks in real-time and processes with AI.
All audio is 16kHz mono 16-bit PCM.
"""

from fastapi import FastAPI, UploadFile, File, Request
from fastapi.responses import Response
import asyncio
from collections import deque
import logging
import io
import wave
import tempfile
import os
import math

# AI imports - install with: pip install openai pydub
try:
    import openai
    from pydub import AudioSegment
    HAS_AI = True
except ImportError:
    HAS_AI = False
    print("Warning: OpenAI/pydub not installed. Install with: pip install openai pydub")

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI()

# Audio buffers - use lock for thread safety
input_audio = bytearray()
output_audio = deque()
last_transcript = ""
conversation_history = []

# OpenAI client
if HAS_AI:
    client = openai.OpenAI()

def generate_simple_tone(frequency=440, duration=1.0):
    """Generate a simple tone."""
    sample_rate = 16000
    audio_data = bytearray()
    for i in range(int(sample_rate * duration)):
        sample = int(16383 * 0.3 * math.sin(2 * math.pi * frequency * i / sample_rate))
        audio_data.extend(sample.to_bytes(2, byteorder='little', signed=True))
    return bytes(audio_data)

async def process_audio_with_ai(audio_data: bytearray):
    """Process audio with AI and queue response."""
    global last_transcript, output_audio, conversation_history
    
    if not HAS_AI:
        logger.warning("AI not available - generating test tone")
        output_audio.append(generate_simple_tone(440, 1.0))
        last_transcript = "AI not configured"
        return
    
    try:
        # Convert PCM to WAV for OpenAI
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as wav_file:
            with wave.open(wav_file.name, 'wb') as wav:
                wav.setnchannels(1)
                wav.setsampwidth(2)
                wav.setframerate(16000)
                wav.writeframes(audio_data)
            
            # Transcribe with Whisper
            with open(wav_file.name, 'rb') as audio_file:
                transcript = client.audio.transcriptions.create(
                    model="whisper-1",
                    file=audio_file
                )
            
            user_text = transcript.text.strip()
            if not user_text:
                logger.info("No speech detected")
                return
                
            logger.info(f"User said: {user_text}")
            
            # Add to conversation history
            conversation_history.append({"role": "user", "content": user_text})
            if len(conversation_history) > 10:
                conversation_history = conversation_history[-8:]
            
            # Generate AI response
            messages = [
                {"role": "system", "content": "You are a helpful assistant. Keep responses brief."}
            ] + conversation_history
            
            response = client.chat.completions.create(
                model="gpt-3.5-turbo",
                messages=messages,
                max_tokens=100
            )
            
            ai_text = response.choices[0].message.content.strip()
            logger.info(f"AI Response: {ai_text}")
            
            conversation_history.append({"role": "assistant", "content": ai_text})
            
            # Convert to speech
            speech_response = client.audio.speech.create(
                model="tts-1",
                voice="alloy",
                input=ai_text,
                response_format="pcm"
            )
            
            # Convert 24kHz to 16kHz
            audio_segment = AudioSegment.from_raw(
                io.BytesIO(speech_response.content),
                sample_width=2,
                frame_rate=24000,
                channels=1
            )
            audio_16k = audio_segment.set_frame_rate(16000)
            pcm_data = audio_16k.raw_data
            
            output_audio.append(pcm_data)
            last_transcript = ai_text[:100]
            
            logger.info(f"Generated {len(pcm_data)} bytes of response audio")
            
        os.unlink(wav_file.name)
        
    except Exception as e:
        logger.error(f"AI processing error: {e}")
        output_audio.append(generate_simple_tone(800, 0.5))
        last_transcript = "Error"

@app.post("/audio")
async def receive_audio(request: Request, file: UploadFile = File(None)):
    """Receive 16kHz PCM audio - supports streaming chunks."""
    global input_audio
    
    # Get stream type from header
    stream_type = request.headers.get("x-audio-stream", "")
    
    logger.info(f"Audio request: stream_type={stream_type}, has_file={file is not None}")
    
    if stream_type == "end":
        # End of audio stream - process accumulated audio
        total_bytes = len(input_audio)
        logger.info(f"End of stream, processing {total_bytes} bytes")
        
        if total_bytes > 1000:
            # Process the accumulated audio
            audio_copy = bytearray(input_audio)
            input_audio = bytearray()  # Clear for next stream
            await process_audio_with_ai(audio_copy)
            return {"ok": True, "stream": "ended", "processed_bytes": total_bytes}
        else:
            input_audio = bytearray()
            return {"ok": False, "error": "no audio data"}
    
    elif stream_type == "chunk":
        # Streaming audio chunk
        if file:
            data = await file.read()
            input_audio.extend(data)
            logger.debug(f"Chunk: {len(data)} bytes, total: {len(input_audio)}")
            return {"ok": True, "bytes": len(data)}
        else:
            return {"ok": False, "error": "no file in chunk"}
    
    else:
        # Legacy mode - complete audio file
        if file:
            data = await file.read()
            logger.info(f"Complete audio: {len(data)} bytes")
            if len(data) > 1000:
                await process_audio_with_ai(bytearray(data))
            return {"ok": True, "bytes": len(data)}
        else:
            return {"ok": False, "error": "no file"}

@app.get("/response")
async def get_response():
    """Return 16kHz PCM audio response if available."""
    global last_transcript
    
    if output_audio:
        audio_data = output_audio.popleft()
        logger.info(f"Returning {len(audio_data)} bytes of audio")
        return Response(
            content=audio_data,
            media_type="audio/pcm",
            headers={
                "Content-Length": str(len(audio_data)),
                "X-Transcript": last_transcript
            }
        )
    
    # Return empty response - MUST have Content-Length: 0
    return Response(
        content=b"",
        media_type="audio/pcm",
        headers={
            "Content-Length": "0"
        }
    )

@app.get("/status")
async def get_status():
    """Get server status."""
    return {
        "status": "running",
        "ai_available": HAS_AI,
        "input_buffer": len(input_audio),
        "output_queue": len(output_audio),
        "conversation_length": len(conversation_history)
    }

@app.post("/test/tone")
async def add_test_tone():
    """Add test tone to response queue."""
    tone = generate_simple_tone(440, 1.0)
    output_audio.append(tone)
    global last_transcript
    last_transcript = "Test tone"
    return {"ok": True, "bytes": len(tone)}

if __name__ == "__main__":
    import uvicorn
    logger.info("Starting voice server on 0.0.0.0:8000")
    logger.info(f"AI: {'enabled' if HAS_AI else 'disabled'}")
    uvicorn.run(app, host="0.0.0.0", port=8000, log_level="info")
