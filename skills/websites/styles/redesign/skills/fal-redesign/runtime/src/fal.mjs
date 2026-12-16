// Thin client for fal models and Claude, both through the DeepSpace CLI.
// `deepspace auth login` once; usage is billed to the DeepSpace account, so no provider keys.

import { execFile } from "node:child_process";
import { writeFileSync, unlinkSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { promisify } from "node:util";

const execFileP = promisify(execFile);
const POLL_MS = 5_000;

// Default Claude model for the text and vision steps. Override with FAL_SITE_MODEL.
export const DEFAULT_MODEL = process.env.FAL_SITE_MODEL || "claude-sonnet-5-5";

// Invoke one DeepSpace integration endpoint and return its parsed JSON result.
// The body goes through a file: inline images make it too large for argv or a pipe.
// timeoutMs raises the CLI's 120 s default for long synchronous calls (a timed-out call may still be billed).
export async function invoke(target, body, { timeoutMs } = {}) {
  const file = join(tmpdir(), `fal-site-${process.pid}-${Math.random().toString(36).slice(2)}.json`);
  writeFileSync(file, JSON.stringify(body));
  let stdout;
  try {
    const args = ["integrations", "invoke", target, "--body-file", file, "--json", "-y", ...(timeoutMs ? ["--timeout", String(timeoutMs)] : [])];
    ({ stdout } = await execFileP("deepspace", args, { maxBuffer: 64 << 20 }));
  } catch (e) {
    if (e.code === "ENOENT") throw new Error("The deepspace CLI is not installed. Run: npm install -g deepspace && deepspace auth login");
    stdout = e.stdout;
    if (!stdout) throw e;
  } finally {
    unlinkSync(file);
  }
  return JSON.parse(stdout);
}

// Run a fal model to completion: submit, poll, return its output.
export async function falRun(model, input, { maxCostUsd = 2, timeoutMs = 600_000 } = {}) {
  let job;
  for (let attempt = 1; ; attempt++) {
    job = await invoke("fal/run-model", { model_id: model, input, maxCostUsd });
    // A rate-limited run was refused with its hold released: no job exists, so resubmit after a pause.
    const refused = job.billing === "released" && String(job.error).includes("429");
    if (!refused || attempt === 5) break;
    await new Promise((r) => setTimeout(r, POLL_MS * 3 * attempt));
  }
  const jobId = job?.data?.jobId;
  if (!jobId) throw new Error(`fal ${model} failed to start: ${JSON.stringify(job).slice(0, 400)}`);
  const deadline = Date.now() + timeoutMs;
  while (Date.now() < deadline) {
    await new Promise((r) => setTimeout(r, POLL_MS));
    // A failed or unreadable poll (a passing network or fal error) counts as still pending until the deadline.
    const res = await invoke("fal/get-result", { request_id: jobId }).catch(() => null);
    const status = String(res?.data?.status || "").toUpperCase();
    if (status === "COMPLETED") return res.data.output ?? res.data.result ?? {};
    if (["FAILED", "ERROR", "CANCELLED"].includes(status)) throw new Error(`fal ${model} failed: ${JSON.stringify(res).slice(0, 400)}`);
  }
  throw new Error(`fal ${model} timed out; request_id ${jobId} may still be running, so do not resubmit`);
}

async function claude({ content, system_prompt, model, temperature, max_tokens }) {
  // Up to 16k output tokens can take several minutes, past the CLI's 120 s default.
  const res = await invoke("anthropic/chat-completion", {
    model,
    max_tokens,
    temperature: Math.min(temperature, 1),
    ...(system_prompt ? { system: system_prompt } : {}),
    messages: [{ role: "user", content }],
  }, { timeoutMs: 900_000 });
  if (!res.ok) throw new Error(`anthropic/chat-completion error: ${JSON.stringify(res).slice(0, 400)}`);
  return (res.data.content || []).filter((b) => b.type === "text").map((b) => b.text).join("");
}

// Text-only LLM.
export async function llm({
  prompt,
  system_prompt,
  model = DEFAULT_MODEL,
  temperature = 0.9,
  max_tokens = 12_000,
} = {}) {
  return await claude({ content: prompt, system_prompt, model, temperature, max_tokens });
}

function imageBlock(url) {
  const m = /^data:([^;]+);base64,(.*)$/s.exec(url);
  return m
    ? { type: "image", source: { type: "base64", media_type: m[1], data: m[2] } }
    : { type: "image", source: { type: "url", url } };
}

// Vision LLM: same model, with images attached (https URLs or data URIs).
export async function llmVision({
  prompt,
  image_urls,
  system_prompt,
  model = DEFAULT_MODEL,
  temperature = 0.6,
  max_tokens = 4_000,
} = {}) {
  if (!Array.isArray(image_urls) || !image_urls.length) {
    throw new Error("llmVision requires image_urls: string[]");
  }
  const content = [...image_urls.map(imageBlock), { type: "text", text: prompt }];
  return await claude({ content, system_prompt, model, temperature, max_tokens });
}

export async function gptImage2({ prompt, image_size = { width: 1536, height: 1024 }, quality = "high" }) {
  const out = await falRun("openai/gpt-image-2", {
    prompt,
    image_size,
    quality,
    num_images: 1,
    output_format: "png",
  });
  const url = out?.images?.[0]?.url;
  if (!url) throw new Error(`gpt-image-2 returned no image: ${JSON.stringify(out).slice(0, 300)}`);
  return url;
}

export async function downloadAsDataUri(url) {
  const res = await fetch(url);
  if (!res.ok) throw new Error(`download ${url} failed: ${res.status}`);
  const mime = res.headers.get("content-type") || "image/png";
  const buf = Buffer.from(await res.arrayBuffer());
  return `data:${mime};base64,${buf.toString("base64")}`;
}
