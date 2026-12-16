import { spawn } from "node:child_process";
import { readFile } from "node:fs/promises";
import path from "node:path";
import type { CliArgs } from "../types";

// DeepSpace runs Nano Banana 3 on the user's DeepSpace account, so no provider keys are needed.
// Text-only prompts call `gemini/generate-image`. Prompts with reference images run fal's edit model
// (`fal/run-model`, then poll `fal/get-result`). A model id containing "/" is treated as a fal model.
const DEFAULT_MODEL = "gemini-nano-banana-3";
const DEFAULT_EDIT_MODEL = "google/nano-banana-3/edit";
const POLL_INTERVAL_MS = 6_000;
const POLL_TIMEOUT_MS = 10 * 60_000;
const RATE_LIMIT_RETRIES = 6;
// gemini/generate-image answers only when the image is done; the CLI's 120 s default can cut off a billed 4K render.
const SYNC_IMAGE_TIMEOUT_MS = 600_000;

type InvokeResult = {
  ok?: boolean;
  code?: string;
  error?: string;
  data?: Record<string, any>;
};

export function getDefaultModel(): string {
  return process.env.DEEPSPACE_IMAGE_MODEL || DEFAULT_MODEL;
}

export function validateArgs(_model: string, args: CliArgs): void {
  if (args.n > 1) {
    throw new Error("DeepSpace provider saves one image per task. Set --n 1 or add more batch tasks.");
  }
}

export function getDefaultOutputExtension(_model: string, args: CliArgs): string {
  return args.responseFormat === "url" ? ".txt" : ".png";
}

export function isFalModel(model: string): boolean {
  return model.includes("/");
}

/** The fal model to run: reference images need an edit variant (e.g. google/nano-banana-3/edit). */
export function resolveFalModelId(model: string, hasRefs: boolean): string {
  if (!isFalModel(model)) return DEFAULT_EDIT_MODEL;
  if (!hasRefs || model.endsWith("/edit")) return model;
  return `${model}/edit`;
}

export function resolveResolution(args: Pick<CliArgs, "imageSize" | "quality">): string {
  if (args.imageSize) return args.imageSize;
  return args.quality === "normal" ? "1K" : "2K";
}

export function resolveAspectRatio(ar: string | null): string {
  if (!ar) return "auto";
  if (ar === "2.35:1") return "21:9";
  return ar;
}

async function toDataUrl(refPath: string): Promise<string> {
  if (/^https?:\/\//i.test(refPath)) return refPath;
  const bytes = await readFile(refPath);
  const ext = path.extname(refPath).toLowerCase();
  const mime = ext === ".jpg" || ext === ".jpeg" ? "image/jpeg" : ext === ".webp" ? "image/webp" : "image/png";
  return `data:${mime};base64,${Buffer.from(bytes).toString("base64")}`;
}

export function buildInput(
  prompt: string,
  args: Pick<CliArgs, "aspectRatio" | "imageSize" | "quality">,
  imageUrls: string[],
): Record<string, unknown> {
  const input: Record<string, unknown> = {
    prompt,
    aspect_ratio: resolveAspectRatio(args.aspectRatio),
    resolution: resolveResolution(args),
    num_images: 1,
    output_format: "png",
  };
  if (imageUrls.length > 0) input.image_urls = imageUrls;
  return input;
}

function invoke(target: string, body: unknown, timeoutMs?: number): Promise<InvokeResult> {
  const bin = process.env.DEEPSPACE_BIN || "deepspace";
  const args = ["integrations", "invoke", target, "-f", "-", "--json", "-y"];
  if (timeoutMs) args.push("--timeout", String(timeoutMs));
  return new Promise((resolve, reject) => {
    const child = spawn(bin, args, {
      stdio: ["pipe", "pipe", "pipe"],
    });
    let stdout = "";
    let stderr = "";
    child.stdout.on("data", (d) => (stdout += d));
    child.stderr.on("data", (d) => (stderr += d));
    child.on("error", (err) =>
      reject(
        new Error(
          `Could not run the DeepSpace CLI (${err.message}). Install it with \`npm install -g deepspace\` and run \`deepspace auth login\`.`,
        ),
      ),
    );
    child.on("close", () => {
      try {
        resolve(JSON.parse(stdout.trim()) as InvokeResult);
      } catch {
        reject(new Error(`DeepSpace ${target} returned no JSON: ${(stdout + stderr).slice(-600)}`));
      }
    });
    child.stdin.end(JSON.stringify(body));
  });
}

const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms));

function isRateLimited(res: InvokeResult): boolean {
  return /429|rate limit|too many requests/i.test(res.error ?? "");
}

