---
name: agents
description: Build voice AI agents with ElevenLabs. Use when creating voice assistants, customer service bots, interactive voice characters, or any real-time voice conversation experience, and when configuring an agent's prompt, voice, LLM, turn-taking, dynamic variables or client tools.
license: MIT
compatibility: Requires internet access and the DeepSpace CLI, signed in (`npm install -g deepspace && deepspace auth login`).
metadata: {"openclaw": {"requires": {"bins": ["deepspace"]}}}
---

# ElevenLabs Agents Platform

Build voice AI agents with natural conversations, multiple LLM providers, client tools, and web embedding. Agents are created and connected through DeepSpace, so no ElevenLabs API key is needed.

## Before you start

Check that the DeepSpace CLI is installed and signed in:

```bash
deepspace auth whoami
```

If that fails, ask the user to run:

```bash
npm install -g deepspace
deepspace auth login
```

Usage is billed to the user's DeepSpace account at ElevenLabs' cost: creating an agent costs about $0.013 on a paid plan ($0.04 on the free plan), and each conversation is billed for the provider's reported cost of the call. A voice agent needs a web page to talk through; build it with `npm create deepspace` and publish it with `deepspace deploy`.

## How it works through DeepSpace

DeepSpace gives you five endpoints:

| Endpoint | What it does |
|----------|--------------|
| `elevenlabs/create-agent` | Creates a **private** agent (authentication on) and returns its `agent_id` |
| `elevenlabs/get-conversation-token` | Mints a WebRTC token for one conversation; returns `conversationToken`, `conversationId`, `sessionId` |
| `elevenlabs/get-signed-url` | Mints a signed WebSocket URL instead; returns `signed_url`, `sessionId` |
| `elevenlabs/settle-conversation` | Bills a finished conversation at its real cost; call it when the call ends |
| `elevenlabs/delete-agent` | Deletes an agent you created |

Minting reserves up to ten minutes of call cost (about $2 on a paid plan, $6.40 on the free plan) and settling releases what the call did not use. Always settle when a call ends; if you don't, DeepSpace settles it later on its own.

**Ownership:** only the account and app that created an agent can mint sessions for it or delete it. An agent created from the CLI (no app) cannot be used from a deployed app, so create the agent from the same place that will start conversations, usually the app itself.

## Quick Start

### 1. Create the agent

Write the definition to `agent.json`:

```json
{
  "name": "My Assistant",
  "prompt": "# Personality\nYou are Ava, a friendly assistant.\n\n# Goal\nHelp {{user_name}} with their question in two or three sentences.",
  "firstMessage": "Hi {{user_name}}! How can I help?",
  "voiceId": "6WwXjDDEMyNmFG95zycZ",
  "language": "en",
  "llm": "gemini-3.5-flash",
  "model": "eleven_v4_turbo",
  "turnEagerness": "normal",
  "turnTimeout": 10,
  "max_duration_seconds": 300,
  "dynamicVariables": {"user_name": "there"},
  "clientTools": [
    {
      "name": "show_product",
      "description": "Display a product on the user's screen",
      "parameters": {"productId": {"type": "string", "description": "Product ID, e.g. sku-123", "required": true}},
      "wait_for_response": true
    }
  ]
}
```

```bash
deepspace integrations invoke elevenlabs/create-agent --json -y -f agent.json
# -> {"ok":true,"data":{"agent_id":"agent_..."}}
```

Only `name`, `prompt` and `firstMessage` are required. Inside an app, send the same body with `integration.post("elevenlabs/create-agent", body)` and store the returned `agent_id`.

Agents are private, so ElevenLabs' public talk-to page and the `<elevenlabs-convai agent-id>` widget won't open them. Users talk to the agent through your app (step 2).

### 2. Start a conversation from the app (React)

```bash
npm install @elevenlabs/react
```

