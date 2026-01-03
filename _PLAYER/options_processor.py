# CYOA Options Processing Module
# This module handles the processing of options for display: conditionals, formatting.
# Effects are already applied in data_processor.

import re
from .data_processor import evaluate_condition


def process_options(choices, var_dict, player_save, visited_page, is_preview=False):
    """Process options based on player variables and return displayable options."""
    processed_options = []
    for choice in choices:
        text = choice.text.strip()
        # Process conditionals: [!var]: text or [var]: text
        match = re.match(r'\[([^\]]+)\](?:\(([^)]+)\))?:\s*(.*)', text)
        if match:
            condition = match.group(1)
            effect = match.group(2) if match.lastindex >= 3 else None
            txt = match.group(3) if match.lastindex >= 3 else match.group(2)
            if evaluate_condition(condition, player_save, var_dict, visited_page.page_vars, is_preview):
                # Process pipe/caret separators for formatting
                if "|" in txt:
                    left, right = txt.split("|", 1)
                    txt = f'<span>{left.strip()}</span><span class="pr-2">{right.strip()}</span>'
                elif "^" in txt:
                    left, right = txt.split("^", 1)
                    txt = f'<span>{left.strip()}</span><span class="pr-2 text-sm">{right.strip()}</span>'
                else:
                    txt = f'<span>{txt}</span>'
                
                processed_options.append({
                    'id': choice.id,
                    'text': txt,
                    'original_text': text,
                    'choice_id': choice.id,
                    'next_page': choice.next_page.id,
                    'effects': choice.effects or [],
                    'is_debug': '[global.debug]:' in choice.text
                })
        else:
            # Process pipe/caret separators for formatting
            if "|" in text:
                left, right = text.split("|", 1)
                text = f'<span>{left.strip()}</span><span class="pr-2">{right.strip()}</span>'
            elif "^" in text:
                left, right = text.split("^", 1)
                text = f'<span>{left.strip()}</span><span class="pr-2 text-sm">{right.strip()}</span>'
            else:
                text = f'<span>{text}</span>'
            
            processed_options.append({
                'id': choice.id,
                'text': text,
                'original_text': text,
                'choice_id': choice.id,
                'next_page': choice.next_page.id,
                'effects': choice.effects or [],
                'is_debug': '[global.debug]:' in choice.text
            })
    return processed_options
