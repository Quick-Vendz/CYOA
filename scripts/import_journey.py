#!/usr/bin/env python3
"""Standalone importer for __stories/journey_under_the_sea

This script NEVER deletes or modifies other stories. It will create a new
Story titled from the filename ("Journey Under The Sea") and will abort if a
story with that title already exists unless --force is passed.
"""
import sys
from pathlib import Path
import argparse

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--filepath', default='__stories/journey_under_the_sea', help='Path to story file')
    parser.add_argument('--force', action='store_true', help='Overwrite existing story with same title')
    args = parser.parse_args()

    fp = Path(args.filepath)
    if not fp.exists():
        print('Story file not found:', fp)
        return 2

    # set up django (ensure project root is on sys.path)
    import os
    from pathlib import Path as _P
    proj_root = str(_P(__file__).resolve().parents[1])
    if proj_root not in sys.path:
        sys.path.insert(0, proj_root)
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', '_CORE.settings')
    import django
    django.setup()

    from _DASHBOARD.models import Story, Page, Option

    text = fp.read_text(encoding='utf-8')

    # parse numbered sections
    sections = {}
    current = None
    buf = []
    for line in text.splitlines():
        import re
        m = re.match(r'^\s*\[(\d+)\]\s*$', line)
        if m:
            if current is not None:
                sections[current] = '\n'.join(buf).strip()
            current = m.group(1)
            buf = []
        else:
            if current is not None:
                buf.append(line.rstrip())
    if current is not None:
        sections[current] = '\n'.join(buf).strip()

    if not sections:
        print('No numbered pages found in file')
        return 3

    title = fp.stem.replace('_', ' ').title()
    exists = Story.objects.filter(title__iexact=title).exists()
    if exists and not args.force:
        print(f'Story "{title}" already exists. Use --force to overwrite. Aborting.')
        return 4

    if exists and args.force:
        print(f'--force: not deleting existing stories. Creating a new story with a unique title.')
        # append timestamp to title to avoid collision
        import time
        title = f"{title} ({int(time.time())})"

    story = Story.objects.create(title=title)

    pages_map = {}
    for num, raw in sections.items():
        lines = [ln.lstrip() for ln in raw.splitlines()]
        content_lines = [ln for ln in lines if not ln.strip().startswith('>') and ln.strip()]
        content = '\n\n'.join(content_lines)
        p = Page.objects.create(story=story, title=str(num), content=content)
        pages_map[num] = {'page': p, 'lines': lines}

    import re
    opt_re = re.compile(r'^(.*)\b[Tt]urn to page\s+(\d+)\.?', re.IGNORECASE)
    for num, info in pages_map.items():
        sort_order = 0
        for ln in info['lines']:
            if not ln.strip().startswith('>'):
                continue
            opt = ln.strip().lstrip('>').strip()
            m = opt_re.search(opt)
            if m:
                text = m.group(1).strip(' ,.')
                target = m.group(2)
            else:
                m2 = re.search(r'(.*?)(\d+)\.?$', opt)
                if m2:
                    text = m2.group(1).strip(' ,.')
                    target = m2.group(2)
                else:
                    text = opt
                    target = None

            next_page = pages_map.get(target, {}).get('page') if target else None
            Option.objects.create(page=info['page'], sort_order=sort_order, text=text, next_page=next_page)
            sort_order += 1

    page_count = Page.objects.filter(story=story).count()
    option_count = Option.objects.filter(page__story=story).count()
    print(f'Imported story "{story.title}" with {page_count} pages and {option_count} options')
    return 0

if __name__ == '__main__':
    sys.exit(main())
