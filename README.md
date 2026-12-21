# Gifsk

Gifsk is a Discord minigames bot focused on duels, with Rock-Paper-Scissors (RPS), Russian Roulette, and Mafia.

## Commands

Use the slash commands in a server:

- `/duel [opponent:<member>]` and `/rps [opponent:<member>]` (omit the opponent to play Gifsk Bot)
- `/rr` (the Russian Roulette command) with the `action` option (`create`, `join`, `leave`, `start`, `status`, or `solo`) and optional `lobby_id`
- `/mafia` with the `action` option (`create`, `join`, `leave`, `start`, or `status`) and optional `lobby_id`
- `/cancel`, `/lobby`, `/stats_check`, `/game_state`, `/leaderboard`, and `/streaks`
- `/help [topic]` and `/info command:<name>`
- `/force_cancel member:<member>` (admins only)

The bot also supports prefix commands using `,` (for example, `,help`, `,duel`, `,rps`, and `,rr solo`). Russian Roulette uses `rr` as its command name. Admin controls use `,e` in DMs only. The legacy UNO code is not exposed as a command.

## Setup notes

- Add `DISCORD_TOKEN` to `.env`.
- Invite the bot with both the `bot` and `applications.commands` scopes.
- Enable the **Message Content Intent** for the bot in the Discord Developer Portal for prefix commands. Slash commands do not depend on this intent.
- For local AI replies, install and run [Ollama](https://ollama.com/download), then pull `qwen2.5:7b` with `ollama pull qwen2.5:7b`. Gifsk uses this text-chat model rather than a smaller vision model for better general answers. The first reply after the model loads can take longer; Ollama keeps it loaded for ten minutes after a request. The bot and Ollama must run on the same machine by default. To allow Ollama to select the integrated GPU on Windows, set the user environment variable `OLLAMA_IGPU_ENABLE=1` and restart Ollama.
- To keep Gifsk on Wispbyte while Ollama runs on your Windows PC without owning a domain, use a [Cloudflare Quick Tunnel](https://developers.cloudflare.com/tunnel/get-started/quick-tunnels/) with the authenticated proxy. In PowerShell, from the project folder, generate a secret and start the proxy:
  ```powershell
  $secret = python -c "import secrets; print(secrets.token_urlsafe(32))"
  $env:OLLAMA_PROXY_TOKEN = $secret
  Write-Output $secret
  python ollama_proxy.py
  ```
  Copy the printed secret directly into Wispbyte's `OLLAMA_API_KEY` environment variable; do not share it. In a second PowerShell window, run `cloudflared tunnel --url http://127.0.0.1:11435` and set Wispbyte's `OLLAMA_BASE_URL` to the printed `https://….trycloudflare.com` URL. Restart Gifsk. The proxy only allows authenticated access to the Ollama endpoints Gifsk needs and listens on localhost port `11435`. Keep Ollama, the proxy, and `cloudflared` running on the PC. Quick Tunnels require no account or domain, but are for testing, have no uptime guarantee, and their URL changes when restarted. Never expose port `11434` directly.
- To customize Gifsk's personality locally, edit `ai_personality.txt` beside `ollama_proxy.py`. The proxy adds its contents to the Ollama system prompt on every chat request, so edits take effect immediately without restarting the proxy or bot. This file is git-ignored and stays on the PC.
- For optional web knowledge, edit `ai_knowledge_sources.json` beside `ollama_proxy.py` and add up to five public website domains under `allowed_domains`, for example `["docs.example.com"]`. Wikipedia is included automatically. Gifsk only looks things up for current-fact questions (such as who won this year's Super Bowl), explicit lookup requests, or questions about a selected source; it does not search for ordinary banter or stable basic facts. Normally only the latest user message is sent to Wikipedia or [Tavily](https://docs.tavily.com/documentation/keyless.md). If an explicit lookup says "check it/that" in a reply thread, up to three directly linked messages from the same user and Gifsk are included to resolve the reference; unrelated channel history is not sent. Tavily's free keyless access is rate-limited and restricts results to configured domains. If keyless access is rate-limited, set `TAVILY_API_KEY` in the local `.env`; Tavily's free account has 1,000 credits per month and does not require a credit card. Never paste the API key into chat or commit it. The proxy supplies short excerpts and source links to the model; it does not crawl full pages. This file is git-ignored and local.
- For a stable hostname, use a [named Cloudflare Tunnel](https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/get-started/create-remote-tunnel/) with a domain managed by Cloudflare and protect it with an Access **Service Auth** policy. Set `OLLAMA_BASE_URL`, `OLLAMA_ACCESS_CLIENT_ID`, and `OLLAMA_ACCESS_CLIENT_SECRET` in Wispbyte. Do not configure both authentication methods unless needed.
- AI replies are off by default in every server. In a DM with Gifsk, use `,e ai list` to find server IDs, then `,e ai <server_id> on` to enable replies for a server or `,e ai <server_id> off` to disable them. Use `,e ai stop` to disable AI in all servers and unload the model from Ollama; this does not stop the Ollama service. When enabled, Gifsk responds to mentions and replies from users or other bots; bots must directly mention Gifsk or reply to one of Gifsk's messages. Bot-authored commands are ignored, and Gifsk sends channel replies to bot messages without creating a reply chain.
- Slash commands are synced globally at startup. Legacy guild-scoped copies are cleared to prevent duplicate slash commands.

The in-app `/help` and `/info` commands are the current Gifsk command reference. Edit the Markdown files in `help/` to update those menus and command descriptions.