function decodeDataUrl(url: string): Uint8Array {
  return Uint8Array.from(Buffer.from(url.split(",", 2)[1]!, "base64"));
}

async function generateWithGemini(prompt: string, model: string, args: CliArgs): Promise<Uint8Array> {
  const body: Record<string, unknown> = { prompt, model, imageSize: resolveResolution(args) };
  if (args.aspectRatio) body.aspectRatio = resolveAspectRatio(args.aspectRatio);
  let res: InvokeResult = {};
  for (let attempt = 0; attempt <= RATE_LIMIT_RETRIES; attempt++) {
    res = await invoke("gemini/generate-image", body, SYNC_IMAGE_TIMEOUT_MS);
    if (res.ok || !isRateLimited(res) || attempt === RATE_LIMIT_RETRIES) break;
    await sleep(15_000 * (attempt + 1));
  }
  if (!res.ok) {
    throw new Error(`DeepSpace gemini/generate-image failed (${res.code ?? "error"}): ${res.error ?? JSON.stringify(res)}`);
  }
  const image = res.data?.base64Images?.[0] as string | undefined;
  if (!image) throw new Error(`No image in DeepSpace result: ${(res.data?.text ?? JSON.stringify(res.data)).slice(0, 600)}`);
  if (res.data?.costUsd !== undefined) console.error(`[deepspace] ${model} cost $${res.data.costUsd}`);
  if (args.responseFormat === "url") return new Uint8Array(Buffer.from(image, "utf-8"));
  return decodeDataUrl(image);
}

export async function generateImage(prompt: string, model: string, args: CliArgs): Promise<Uint8Array> {
  if (args.referenceImages.length === 0 && !isFalModel(model)) return generateWithGemini(prompt, model, args);

  const imageUrls = await Promise.all(args.referenceImages.map(toDataUrl));
  const modelId = resolveFalModelId(model, imageUrls.length > 0);
  const resolution = resolveResolution(args);
  const body = {
    model_id: modelId,
    input: buildInput(prompt, args, imageUrls),
    maxCostUsd: resolution === "4K" || resolution === "8K" ? 4 : 2,
  };

  let start: InvokeResult | null = null;
  for (let attempt = 0; attempt <= RATE_LIMIT_RETRIES; attempt++) {
    start = await invoke("fal/run-model", body);
    if (start.ok && start.data?.jobId) break;
    if (!isRateLimited(start) || attempt === RATE_LIMIT_RETRIES) {
      throw new Error(`DeepSpace fal/run-model failed (${start.code ?? "error"}): ${start.error ?? JSON.stringify(start)}`);
    }
    await sleep(15_000 * (attempt + 1));
  }
  const jobId = start!.data!.jobId as string;
  console.error(`[deepspace] fal ${modelId} job ${jobId}`);

  const deadline = Date.now() + POLL_TIMEOUT_MS;
  while (Date.now() < deadline) {
    await sleep(POLL_INTERVAL_MS);
    const res = await invoke("fal/get-result", { request_id: jobId });
    if (!res.ok) {
      if (isRateLimited(res)) continue;
      throw new Error(`DeepSpace fal/get-result failed (${res.code ?? "error"}): ${res.error ?? JSON.stringify(res)}`);
    }
    const data = res.data ?? {};
    const status = String(data.status ?? "").toUpperCase();
    if (status === "FAILED" || status === "ERROR" || status === "CANCELLED") {
      throw new Error(`DeepSpace fal job ${jobId} failed: ${JSON.stringify(data).slice(0, 600)}`);
    }
    const output = data.output ?? data.result;
    if (status !== "COMPLETED" && !output) continue;

    const cost = data.costUsd ?? data.cost;
    if (cost !== undefined) console.error(`[deepspace] ${modelId} cost $${cost}`);
    const url = output?.images?.[0]?.url as string | undefined;
    if (!url) throw new Error(`No image in DeepSpace result: ${JSON.stringify(data).slice(0, 600)}`);
    if (args.responseFormat === "url") return new Uint8Array(Buffer.from(url, "utf-8"));
    if (url.startsWith("data:")) return decodeDataUrl(url);
    const img = await fetch(url).catch((e) => {
      throw new Error(`DeepSpace result download failed for ${url}: ${e}`);
    });
    if (!img.ok) throw new Error(`DeepSpace result download failed for ${url}: ${img.status}`);
    return new Uint8Array(await img.arrayBuffer());
  }
  throw new Error(`DeepSpace fal job ${jobId} did not finish within ${POLL_TIMEOUT_MS / 60_000} minutes`);
}
