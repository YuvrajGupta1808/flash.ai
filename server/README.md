# AI Cooking Assistant - ADK Bidi-streaming Demo

An intelligent cooking assistant powered by Google's Agent Development Kit (ADK) with real-time bidirectional streaming. This FastAPI application provides step-by-step cooking guidance with multimodal interaction including text, voice, and visual context from your kitchen workspace.

![bidi-demo-screen](assets/bidi-demo-screen.png)

## Overview

This cooking assistant demonstrates the complete ADK bidirectional streaming lifecycle with a practical, real-world application. The agent acts as your personal kitchen helper, providing recipes, cooking tips, and real-time guidance while intelligently monitoring your workspace through automatic camera capture.

1. **Application Initialization**: Creates `Agent`, `SessionService`, and `Runner` at startup
2. **Session Initialization**: Establishes `Session`, `RunConfig`, and `LiveRequestQueue` per connection
3. **Bidirectional Streaming**: Concurrent upstream (client → queue) and downstream (events → client) tasks
4. **Graceful Termination**: Proper cleanup of `LiveRequestQueue` and WebSocket connections

## Features

- **Step-by-Step Guidance**: ONE instruction at a time with confirmation before proceeding
- **Dual Confirmation**: Proceed via verbal confirmation ("done", "next") OR visual verification through camera
- **Smart Visual Monitoring**: Auto-capture camera (every 10 seconds) watches for step completion
- **Adaptive Pacing**: Agent matches your cooking speed - no rushing, no overwhelming
- **Context-Aware Responses**: Agent actively monitors images to verify progress and provide feedback
- **Voice Interaction**: Hands-free cooking assistance with audio input/output
- **Recipe Search**: Integrated web search for finding recipes and cooking information
- **Real-time Streaming**: WebSocket-based bidirectional communication
- **Multimodal Input**: Text, audio, and image support with automatic transcription
- **Session Resumption**: Reconnection support for uninterrupted cooking sessions
- **Interactive UI**: Clean web interface with event console for monitoring

## Architecture

The application follows ADK's recommended concurrent task pattern:

```
┌─────────────┐         ┌──────────────────┐         ┌─────────────┐
│             │         │                  │         │             │
│  WebSocket  │────────▶│ LiveRequestQueue │────────▶│  Live API   │
│   Client    │         │                  │         │   Session   │
│             │◀────────│   run_live()     │◀────────│             │
└─────────────┘         └──────────────────┘         └─────────────┘
  Upstream Task              Queue              Downstream Task
```

- **Upstream Task**: Receives WebSocket messages and forwards to `LiveRequestQueue`
- **Downstream Task**: Processes `run_live()` events and sends to WebSocket client

## Prerequisites

