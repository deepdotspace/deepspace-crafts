#!/usr/bin/env python3
"""Make a GLB of separately named parts for an exploded view, through DeepSpace.

  python3 make_parts.py parts.json out/                     # all steps, writes out/parts.glb
  python3 make_parts.py parts.json out/ --stop-after crops  # look at out/sheet.jpg and out/crops/ first

Steps. Each one is skipped when its output exists, and every submitted job id is saved in
out/jobs.json before it is polled, so a re-run resumes a job instead of paying for it again.
  1. sheet   one Nano Banana 3 image with every part laid out in a grid on white (google/nano-banana-3)
  2. crops   each grid cell cropped to its part
  3. meshes  one image-to-3D model per part (fal-ai/trellis)
  4. glb     each part scaled into its box, given its finish (metalness, roughness), placed, and
             written as one GLB: one node per part, named, with label, note, explode, stage and
             shell in the node's extras
             (three.js GLTFLoader copies extras to object.userData, which explode.js reads)

Every paid call runs through `deepspace integrations invoke` (no provider keys); each call's
cost is appended to out/calls.jsonl. Needs the deepspace CLI logged in, Pillow and NumPy.
"""
import argparse, base64, json, math, struct, subprocess, sys, time
from pathlib import Path

import numpy as np
from PIL import Image

SHEET_MODEL = "google/nano-banana-3"
MESH_MODEL = "fal-ai/trellis"
FINAL = {"COMPLETED", "FAILED", "ERROR", "CANCELLED"}


# ---------------------------------------------------------------- DeepSpace calls
def ds(target, body):
    r = subprocess.run(["deepspace", "integrations", "invoke", target, "-f", "-", "--json", "-y"],
                       input=json.dumps(body), capture_output=True, text=True)
    try:
        return json.loads(r.stdout)
    except ValueError:
        return {"ok": False, "error": (r.stdout + r.stderr)[-800:]}


def job(out, key, model, inp, hold, minutes):
    """Submit once (saving the id), then poll until a final status or the time limit."""
    jobs_file = out / "jobs.json"
    jobs = json.loads(jobs_file.read_text()) if jobs_file.exists() else {}
    if key not in jobs:
        for wait in (20, 40, 80, 160, 0):
            r = ds("fal/run-model", {"model_id": model, "input": inp, "maxCostUsd": hold})
            if r.get("ok") and r.get("data", {}).get("jobId"):
                break
            text = json.dumps(r).lower()
            if wait and ("429" in text or "rate limit" in text or "too many" in text):
                print(f"  rate limited, waiting {wait}s", file=sys.stderr); time.sleep(wait); continue
            sys.exit(f"{key}: submit failed, not retrying (it may still be running): {json.dumps(r)[:600]}")
        jobs[key] = r["data"]["jobId"]
        jobs_file.write_text(json.dumps(jobs, indent=1))
    deadline = time.time() + minutes * 60
    while time.time() < deadline:
        time.sleep(6)
        r = ds("fal/get-result", {"request_id": jobs[key]})
        d = r.get("data") or {}
        status = str(d.get("status", "")).upper()
        if status in FINAL:
            for _ in range(5):                                   # the cost settles a few seconds after COMPLETED
                cost = d.get("costUsd", d.get("cost"))
                if cost is not None: break
                time.sleep(4); d = ds("fal/get-result", {"request_id": jobs[key]}).get("data") or d
            with open(out / "calls.jsonl", "a") as f:
                f.write(json.dumps({"step": key, "model": model, "request_id": jobs[key], "status": status, "cost_usd": cost}) + "\n")
            if status != "COMPLETED":
                sys.exit(f"{key}: {status} {json.dumps(d)[:600]}")
            return d.get("output") or d.get("result") or d
    sys.exit(f"{key}: still running after {minutes} min (request_id {jobs[key]}); re-run later to pick it up")


def fetch(url, path):
    subprocess.run(["curl", "-sSfL", "-o", str(path), url], check=True)


# ---------------------------------------------------------------- 1. sheet, 2. crops
def sheet_prompt(spec, cols, rows):
    lines = []
    for i, p in enumerate(spec["parts"]):
        lines.append(f"Row {i // cols + 1}, column {i % cols + 1}: {p['name'].lower()}, {p['look']}.")
    return (f"Parts sheet of {spec['product']}, taken apart. {len(spec['parts'])} separate parts laid out in a "
            f"neat grid of {cols} columns and {rows} rows on a plain pure white background. Each part is centred "
            f"in its own cell with wide empty space around it; no part touches or overlaps another. "
            f"{spec.get('style', '')} Every part is shown whole, upright, in a three-quarter view from slightly "
            f"above, as a clean studio product photo with soft even light. No text, no labels, no numbers, no "
            f"logos, no shadows on the background. " + " ".join(lines))


