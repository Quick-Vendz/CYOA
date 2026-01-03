import io, sys, re

# Cleans the story file so that:
# - Page headings like [1] remain as '[n]'
# - Leading indentation is removed from all lines
# - All internal blank lines inside a page are removed
# - Exactly one blank line is left between pages

p = r"c:\\Users\\OEM\\Desktop\\CYOA\\__stories\\carnival_of_horrors.txt"

def normalize_pages(path):
    with io.open(path, 'r', encoding='utf-8') as f:
        raw_lines = f.readlines()

    pages = []
    current = None
    header_re = re.compile(r"\s*\[\s*(\d+)\s*\]\s*$")

    for ln in raw_lines:
        m = header_re.match(ln)
        if m:
            # start new page
            if current is not None:
                pages.append(current)
            current = {'num': m.group(1), 'body': []}
            continue
        # If file contains stray text before first header, skip leading blank lines
        if current is None:
            # create a dummy page 0 to preserve any preamble (rare)
            current = {'num': None, 'body': []}
        current['body'].append(ln)

    if current is not None:
        pages.append(current)

    out_parts = []
    for p in pages:
        if p['num'] is not None:
            out_parts.append(f'[{p["num"]}]')
        # process body: strip leading whitespace and drop empty lines
        cleaned_lines = []
        for line in p['body']:
            s = line.rstrip('\r\n')
            s = s.lstrip()
            if s == '':
                continue
            cleaned_lines.append(s)
        if cleaned_lines:
            out_parts.extend(cleaned_lines)
        # join each page with a single blank line (will be added below between pages)

    # Create final text with exactly one blank line between pages
    final_lines = []
    # We built out_parts as a flat list: header or content lines in sequence per page
    # Now we need to emit them grouping by header detection
    i = 0
    n = len(out_parts)
    while i < n:
        # Emit header line (starts with [)
        line = out_parts[i]
        final_lines.append(line)
        i += 1
        # Emit content until next header or end
        while i < n and not re.match(r"^\[\d+\]$", out_parts[i]):
            final_lines.append(out_parts[i])
            i += 1
        # Add exactly one blank line between pages (but not after last page)
        if i < n:
            final_lines.append('')

    with io.open(path, 'w', encoding='utf-8', newline='\n') as f:
        f.write('\n'.join(final_lines) + '\n')

if __name__ == '__main__':
    normalize_pages(p)
    print('Cleaned', p)
