# CYOA Content Processing Module
# This module handles the processing of raw story content into formatted HTML for display.
# Each processing step is in its own method for clarity and modularity.

import re
from .data_processor import evaluate_condition


def normalize_newlines(raw_content):
    """Convert Windows (\r\n) and old Mac (\r) line endings to Unix-style (\n) line endings."""
    if raw_content is None:
        return ""
    return raw_content.replace('\r\n', '\n').replace('\r', '\n')


def split_into_lines(raw_content):
    """Split content into lines for line-by-line processing."""
    if raw_content is None:
        return []
    return raw_content.split('\n')


def process_enemy_tags(content, notifications=None):
    """Process [enemy:...] and [enemies:...] tags - replace with battle notifications if available, otherwise remove."""
    if content is None:
        return ""
    enemy_pattern = r'\[enem(?:y|ies):\s*[^]]+\]:?'
    
    if notifications:
        # Replace the first enemy tag with battle log, remove others
        battle_log = '\n\n'.join(notifications)
        replacement = f'\n\n<hr class="my-4 border-red-600 border-t-2">\n\n{battle_log}'
        content = re.sub(enemy_pattern, replacement, content, count=1)  # Replace only first
        content = re.sub(enemy_pattern, '', content)  # Remove any remaining
        return content
    else:
        # Remove enemy tags (fallback)
        return re.sub(enemy_pattern, '', content)


def process_conditionals(sections, var_dict, player_save, visited_page, is_preview=False):
    """Process each line for [condition](effect): text patterns."""
    processed_sections = []
    current_paragraph = []
    
    for section in sections:
        section = section.strip()
        if not section:
            if current_paragraph:
                processed_sections.append('\n'.join(current_paragraph))
                current_paragraph = []
            continue
        # Conditional processing logic here
        match = re.match(r'\[([^\]]+)\](?:\(([^)]+)\))?:\s*(.*)', section)
        if match:
            condition = match.group(1)
            effect = match.group(2) if match.lastindex >= 3 else None
            text = match.group(3) if match.lastindex >= 3 else match.group(2)
            # Evaluate condition
            result = evaluate_condition(condition, player_save, var_dict, visited_page.page_vars, is_preview)
            if result:
                if effect:
                    from .data_processor import apply_effect
                    apply_effect(effect, player_save, visited_page)
                current_paragraph.append(text)
        else:
            current_paragraph.append(section)
    
    if current_paragraph:
        processed_sections.append('\n'.join(current_paragraph))
    
    return '\n\n'.join(processed_sections)


def process_dividers(content):
    """Process --- dividers into amber horizontal lines."""
    lines = content.split('\n')
    new_lines = []
    for line in lines:
        stripped = line.strip()
        if stripped == '---':
            new_lines.append('<hr class="mb-4 border-amber-400 border-t-2">')
        else:
            new_lines.append(line)
    return '\n'.join(new_lines)


def process_quotes(content):
    """Process #keyword> formatted quotes."""
    lines = content.split('\n')
    new_lines = []
    i = 0
    while i < len(lines):
        stripped = lines[i].strip()
        if stripped.startswith('#'):
            match = re.match(r'#(\w+)?(?:>|&gt;)\s*(.*)', stripped)
            if match:
                keyword = match.group(1)
                quote_lines = [match.group(2)]
                i += 1
                while i < len(lines):
                    stripped_inner = lines[i].strip()
                    if stripped_inner == '':
                        i += 1
                        continue
                    if not stripped_inner.startswith('#'):
                        break
                    match2 = re.match(r'#(\w+)?(?:>|&gt;)\s*(.*)', stripped_inner)
                    if match2:
                        next_keyword = match2.group(1)
                        if next_keyword == keyword or next_keyword is None:
                            quote_lines.append(match2.group(2))
                            i += 1
                        else:
                            break
                    else:
                        break
                quote_html = ''.join(f'<p>{line}</p>' for line in quote_lines)
                # Remove any empty line immediately before the quote
                if new_lines and new_lines[-1].strip() == '':
                    new_lines.pop()
                cls = get_quote_class(keyword)
                blockquote = f'<blockquote class="{cls}">{quote_html}</blockquote>'
                new_lines.append(blockquote)
                continue
        new_lines.append(lines[i])
        i += 1
    return '\n'.join(new_lines)