```typescript
import { integration } from "deepspace";
import { ConversationProvider, useConversationControls, useConversationStatus } from "@elevenlabs/react";

type Session = { conversationToken: string; conversationId: string; sessionId: string };

function Agent({ agentId }: { agentId: string }) {
  const { startSession, endSession } = useConversationControls();
  const { status } = useConversationStatus();

  async function start() {
    const res = await integration.post<Session>("elevenlabs/get-conversation-token", { agent_id: agentId });
    if (!res.success || !res.data) throw new Error(res.error);
    sessionStorage.setItem("voiceSession", JSON.stringify(res.data));
    await startSession({
      conversationToken: res.data.conversationToken,
      connectionType: "webrtc",
      dynamicVariables: { user_name: "Sam" },
      clientTools: {
        show_product: async ({ productId }) => {
          document.getElementById("product")!.setAttribute("src", `/products/${productId}`);
          return "shown";
        },
      },
    });
  }

  if (status === "connected") return <button onClick={() => endSession()}>End conversation</button>;
  return <button onClick={start}>Start conversation</button>;
}

async function settle() {
  const saved = sessionStorage.getItem("voiceSession");
  if (!saved) return;
  const { sessionId, conversationId } = JSON.parse(saved);
  await integration.post("elevenlabs/settle-conversation", { sessionId, conversationId });
  sessionStorage.removeItem("voiceSession");
}

export function App({ agentId }: { agentId: string }) {
  return (
    <ConversationProvider onDisconnect={settle} onError={(e) => console.error("Conversation error:", e)}>
      <Agent agentId={agentId} />
    </ConversationProvider>
  );
}
```

The token is single-use and short-lived, so mint a new one for every conversation. `elevenlabs/get-signed-url` works the same way for a WebSocket connection (`startSession({ signedUrl })`), but its settlement relies on the conversation ID the client reports, so prefer the WebRTC token.

### 3. Clean up

```bash
deepspace integrations invoke elevenlabs/delete-agent --json -y -d '{"agent_id":"agent_..."}'
```

DeepSpace cannot update an agent. To change the prompt, voice or tools, create a new agent, switch the app to its ID, and delete the old one.

## Configuration

`elevenlabs/create-agent` accepts:

| Field | Default | Notes |
|-------|---------|-------|
| `name`, `prompt`, `firstMessage` | required | `prompt` and `firstMessage` can use `{{variables}}` |
| `voiceId` | `6WwXjDDEMyNmFG95zycZ` (Eldrin) | Any voice ID from `elevenlabs/list-voices` |
| `language` | `en` | ISO 639-1 code |
| `llm` | `gemini-3.5-flash` | See the model table below |
| `model` | `eleven_v4_turbo` | TTS model; also `eleven_flash_v2_5`, `eleven_flash_v2` (English only), `eleven_multilingual_v2` |
| `turnEagerness` | `normal` | `patient` (waits longer for user to finish), `normal`, or `eager` (responds quickly) |
| `turnTimeout` | 10 | Seconds of silence (1-120) before the agent re-engages |
| `max_duration_seconds` | | 1-600; calls are capped at ten minutes |
| `backupLlm` | provider default | `default` or `disabled` (no silent fallback to another LLM) |
| `dynamicVariables` | | Up to 20 string, number or boolean defaults, filled per conversation with `dynamicVariables` in `startSession` |
| `clientTools` | | Tools that run in the browser (see Tools) |

**LLMs** (`llm`):

| Provider | Models |
|----------|--------|
| OpenAI | `gpt-6.2-sol`, `gpt-6.2-astra`, `gpt-6.1-sol`, `gpt-6.1-terra`, `gpt-6-sol`, `gpt-6-luna`, `gpt-6-astra`, `gpt-5.6-sol`, `gpt-5.6-terra`, `gpt-5.6-luna`, `gpt-5.5`, `gpt-5.5-2026-04-23`, `gpt-5.4`, `gpt-5.4-mini`, `gpt-5.4-nano`, `gpt-5.4-2026-03-05`, `gpt-5.4-mini-2026-03-17`, `gpt-5.4-nano-2026-03-17`, `gpt-4.1`, `gpt-4.1-mini`, `gpt-4o`, `gpt-4o-mini` |
| Anthropic | `claude-opus-5-5`, `claude-opus-5`, `claude-sonnet-5-5`, `claude-opus-4-7`, `claude-opus-4-6`, `claude-sonnet-4-6`, `claude-haiku-4-5` |
| Google | `gemini-4-hydrogen`, `gemini-4-neon`, `gemini-4-argon`, `gemini-3.8-flash`, `gemini-3.7-flash`, `gemini-3.6-flash`, `gemini-3.5-flash`, `gemini-3.5-flash-lite`, `gemini-3.1-flash-lite-preview`, `gemini-3.1-pro-preview`, `gemini-3-pro-preview`, `gemini-3-flash-preview`, `gemini-2.5-flash`, `gemini-2.5-flash-lite` |
| ElevenLabs | `glm-52`, `deepseek-v41-flash`, `glm-45-air-fp8`, `qwen3-30b-a3b`, `qwen36-35b-a3b`, `qwen35-35b-a3b`, `qwen35-397b-a17b`, `nemotron-35-super-vl-nvfp4`, `gpt-oss-120b` |

