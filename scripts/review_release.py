"""Check static content, map inventory, channel configuration and image metadata."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from check_policy import ZERO, optional_text, unique, validate

ROOT = Path(__file__).resolve().parents[1]


def review_images(unity):
    # Scan disposable copies. Changing the published originals would invalidate ZIPs and hashes.
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)
        for name in ('Assets', 'Content', 'Scripts'):
            (base / name).mkdir()
        for script in ('remove_c2pa.sh', 'image_tags.config'):
            shutil.copyfile(unity / 'Scripts' / script, base / 'Scripts' / script)
        # Previous immutable URLs stay archived. Verify all files used by the current manifests.
        paths = set((ROOT / 'website').rglob('*'))
        for manifest in (ROOT / 'manifests').glob('*.json'):
            for item in json.loads(manifest.read_text()).get('items', []):
                paths.add(ROOT / item['path'])
        for path in sorted(paths):
            if path.suffix.lower() in {'.png','.jpg','.jpeg','.tga','.svg','.tiff','.tif','.webp'}:
                target = base / 'Content' / path.resolve().relative_to(ROOT)
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(path, target)
        subprocess.run(['bash','Scripts/remove_c2pa.sh','--app'], cwd=base, check=True)
        changed = list((base / '.local-backup').glob('*/originals/Content/**/*'))
        if changed:
            raise SystemExit('Review flagged images in Unity and rebuild affected bundles before publication.')


def check_channel(config, channel):
    # Use the same v1 rules as check.py for features, disabled levels and update prompts.
    if not isinstance(config, dict) or type(config.get('schemaVersion')) is not int:
        raise ValueError('Expected an explicit schemaVersion for release')
    validate(config)
    for platform, release in config.get('update', {}).items():
        url = optional_text(release.get('url'))
        if channel == 'develop':
            thresholds = ('minimum', 'recommended', 'latest')
            if url or any(optional_text(release.get(key), ZERO) != ZERO for key in thresholds):
                raise ValueError(f'Disable live updates in develop for {platform}')
        elif '/develop/' in url or 'gstars.test' in url:
            raise ValueError(f'Test URL on main for {platform}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('channel', choices=['develop','main'])
    parser.add_argument('--unity', type=Path, default=ROOT.parent/'InfiniteSky')
    args = parser.parse_args()
    branch = subprocess.check_output(['git','branch','--show-current'], cwd=ROOT, text=True).strip()
    if branch != args.channel:
        raise SystemExit(f'Expected {args.channel}, got {branch}')
    try:
        config = json.loads((ROOT/'game/v1/app.json').read_text(), object_pairs_hook=unique)
        check_channel(config, args.channel)
    except (ValueError, TypeError, AttributeError) as error:
        raise SystemExit(f'Invalid game/v1/app.json for {args.channel}: {error}') from error
    for command in (['check.py'], ['sync_maps.py','--check']):
        subprocess.run([sys.executable, 'scripts/'+command[0], *command[1:]], cwd=ROOT, check=True)
    review_images(args.unity.resolve())


if __name__ == '__main__':
    main()
