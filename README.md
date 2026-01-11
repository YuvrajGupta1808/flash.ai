# AI Chat Bot Project

A comprehensive AI-powered chat bot system with embedded hardware support and cloud server integration.

## Overview

This project implements a complete AI chat bot solution featuring:
- **Bot**: TuyaAI-based embedded chat bot with display and UI capabilities
- **Server**: Python FastAPI backend for AI processing and chat management

The system provides a seamless chat experience on TuyaAI hardware platforms.

## Features

### Bot Component
- TuyaAI platform support
- Interactive display with touch interface
- WiFi connectivity and network configuration
- Real-time chat interface
- Multiple language support (English, Chinese)
- System monitoring and diagnostics

### Server Component
- FastAPI-based REST API
- AI chat processing
- Asset management
- Scalable Python architecture
- Comprehensive testing suite

## Participants

- **Yuvraj Gupta** - Developer
- **Shubham Kumar** - Developer

## Hardware Support

The bot is designed for TuyaAI development boards:
- T5AI Mini LCD (1.54")
- T5AI Moji (1.28")
- Tuya T5AI boards with different LCD sizes (3.5")
- T5AI Core and EVB variants
- T5AI boards with camera support

## Getting Started

### Prerequisites
- TuyaAI SDK for bot development
- Python 3.8+ for server
- CMake build system
- UV package manager (for server)

### Bot Setup
1. Navigate to `bot/` directory
2. Start an virtual environment by . ./export.sh
2. Configure your target board using configs in `tos.py config choice`
3. Build with CMake:
   ```bash
   cd bot
   tos.py build && tos.py flash
   tos.py monitors
   ```

### Server Setup
1. Navigate to `server/` directory
2. Install dependencies:
   ```bash
   cd server
   uv sync
   ```
3. Run the server:
   ```bash
   uv run python -m app
   ```

## Project Structure

```
├── bot/                    # Embedded bot application
│   ├── config/            # Board-specific configurations
│   ├── include/           # Header files
│   ├── src/               # Source code
│   ├── assets/            # UI assets and language files
│   └── CMakeLists.txt     # Build configuration
├── server/                # Python server application
│   ├── app/               # FastAPI application
│   ├── tests/             # Test suite
│   ├── assets/            # Server assets
│   └── pyproject.toml     # Python project configuration
└── README.md              # This file
```

## Development

### Bot Development
- Uses TuyaAI SDK framework
- Supports Kconfig for configuration management
- Multi-language asset system
- Modular component architecture

### Server Development
- FastAPI for REST API
- UV for dependency management
- Pytest for testing
- Modern Python async/await patterns

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Add tests if applicable
5. Submit a pull request

## License

This project is open source. Please check individual component licenses for specific terms.