def crop_cells(sheet, n, cols, rows, folder):
    img = Image.open(sheet).convert("RGB")
    W, H = img.size
    folder.mkdir(exist_ok=True)
    for i in range(n):
        c, r = i % cols, i // cols
        cell = img.crop((c * W // cols, r * H // rows, (c + 1) * W // cols, (r + 1) * H // rows))
        a = np.asarray(cell).astype(int)
        ink = (255 * 3 - a.sum(axis=2)) > 60                 # anything clearly darker than white
        ys, xs = np.nonzero(ink)
        if len(xs) == 0:
            sys.exit(f"cell {i + 1} is empty: check {sheet}")
        x0, x1, y0, y1 = xs.min(), xs.max(), ys.min(), ys.max()
        side = int(max(x1 - x0, y1 - y0) * 1.15)
        sq = Image.new("RGB", (side, side), "white")
        sq.paste(cell.crop((x0, y0, x1 + 1, y1 + 1)), ((side - (x1 - x0)) // 2, (side - (y1 - y0)) // 2))
        sq.resize((768, 768), Image.LANCZOS).save(folder / f"{i + 1}.png")


def data_url(path):
    return "data:image/png;base64," + base64.b64encode(path.read_bytes()).decode()


# ---------------------------------------------------------------- 4. one GLB, a named node per part
def read_glb(path):
    b = path.read_bytes()
    _, _, length = struct.unpack_from("<III", b, 0)
    jlen, _ = struct.unpack_from("<II", b, 12)
    gltf = json.loads(b[20:20 + jlen])
    rest = 20 + jlen
    binary = b[rest + 8:rest + 8 + struct.unpack_from("<I", b, rest)[0]] if rest < length else b""
    return gltf, binary


def node_matrix(n):
    if "matrix" in n:
        return np.array(n["matrix"], float).reshape(4, 4).T
    x, y, z, w = n.get("rotation", [0, 0, 0, 1])
    R = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                  [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                  [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])
    M = np.eye(4)
    M[:3, :3] = R * np.array(n.get("scale", [1, 1, 1]))
    M[:3, 3] = n.get("translation", [0, 0, 0])
    return M


def bounds(gltf, roots, M0):
    pts = []
    def walk(i, M):
        n = gltf["nodes"][i]
        M = M @ node_matrix(n)
        if "mesh" in n:
            for prim in gltf["meshes"][n["mesh"]]["primitives"]:
                acc = gltf["accessors"][prim["attributes"]["POSITION"]]
                lo, hi = acc["min"], acc["max"]
                for c in range(8):
                    p = [hi[k] if c >> k & 1 else lo[k] for k in range(3)]
                    pts.append((M @ np.array(p + [1.0]))[:3])
        for ch in n.get("children", []):
            walk(ch, M)
    for i in roots:
        walk(i, M0)
    pts = np.array(pts)
    return pts.min(axis=0), pts.max(axis=0)


def euler_quat(deg):
    x, y, z = (math.radians(a) / 2 for a in deg)              # XYZ order, as three.js Euler
    cx, sx, cy, sy, cz, sz = math.cos(x), math.sin(x), math.cos(y), math.sin(y), math.cos(z), math.sin(z)
    return [sx * cy * cz + cx * sy * sz, cx * sy * cz - sx * cy * sz, cx * cy * sz + sx * sy * cz, cx * cy * cz - sx * sy * sz]


TEX_KEYS = ("baseColorTexture", "metallicRoughnessTexture", "normalTexture", "occlusionTexture", "emissiveTexture")


def merge(parts, files, path):
    out = {"asset": {"version": "2.0", "generator": "exploded-view make_parts.py"}, "scene": 0, "scenes": [{"nodes": []}],
           "nodes": [], "meshes": [], "accessors": [], "bufferViews": [], "buffers": [], "materials": [],
           "textures": [], "images": [], "samplers": []}
    used, binary, placed = set(), bytearray(), {}
    for part, f in zip(parts, files):
        g, b = read_glb(f)
        base = {k: len(out[k]) for k in ("nodes", "meshes", "accessors", "bufferViews", "materials", "textures", "images", "samplers")}
        off = len(binary)
        binary += b + b"\0" * (-len(b) % 4)
        for bv in g.get("bufferViews", []):
            out["bufferViews"].append({**bv, "buffer": 0, "byteOffset": bv.get("byteOffset", 0) + off})
        for a in g.get("accessors", []):
            out["accessors"].append({**a, "bufferView": a["bufferView"] + base["bufferViews"]} if "bufferView" in a else a)
        for im in g.get("images", []):
            out["images"].append({**im, "bufferView": im["bufferView"] + base["bufferViews"]} if "bufferView" in im else im)
        out["samplers"] += g.get("samplers", [])
        for t in g.get("textures", []):
            t = dict(t)
            if "source" in t: t["source"] += base["images"]
            if "sampler" in t: t["sampler"] += base["samplers"]
            out["textures"].append(t)
        for m in g.get("materials", []):
            m = json.loads(json.dumps(m))
            # image-to-3D models bake only colour; glTF then defaults to fully metallic, so set the finish here
            pbr = m.setdefault("pbrMetallicRoughness", {})
            pbr["metallicFactor"], pbr["roughnessFactor"] = part.get("metalness", 0.0), part.get("roughness", 0.6)
            for holder in (m, m.get("pbrMetallicRoughness", {})):
                for k in TEX_KEYS:
                    if k in holder: holder[k]["index"] += base["textures"]
            out["materials"].append(m)
        for mesh in g.get("meshes", []):
            mesh = json.loads(json.dumps(mesh))
            for prim in mesh["primitives"]:
                prim["attributes"] = {k: v + base["accessors"] for k, v in prim["attributes"].items()}
                if "indices" in prim: prim["indices"] += base["accessors"]
                if "material" in prim: prim["material"] += base["materials"]
                for t in prim.get("targets", []):
                    for k in t: t[k] += base["accessors"]
            out["meshes"].append(mesh)
        for n in g.get("nodes", []):
            n = dict(n)
            if "mesh" in n: n["mesh"] += base["meshes"]
            if "children" in n: n["children"] = [c + base["nodes"] for c in n["children"]]
            out["nodes"].append(n)
        used.update(g.get("extensionsUsed", []))
        roots = [i + base["nodes"] for i in g["scenes"][g.get("scene", 0)]["nodes"]]
        # scale the part to fit its box, then centre it on `at`
        q = euler_quat(part.get("rotate", [0, 0, 0]))
        R = node_matrix({"rotation": q})
        lo, hi = bounds(out, roots, R)
        size = hi - lo
        s = min(t / max(v, 1e-9) for t, v in zip(part["box"], size) if t)
        t = np.array(part["at"], float) - (lo + hi) / 2 * s
        placed[part["name"]] = {"min": np.round(lo * s + t, 4).tolist(), "max": np.round(hi * s + t, 4).tolist()}
        out["nodes"].append({
            "name": part["name"], "children": roots, "rotation": q, "scale": [s, s, s],
            "translation": t.tolist(),
            "extras": {k: part[k] for k in ("note", "explode", "stage", "shell", "anchor") if k in part} | {"label": part.get("label", part["name"])},
        })
        out["scenes"][0]["nodes"].append(len(out["nodes"]) - 1)
    out["buffers"] = [{"byteLength": len(binary)}]
    if used: out["extensionsUsed"] = sorted(used)
    for k in ("textures", "images", "samplers", "materials"):
        if not out[k]: del out[k]
    j = json.dumps(out, separators=(",", ":")).encode()
    j += b" " * (-len(j) % 4)
    total = 12 + 8 + len(j) + 8 + len(binary)
    path.write_bytes(struct.pack("<III", 0x46546C67, 2, total) + struct.pack("<II", len(j), 0x4E4F534A) + j
                     + struct.pack("<II", len(binary), 0x004E4942) + bytes(binary))
    return placed


# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("spec"); ap.add_argument("out")
    ap.add_argument("--stop-after", choices=["sheet", "crops", "meshes"])
    a = ap.parse_args()
    spec = json.loads(Path(a.spec).read_text())
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    parts = spec["parts"]
    cols = spec.get("columns", 3); rows = math.ceil(len(parts) / cols)

    sheet = out / "sheet.jpg"
    if not sheet.exists():
        print("1. parts sheet", file=sys.stderr)
        ratio = f"{cols}:{rows}" if f"{cols}:{rows}" in ("1:1", "3:2", "4:3", "4:1", "2:3", "3:4", "1:4") else "auto"
        o = job(out, "sheet", SHEET_MODEL, {"prompt": sheet_prompt(spec, cols, rows), "aspect_ratio": ratio,
                                             "resolution": "2K", "output_format": "jpeg", "num_images": 1}, 3, 5)
        fetch(o["images"][0]["url"], sheet)
    if a.stop_after == "sheet": return

    crops = out / "crops"
    if not (crops / f"{len(parts)}.png").exists():
        print("2. crops", file=sys.stderr)
        crop_cells(sheet, len(parts), cols, rows, crops)
    if a.stop_after == "crops": return

    meshes = out / "meshes"; meshes.mkdir(exist_ok=True)
    files = []
    for i, p in enumerate(parts, 1):
        f = meshes / f"{i}.glb"
        if not f.exists():
            print(f"3. mesh {i}/{len(parts)}: {p['name']}", file=sys.stderr)
            o = job(out, f"mesh-{i}", MESH_MODEL, {"image_url": data_url(crops / f"{i}.png"), "texture_size": 1024}, 0.5, 10)
            fetch(o["model_mesh"]["url"], f)
        files.append(f)
    if a.stop_after == "meshes": return

    placed = merge(parts, files, out / "parts.glb")
    spent = [json.loads(l).get("cost_usd") for l in (out / "calls.jsonl").read_text().splitlines()] if (out / "calls.jsonl").exists() else []
    # the assembled bounds of every part, in metres: check that neighbours touch and nothing floats
    print(json.dumps({"glb": str(out / "parts.glb"), "placed": placed,
                      "cost_usd": round(sum(c for c in spent if isinstance(c, (int, float))), 4)}))


if __name__ == "__main__":
    main()
