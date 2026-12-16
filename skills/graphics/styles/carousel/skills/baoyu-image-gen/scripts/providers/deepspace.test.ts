import assert from "node:assert/strict";
import test from "node:test";

import { buildInput, resolveAspectRatio, resolveFalModelId, resolveResolution } from "./deepspace.ts";

test("DeepSpace provider picks a fal edit model when reference images are given", () => {
  assert.equal(resolveFalModelId("gemini-nano-banana-3", true), "google/nano-banana-3/edit");
  assert.equal(resolveFalModelId("google/nano-banana-3", false), "google/nano-banana-3");
  assert.equal(resolveFalModelId("openai/gpt-image-2", true), "openai/gpt-image-2/edit");
  assert.equal(resolveFalModelId("google/nano-banana-3/edit", true), "google/nano-banana-3/edit");
});

test("DeepSpace provider maps quality, image size and aspect ratio to fal inputs", () => {
  assert.equal(resolveResolution({ imageSize: null, quality: "normal" }), "1K");
  assert.equal(resolveResolution({ imageSize: null, quality: "2k" }), "2K");
  assert.equal(resolveResolution({ imageSize: "4K", quality: "normal" }), "4K");
  assert.equal(resolveAspectRatio(null), "auto");
  assert.equal(resolveAspectRatio("2.35:1"), "21:9");
  assert.deepEqual(
    buildInput("a cat", { aspectRatio: "3:4", imageSize: null, quality: "2k" }, ["data:image/png;base64,AA=="]),
    {
      prompt: "a cat",
      aspect_ratio: "3:4",
      resolution: "2K",
      num_images: 1,
      output_format: "png",
      image_urls: ["data:image/png;base64,AA=="],
    },
  );
});