- Python 3.10 or higher
- [uv](https://docs.astral.sh/uv/) (recommended) or pip
- Google API key (for Gemini Live API) or Google Cloud project (for Vertex AI Live API)

**Installing uv (if not already installed):**

```bash
# macOS/Linux
curl -LsSf https://astral.sh/uv/install.sh | sh

# Windows
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
```

## Installation

### 1. Navigate to Demo Directory

```bash
cd src/bidi-demo
```

### 2. Install Dependencies

**Using uv (recommended):**

```bash
uv sync
```

This automatically creates a virtual environment, installs all dependencies, and generates a lock file for reproducible builds.

**Using pip (alternative):**

```bash
python3 -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate
pip install -e .
```

### 3. Configure Environment Variables

Create or edit `app/.env` with your credentials:

```bash
# Choose your Live API platform
GOOGLE_GENAI_USE_VERTEXAI=FALSE

# For Gemini Live API (when GOOGLE_GENAI_USE_VERTEXAI=FALSE)
GOOGLE_API_KEY=your_api_key_here

# For Vertex AI Live API (when GOOGLE_GENAI_USE_VERTEXAI=TRUE)
# GOOGLE_CLOUD_PROJECT=your_project_id
# GOOGLE_CLOUD_LOCATION=us-central1

# Model selection (optional, defaults to native audio model)
# See "Supported Models" section below for available model names
DEMO_AGENT_MODEL=gemini-2.5-flash-native-audio-preview-12-2025
```

#### Getting API Credentials

**Gemini Live API:**
1. Visit [Google AI Studio](https://aistudio.google.com/apikey)
2. Create an API key
3. Set `GOOGLE_API_KEY` in `.env`

**Vertex AI Live API:**
1. Enable Vertex AI API in [Google Cloud Console](https://console.cloud.google.com)
2. Set up authentication using `gcloud auth application-default login`
3. Set `GOOGLE_CLOUD_PROJECT` and `GOOGLE_CLOUD_LOCATION` in `.env`
4. Set `GOOGLE_GENAI_USE_VERTEXAI=TRUE`

### 4. Set SSL Certificate Path

Set the SSL certificate file path for secure connections:

```bash
# If using uv
export SSL_CERT_FILE=$(uv run python -m certifi)

# If using pip with activated venv
export SSL_CERT_FILE=$(python -m certifi)
```

## Running the Demo

### Start the Server

From the `src/bidi-demo` directory, first change to the `app` subdirectory:

```bash
cd app
```

> **Note:** You must run from inside the `app` directory so Python can find the `google_search_agent` module. Running from the parent directory will fail with `ModuleNotFoundError: No module named 'google_search_agent'`.

**Using uv (recommended):**

```bash
uv run --project .. uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

**Using pip (with activated venv):**

```bash
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

The `--reload` flag enables auto-restart on code changes during development.

#### Background Mode (Testing/Production)

To run in background with log output:

```bash
# Using uv (from app directory)
uv run --project .. uvicorn main:app --host 0.0.0.0 --port 8000 > server.log 2>&1 &

# Using pip (from app directory)
uvicorn main:app --host 0.0.0.0 --port 8000 > server.log 2>&1 &
```

To check the server log:

```bash
tail -f server.log  # Follow log in real-time
```

To stop the background server:

```bash
kill $(lsof -ti:8000)
```

### Access the Application

Open your browser and navigate to:

```
http://localhost:8000
```

## Usage

### Example Interactions

**Getting Started:**
- "How do I make chocolate chip cookies?"
- "Give me a recipe for chicken stir fry"
- "What can I make with eggs, cheese, and bread?"

**During Cooking (Step-by-Step):**
- Agent: "First, crack 2 eggs into a bowl. Let me know when done."
- You: "Done" or "Next" or just wait for camera to show it
- Agent: [Sees eggs in bowl] "Great! I can see the eggs. Now add a splash of milk..."

**Confirmation Methods:**
- Say "done", "next", "ready", "ok" when you complete a step
- Or simply let the camera show your progress - the agent will see it and continue
- Ask "what's next?" if you need the next step

**Troubleshooting:**
- "My sauce is too thick, what should I do?"
- "Can I substitute butter with oil?"
- "Does this look right?" (with camera on)
- "Is this done?" (agent will check the image)

### Getting Started with Cooking

1. **Ask for a Recipe**: Type "How do I make pasta carbonara?" or "Give me a simple chicken recipe"
2. **Start Camera**: Click "📷 Camera" to let the assistant see your workspace
3. **Enable Voice** (optional): Click "Start Audio" for hands-free interaction
4. **Follow Instructions**: The assistant will guide you step-by-step

### Text Mode

1. Type your cooking question or request in the input field
2. Click "Send" or press Enter
3. Receive step-by-step instructions and cooking tips
4. Ask follow-up questions anytime

### Voice Mode (Hands-Free Cooking)

1. Click "Start Audio" to begin voice interaction
2. Speak your questions or requests (e.g., "What's the next step?")
3. Receive audio responses with real-time transcription
4. Perfect for when your hands are busy cooking!

### Camera Mode (Visual Context)

1. Position your camera to view your kitchen countertop/workspace
2. Click "📷 Camera" to start automatic image capture
3. Grant camera permissions when prompted
4. Images are automatically captured every 10 seconds
5. The assistant will:
   - **Monitor each step completion** through the camera
   - **Automatically proceed** when it sees you've completed the current step
   - Provide guidance if something looks incorrect
   - Alert you to potential issues or safety concerns
6. You can also verbally confirm steps by saying "done", "next", or "ready"
7. Click "⏹️ Stop Camera" to end the camera session

**How Step Confirmation Works:**
- Agent gives you ONE step at a time
- You complete the step
- Agent sees completion in the image OR you say "done"
- Agent acknowledges and gives the next step
- This continues until the recipe is complete

**Camera Best Practices:**
- Position camera overhead or at an angle showing your work surface
- Ensure good lighting for better image recognition
- The assistant will actively watch for step completion
- You can work at your own pace - the agent adapts to you

## WebSocket API

### Endpoint

```
ws://localhost:8000/ws/{user_id}/{session_id}
```

**Path Parameters:**
- `user_id`: Unique identifier for the user
- `session_id`: Unique identifier for the session

**Response Modality:**
- Automatically determined based on model architecture
- Native audio models use AUDIO response modality
- Half-cascade models use TEXT response modality

### Message Format

**Client → Server (Text):**
```json
{
  "type": "text",
  "text": "Your message here"
}
```

**Client → Server (Image):**
```json
{
  "type": "image",
  "data": "base64_encoded_image_data",
  "mimeType": "image/jpeg"
}
```

**Client → Server (Audio):**
- Send raw binary frames (PCM audio, 16kHz, 16-bit)

**Server → Client:**
- JSON-encoded ADK `Event` objects
- See [ADK Events Documentation](https://google.github.io/adk-docs/) for event schemas

## Project Structure

```
bidi-demo/
├── app/
│   ├── google_search_agent/      # Agent definition module
│   │   ├── __init__.py           # Package exports
│   │   └── agent.py              # Agent configuration
│   ├── main.py                   # FastAPI application and WebSocket endpoint
│   ├── .env                      # Environment configuration (not in git)
│   └── static/                   # Frontend files
│       ├── index.html            # Main UI
│       ├── css/
│       │   └── style.css         # Styling
│       └── js/
│           ├── app.js                    # Main application logic
│           ├── audio-player.js           # Audio playback
│           ├── audio-recorder.js         # Audio recording
│           ├── pcm-player-processor.js   # Audio processing
│           └── pcm-recorder-processor.js # Audio processing
├── tests/                        # E2E tests and test logs
├── pyproject.toml               # Python project configuration
└── README.md                    # This file
```

## Code Overview

### Agent Definition (app/google_search_agent/agent.py)

The cooking assistant agent is configured with specialized instructions for kitchen guidance:

```python
agent = Agent(
    name="cooking_assistant",
    model=os.getenv("DEMO_AGENT_MODEL", "gemini-2.5-flash-native-audio-preview-12-2025"),
    tools=[google_search],
    instruction="""You are an expert cooking assistant helping users prepare meals...
    
    Camera Context:
    - Images are sent automatically every 10 seconds from workspace camera
    - ONLY comment on images when relevant and helpful to cooking
    - Don't narrate every image - use visual info strategically
    
    When to react to images:
    ✓ User asks about what they're doing
    ✓ Potential issues (burning, incorrect technique, safety)
    ✓ Verification needed before next step
    ✓ Significant progress warrants acknowledgment
    
    When NOT to react:
    ✗ Don't comment on every image
    ✗ Don't repeat observations if nothing changed
    ✗ Don't interrupt flow unnecessarily
    """
)
```

The agent intelligently balances visual monitoring with conversational flow, only using image information when it adds value to the cooking experience.

### Application Initialization (app/main.py:37-50)

```python
from google_search_agent.agent import agent

app = FastAPI()
session_service = InMemorySessionService()
runner = Runner(app_name="bidi-demo", agent=agent, session_service=session_service)
```

### WebSocket Handler (app/main.py:65-209)

The WebSocket endpoint implements the complete bidirectional streaming pattern:

1. **Accept Connection**: Establish WebSocket connection
2. **Configure Session**: Create `RunConfig` with automatic modality detection
3. **Initialize Queue**: Create `LiveRequestQueue` for message passing
4. **Start Concurrent Tasks**: Launch upstream and downstream tasks
5. **Handle Cleanup**: Close queue in `finally` block

### Concurrent Tasks

**Upstream Task** (app/main.py:125-172):
- Receives WebSocket messages (text, image, or audio binary)
- Converts to ADK format (`Content` or `Blob`)
- Sends to `LiveRequestQueue` via `send_content()` or `send_realtime()`

**Downstream Task** (app/main.py:174-187):
- Calls `runner.run_live()` with queue and config
- Receives `Event` stream from Live API
- Serializes events to JSON and sends to WebSocket

## Configuration

### Supported Models

The demo supports any Gemini model compatible with Live API:

**Native Audio Models** (recommended for voice):
- `gemini-2.5-flash-native-audio-preview-12-2025` (Gemini Live API)
- `gemini-live-2.5-flash-native-audio` (Vertex AI)

Set the model via `DEMO_AGENT_MODEL` in `.env` or modify `app/google_search_agent/agent.py`.

For the latest model availability and features:
- **Gemini Live API**: Check the [official Gemini API models documentation](https://ai.google.dev/gemini-api/docs/models)
- **Vertex AI Live API**: Check the [official Vertex AI models documentation](https://cloud.google.com/vertex-ai/generative-ai/docs/learn/models)

### RunConfig Options

The demo automatically configures bidirectional streaming based on model architecture (app/main.py:76-104):

**For Native Audio Models** (containing "native-audio" in model name):
```python
run_config = RunConfig(
    streaming_mode=StreamingMode.BIDI,
    response_modalities=["AUDIO"],
    input_audio_transcription=types.AudioTranscriptionConfig(),
    output_audio_transcription=types.AudioTranscriptionConfig(),
    session_resumption=types.SessionResumptionConfig()
)
```

**For Half-Cascade Models** (other models):
```python
run_config = RunConfig(
    streaming_mode=StreamingMode.BIDI,
    response_modalities=["TEXT"],
    input_audio_transcription=None,
    output_audio_transcription=None,
    session_resumption=types.SessionResumptionConfig()
)
```

The modality detection is automatic based on the model name. Native audio models use AUDIO response modality with transcription enabled, while half-cascade models use TEXT response modality for better performance.

## Troubleshooting

### Connection Issues

**Problem**: WebSocket fails to connect

**Solutions**:
- Verify API credentials in `app/.env`
- Check console for error messages
- Ensure uvicorn is running on correct port

### Audio Not Working

**Problem**: Audio input/output not functioning

**Solutions**:
- Grant microphone permissions in browser
- Verify browser supports Web Audio API
- Check that audio model is configured (native audio model required)
- Review browser console for errors

### Model Errors

**Problem**: "Model not found" or quota errors

**Solutions**:
- Verify model name matches your platform (Gemini vs Vertex AI)
- Check API quota limits in console
- Ensure billing is enabled (for Vertex AI)

## Development

### Code Formatting

This project uses black, isort, and flake8 for code formatting and linting. Configuration is inherited from the repository root.

**Using uv:**

```bash
uv run black .
uv run isort .
uv run flake8 .
```

**Using pip (with activated venv):**

```bash
black .
isort .
flake8 .
```

To check formatting without making changes:

```bash
# Using uv
uv run black --check .
uv run isort --check .

# Using pip
black --check .
isort --check .
```

## Additional Resources

- **ADK Documentation**: https://google.github.io/adk-docs/
- **Gemini Live API**: https://ai.google.dev/gemini-api/docs/live
- **Vertex AI Live API**: https://cloud.google.com/vertex-ai/generative-ai/docs/live-api
- **ADK GitHub Repository**: https://github.com/google/adk-python

## License

Apache 2.0 - See repository LICENSE file for details.
