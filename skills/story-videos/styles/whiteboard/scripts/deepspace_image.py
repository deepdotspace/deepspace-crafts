#!/usr/bin/env python3
"""Generate or edit one image through DeepSpace (fal Nano Banana) and save it into the job. The prompt file must already be
bound by art_direction.py: this only transports it. Needs only a DeepSpace sign-in (`deepspace auth login`), no image keys.

    deepspace_image.py PROMPT_FILE OUTPUT_PNG [--shape portrait|square|landscape] [--ref IMAGE[=NOTE] ...]
                       [--model NAME] [--edit-model NAME] [--resolution 1K|2K|4K] [--attempts 2]

No reference: text-to-image with google/nano-banana-3. With references (a line plate to colour or edit, a character
sheet): google/nano-banana-3/edit, the references sent in order as image 1, image 2... The canvas is set by --shape
(2:3, 1:1 or 3:2), so references need no padding. Costs a few cents per image, billed to the DeepSpace account.
"""
import argparse
import json
import os
import sys
import time
from pathlib import Path

import deepspace

SHAPES = {'portrait': '2:3', 'square': '1:1', 'landscape': '3:2'}
DEFAULT_MODEL = os.environ.get('DEEPSPACE_IMAGE_MODEL', 'google/nano-banana-3')
DEFAULT_EDIT_MODEL = os.environ.get('DEEPSPACE_EDIT_MODEL', 'google/nano-banana-3/edit')
DEFAULT_RESOLUTION = os.environ.get('DEEPSPACE_IMAGE_RESOLUTION', '2K')
HOLD_USD = 2  # fal's per-unit models need a $2 hold; the call is charged the actual cost


def instruction(prompt, notes):
    if not notes:
        return prompt
    return ('Reference image(s), in order: ' + '; '.join(f'image {k + 1} = {note}' for k, note in enumerate(notes))
            + '. Keep the character design (face, hair, glasses, clothing colours, proportions) and the line/colour style '
            'identical to the references.\n\n' + prompt)


def request(prompt, shape, refs, model, edit_model, resolution):
    body = {'prompt': instruction(prompt, [note for _, note in refs]), 'aspect_ratio': SHAPES[shape], 'resolution': resolution,
            'num_images': 1, 'output_format': 'png'}
    if refs:
        body['image_urls'] = [deepspace.data_uri(path) for path, _ in refs]
        return edit_model, body
    return model, body


def run(prompt_file, output, refs=(), shape='square', model=DEFAULT_MODEL, edit_model=DEFAULT_EDIT_MODEL,
        resolution=DEFAULT_RESOLUTION, attempts=2):
    """Generate; refs are (path, note). Returns a result dict; raises RuntimeError when no attempt produced an image."""
    prompt = Path(prompt_file).read_text().strip()
    output = Path(output)
    endpoint, body = request(prompt, shape, list(refs), model or DEFAULT_MODEL, edit_model or DEFAULT_EDIT_MODEL, resolution)
    failures = []
    for attempt in range(attempts):
        started = time.time()
        try:
            data = deepspace.fal(endpoint, body, HOLD_USD)
            url = deepspace.output_of(data)['images'][0]['url']
        except (RuntimeError, KeyError, IndexError) as error:
            failures.append(f'attempt {attempt + 1}: {error}')
            continue
        # A paid image is never generated twice because its download failed: the error names the URL to fetch by hand.
        try:
            deepspace.save(url, output)
        except Exception as error:  # noqa: BLE001
            raise RuntimeError(f'generated but not saved ({error}); download {url} to {output}')
        return {'output': str(output), 'model': endpoint, 'request_id': data.get('request_id'), 'shape': shape, 'refs': len(refs),
                'cost_usd': deepspace.cost_of(data), 'seconds': round(time.time() - started, 1), 'attempt': attempt + 1}
    raise RuntimeError('\n'.join(failures))


def parse_ref(item):
    path, _, note = item.partition('=')
    return Path(path).resolve(), note or 'style and character reference'


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('prompt_file')
    parser.add_argument('output')
    parser.add_argument('--ref', action='append', default=[], help='PATH=NOTE, in the order the prompt names them')
    parser.add_argument('--shape', choices=sorted(SHAPES), default='square')
    parser.add_argument('--model', default=DEFAULT_MODEL, help='text-to-image model; env DEEPSPACE_IMAGE_MODEL')
    parser.add_argument('--edit-model', default=DEFAULT_EDIT_MODEL, help='model used when references are given; env DEEPSPACE_EDIT_MODEL')
    parser.add_argument('--resolution', default=DEFAULT_RESOLUTION, help='1K, 2K or 4K; env DEEPSPACE_IMAGE_RESOLUTION')
    parser.add_argument('--attempts', type=int, default=2)
    args = parser.parse_args(argv)
    try:
        result = run(args.prompt_file, args.output, [parse_ref(item) for item in args.ref], args.shape, args.model, args.edit_model,
                     args.resolution, args.attempts)
    except RuntimeError as error:
        print(error, file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == '__main__':
    sys.exit(main())