To run an agent on an ElevenLabs Realtime model instead of a separate LLM and TTS model, use the `realtime` skill (not adapted for DeepSpace yet).

**Voices:** `6WwXjDDEMyNmFG95zycZ` (Eldrin, male), `OZ0L6eISlOejga3XjDFt` (Talia, female). ElevenLabs retires its older default voices (George, Sarah and the rest of that set) on 2026-12-31; pick another with `deepspace integrations invoke elevenlabs/list-voices --json -y -d '{}'`.

## System Prompt Structure

Section the prompt with markdown headings — the model prioritizes and interprets instructions more reliably ([prompting guide](https://elevenlabs.io/docs/eleven-agents/best-practices/prompting-guide)):

```
# Personality   – named character, 2-3 traits
# Environment   – where they work, who they talk to
# Tone          – vocal style as 4-5 bullets
# Goal          – what success looks like (numbered for multi-step flows)
```

Keep instructions short and action-based. Mark critical steps with "This step is important." Write critical refusal and safety rules into the prompt, since custom Guardrails are not available through DeepSpace.

## Tools

Through DeepSpace an agent can use **client tools**, which run in the user's browser. Declare them on the agent with `clientTools` (name, description, a `parameters` map of `{type, description, required}`, and `wait_for_response` when the agent should wait for the result), then implement each one under the same name in `startSession({ clientTools })`:

```javascript
clientTools: {
  show_product: async ({ productId }) => {
    document.getElementById("product").src = `/products/${productId}`;
    return "shown"; // returned to the agent when wait_for_response is true
  }
}
```

A client tool can call your app's own code, including `integration.post(...)` to other DeepSpace integrations, so it also covers most jobs a webhook tool would do. See [Client Tools Reference](references/client-tools.md) for the client-side handler patterns; its agent-creation examples use the ElevenLabs SDK directly.

## Not available through DeepSpace

These ElevenLabs features need a direct ElevenLabs account and API key; DeepSpace's `create-agent` does not pass them through, and there is no update endpoint to add them later:

- Webhook (server) tools, built-in system tools (`end_call`, `language_detection`, `transfer_to_number`, `transfer_to_agent`, `skip_turn`, `voicemail_detection`, `play_keypad_touch_tone`, `update_state`), `run_subagent`, knowledge bases, and integration tools (Cal.com, Salesforce, HubSpot, Zendesk)
- Workflows, procedures, and the SDK `Agent`, `Tool` and `Workflow` builders
- Guardrails (`platform_settings.guardrails`)
- Agent tests and evaluation criteria
- The public talk-to page and the `<elevenlabs-convai>` embed widget (DeepSpace agents are private)
- Outbound phone calls through Twilio or Exotel, and SIP or phone numbers
- Listing, reading, updating, pulling or pushing agents, and the `elevenlabs agents` CLI project layout
- ElevenLabs Realtime models (`conversation_config.realtime_model`)

The [ElevenLabs Agents documentation](https://elevenlabs.io/docs/eleven-agents) covers these for a direct account.

## Error Handling

The CLI prints one JSON line; inside an app `integration.post` returns `{ success, data, error }`.

- **Not signed in**: run `deepspace auth login`
- **`insufficient_credits`**: the account needs credits; minting reserves about $2 per conversation
- **Agent refused when minting or deleting**: it was created by another account or app (see Ownership), or before ownership records existed; create a new one
- **400 / validation error**: check required fields, `max_duration_seconds` (1-600) and variable names (letters, digits, `_`)
- **504 or a timeout**: the provider timed out during a latency spike. Retry `create-agent` only after checking it did not succeed (a retry can create a second agent), and mint a fresh token only when the user starts again

## References

- [Client Tools](references/client-tools.md) - client-side tool handlers (its agent setup uses the direct API)
- [Agent Configuration](references/agent-configuration.md), [Widget Embedding](references/widget-embedding.md), [Outbound Calls](references/outbound-calls.md), [Using the Procedure API](references/using-procedure-api.md), [Writing Procedures](references/writing-procedures.md), [Installation Guide](references/installation.md) - direct ElevenLabs account only
