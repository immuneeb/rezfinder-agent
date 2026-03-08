# Restaurant Reservation Agent

A Telegram bot that finds and books NYC restaurant reservations for you -- just tell it what you want and it handles the rest.

## Architecture

Telegram bot receives user preferences -> Claude Agent SDK (Opus 4.5) orchestrates browser automation via Playwright MCP -> Agent navigates Resy, OpenTable, and venue websites -> Handles CAPTCHAs through noVNC human-in-the-loop -> Completes reservations and confirms via Telegram. Fully containerized with Docker Compose, deployed on DigitalOcean.

```
+------------------+     +-------------------------------------------------------+
|   Telegram       |     |              Docker Container                          |
|   (Your Phone)   |     |  +--------------------------------------------------+ |
|                  | --> |  |          Telegram Bot (Python)                     | |
|  "Find Italian   |     |  +-------------------------+------------------------+ |
|   for 2 Friday"  |     |                            |                          |
|                  |     |                            v                          |
|                  |     |  +--------------------------------------------------+ |
|                  |     |  |     Claude Agent SDK (Opus 4.5) - Agentic Loop   | |
|                  |     |  |     Think -> Act -> Observe -> Repeat             | |
|                  |     |  +-------------------------+------------------------+ |
|                  |     |                            |                          |
|                  |     |                            v                          |
|                  |     |  +--------------------------------------------------+ |
|                  |     |  |     Playwright MCP (Browser Automation)           | |
|                  |     |  |     Resy / OpenTable / Venue Websites             | |
|                  |     |  +-------------------------+------------------------+ |
|                  |     |                            |                          |
|  Tap noVNC link  | <-- |  |   Chromium + noVNC (port 6080)                   | |
|  to solve CAPTCHA|     |  |   Browser visible via web interface              | |
+------------------+     +-------------------------------------------------------+
```

## Key Outcomes

- **End-to-end autonomous restaurant booking** -- from natural language request to confirmed reservation
- **Multi-platform search** across Resy, OpenTable, and individual restaurant websites
- **CAPTCHA handling via noVNC integration** -- bot detects CAPTCHAs, sends you a browser link, you solve it, bot continues
- **Containerized deployment with Docker Compose** -- single command to build and run

## Tech Stack

| Component | Technology |
|-----------|-----------|
| AI Orchestration | Claude Agent SDK, Anthropic Opus 4.5 |
| Browser Automation | Playwright MCP |
| Bot Interface | Telegram Bot API, python-telegram-bot |
| CAPTCHA Handling | noVNC, x11vnc, Xvfb |
| Containerization | Docker, Docker Compose |
| Deployment | DigitalOcean |
| Language | Python 3.11+ |

## Setup

### Prerequisites

- Python 3.11+
- Node.js (for Playwright MCP)
- Docker and Docker Compose (for containerized deployment)
- A Telegram bot token (from [@BotFather](https://t.me/BotFather))
- An Anthropic API key

### 1. Clone the repository

```bash
git clone https://github.com/immuneeb/rezfinder-agent.git
cd rezfinder-agent
```

### 2. Configure environment variables

```bash
cp .env.example .env
```

Edit `.env` and fill in your credentials:

```
TELEGRAM_BOT_TOKEN=your-telegram-bot-token
ANTHROPIC_API_KEY=your-anthropic-api-key
```

### 3a. Run with Docker (recommended)

```bash
docker-compose build
docker-compose up -d
```

The bot will start listening for Telegram messages. The noVNC browser interface is available at `http://localhost:6080` for CAPTCHA solving.

### 3b. Run locally (without Docker)

```bash
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
playwright install chromium

python run_local.py
```

When running locally, the browser opens directly on your screen for CAPTCHA solving.

## Usage

1. Open Telegram and message your bot
2. Send `/start` to see the welcome message
3. Describe what you are looking for:
   - "Find me Italian restaurants in West Village for 2 on Friday 7pm"
   - "Cozy date night spot in SoHo for Saturday"
   - "Steakhouse near Midtown for a business dinner, party of 4"
   - "Jazz bar for 2 tomorrow around 8pm"
4. The bot searches food publications, checks availability across booking platforms, and returns results with direct booking links
5. If a CAPTCHA appears, the bot sends you a link to solve it, then continues searching

### Commands

| Command | Description |
|---------|-------------|
| `/start` | Welcome message and instructions |
| `/help` | Detailed help and tips |
| `/cancel` | Cancel current search |
| `/stop` | Force kill all background processes |

## Project Structure

```
rezfinder-agent/
  bot/
    __init__.py
    main.py               # Telegram bot entry point
    agent_workflow.py      # Claude Agent SDK workflow
    captcha_handler.py     # CAPTCHA detection and noVNC flow
    venues.py              # Venue configurations and discovery
    search_validator.py    # Search validation and logging
  Dockerfile
  docker-compose.yml
  supervisord.conf         # Process manager for Docker container
  requirements.txt
  run_local.py             # Local (non-Docker) runner
  setup_server.sh          # DigitalOcean server provisioning
  .env.example             # Template for environment variables
```

## How It Works

1. **Parse Request** -- The bot extracts cuisine type, neighborhood, party size, date, and time from your message.

2. **Phase 1: Curated Discovery** -- The Claude agent searches Eater NY and The Infatuation for top restaurant recommendations matching your criteria.

3. **Phase 2: Google Maps Fallback** -- If curated picks are fully booked, the agent searches Google Maps for highly-rated alternatives (4.5+ stars).

4. **Availability Verification** -- For each restaurant, the agent checks Resy, then OpenTable, then the restaurant's own website, stopping as soon as availability is found.

5. **Results** -- You receive a formatted message with available time slots, booking links, Google Maps links, and which platforms were checked.

## License

MIT