def get_quote_class(keyword):
    """Get CSS class for quote keyword."""
    base_classes = 'border-l-4 p-2 italic text-blue-800'
    
    if keyword and keyword in ['info', 'success', 'failure', 'warning', 'positive', 'negative', 'victory']:
        if keyword == 'info':
            color_classes = 'bg-blue-50 border-blue-500 text-blue-800'
        elif keyword == 'success':
            color_classes = 'bg-green-50 border-green-500 text-green-800'
        elif keyword == 'failure':
            color_classes = 'bg-red-50 border-red-500 text-red-800'
        elif keyword == 'warning':
            color_classes = 'bg-orange-50 border-orange-500 text-orange-800'
        elif keyword == 'positive':
            color_classes = 'bg-emerald-50 border-emerald-500 text-emerald-800'
        elif keyword == 'negative':
            color_classes = 'bg-rose-50 border-rose-500 text-rose-800'
        elif keyword == 'victory':
            color_classes = 'bg-yellow-50 border-yellow-500 text-yellow-800'
    else:  # default #> or unrecognized keyword
        color_classes = 'bg-gray-50 border-gray-500 text-gray-800'
    
    # Always use consistent margins
    margin_classes = 'my-[20px] mb-4'
    
    return f'{color_classes} {base_classes} {margin_classes}'


def process_text_formatting(content):
    """Process asterisk-based text formatting: ***small caps***, **italic**, *bold*."""
    # Process ***text*** first (most specific)
    content = re.sub(r'\*\*\*(.*?)\*\*\*', r'<span class="text-sm uppercase">\1</span>', content)
    # Then **text** for italic
    content = re.sub(r'\*\*(.*?)\*\*', r'<em>\1</em>', content)
    # Then *text* for bold
    content = re.sub(r'\*(.*?)\*', r'<strong>\1</strong>', content)
    return content


def process_centering(content):
    """Process {center} centering directives."""
    lines = content.split('\n')
    new_lines = []
    for line in lines:
        stripped = line.strip()
        if stripped.startswith('{center}'):
            content_part = stripped[8:].strip().strip('"')
            new_lines.append(f'<div class="text-center">{content_part}</div>')
        else:
            new_lines.append(line)
    return '\n'.join(new_lines)


def wrap_paragraphs(content):
    """Wrap lines in <p class="indent-8"> tags, with <br> for empty lines."""
    lines = content.split('\n')
    wrapped = []
    for line in lines:
        stripped = line.strip()
        if stripped:
            # Convert any remaining newlines to <br> (though there shouldn't be any)
            line_html = line.replace('\n', '<br>')
            wrapped.append(f'<p class="indent-8">{line_html}</p>')
        else:
            # Empty line - add spacing
            wrapped.append('<br class="mb-3">')
    return '\n'.join(wrapped)


def process_page_content(raw_content, var_dict, player_save, visited_page, defeat=False, notifications=None, is_preview=False):
    """
    Main function to process raw page content.

    Steps:
    1. Normalize newlines
    2. Process enemy tags (replace with battle notifications if available)
    3. Split content into lines for processing
    4. Process each line for conditional content (effects already applied in data_processor)
    5. Process --- dividers into amber horizontal lines
    6. Process formatted quotes (e.g., #success>, #failure>)
    7. Process text formatting (*bold*, **italic**, ***small caps***)
    8. Process centering ({center})
    9. Wrap paragraphs in <p> tags with indentation
    """

    raw_content = normalize_newlines(raw_content)
    raw_content = process_enemy_tags(raw_content, notifications)
    sections = split_into_lines(raw_content)
    content = process_conditionals(sections, var_dict, player_save, visited_page, is_preview)
    content = process_dividers(content)
    content = process_quotes(content)
    content = process_text_formatting(content)
    content = process_centering(content)
    content = wrap_paragraphs(content)
    return content