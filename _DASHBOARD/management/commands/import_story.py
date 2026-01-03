from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
import re
from pathlib import Path

from _DASHBOARD.models import Story, Page, Option


class Command(BaseCommand):
    help = 'Import a story text file into the DB as Story -> Pages -> Options'

    def add_arguments(self, parser):
        # accept either a positional filepath or --filepath
        parser.add_argument('filepath', nargs='?', help='Path to story file', default='__stories/journey_under_the_sea')
        parser.add_argument('--filepath', dest='filepath_opt', help='Path to story file (alternative)')
        parser.add_argument('--title', help='Story title to use. Defaults to filename base')
        parser.add_argument('--force', action='store_true', help='If set, overwrite existing story with same title')

    def handle(self, *args, **options):
        # prefer explicit --filepath if provided
        fp_arg = options.get('filepath_opt') or options.get('filepath')
        fp = Path(fp_arg)
        if not fp.exists():
            raise CommandError(f'Story file not found: {fp}')

        text = fp.read_text(encoding='utf-8')

        # parse [number] sections
        sections = {}
        current = None
        buf = []
        for line in text.splitlines():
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
            raise CommandError('No numbered pages found in the story file')

        story_title = options.get('title') or fp.stem.replace('_', ' ').title()

        with transaction.atomic():
            existing = Story.objects.filter(title__iexact=story_title)
            if existing.exists():
                if options.get('force'):
                    self.stdout.write(self.style.WARNING(f'--force: deleting existing story "{story_title}"'))
                    existing.delete()
                else:
                    raise CommandError(f'Story "{story_title}" already exists. Use --force to overwrite.')

            story = Story.objects.create(title=story_title)

            pages = {}
            # create Page objects
            for num, raw in sections.items():
                lines = [ln.lstrip() for ln in raw.splitlines()]
                # content: join non-option, non-empty lines with a blank line between each line
                content_lines = [ln for ln in lines if not ln.strip().startswith('>') and ln.strip()]
                content = '\n\n'.join(content_lines)
                page = Page.objects.create(story=story, title=str(num), content=content)
                pages[num] = {'page': page, 'lines': lines}

            # create Option objects
            option_re_turn = re.compile(r'^(.*)\b[Tt]urn to page\s+(\d+)\.?', re.IGNORECASE)
            for num, info in pages.items():
                page_obj = info['page']
                sort_order = 0
                for ln in info['lines']:
                    if not ln.strip().startswith('>'):
                        continue
                    opt = ln.strip().lstrip('>').strip()
                    m = option_re_turn.search(opt)
                    if m:
                        text = m.group(1).strip(' ,.')
                        target = m.group(2)
                    else:
                        # fallback: try to extract last number
                        m2 = re.search(r'(.*?)(\d+)\.?$', opt)
                        if m2:
                            text = m2.group(1).strip(' ,.')
                            target = m2.group(2)
                        else:
                            text = opt
                            target = None

                    next_page = pages.get(target, {}).get('page') if target else None
                    # create option with full text (excluding the trailing 'turn to page' clause)
                    Option.objects.create(page=page_obj, sort_order=sort_order, text=text, next_page=next_page)
                    sort_order += 1

        self.stdout.write(self.style.SUCCESS(f'Imported "{story_title}" with {len(pages)} pages'))

