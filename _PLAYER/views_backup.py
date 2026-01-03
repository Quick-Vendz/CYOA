from django.shortcuts import render, redirect, get_object_or_404
from django.http import JsonResponse
from _DASHBOARD.models import Story, Page, Option
from .models import PlayerSave, VisitedPage, PlayerStat, PlayerItem
import random
import re

"""
CYOA Player System Documentation
================================

This module handles the player-side game logic for the Choose Your Own Adventure system.

VARIABLE SYSTEM:
----------------

Page Variables:
- Stored per page visit, reset when page is revisited
- Set via effects: variable_name or variable_name = value
- Toggled via effects: ?variable_name (true ↔ false)
- Accessed in conditions: [variable_name] or [!variable_name]
- Accessed in placeholders: <variable_name>

Global Variables:
- Stored per story, persist across all pages
- Set via effects: global.variable_name or global.variable_name = value
- Toggled via effects: ?global.variable_name (true ↔ false)
- Accessed in conditions: [global.variable_name] or [!global.variable_name]
- Accessed in placeholders: <global.variable_name>

AVAILABLE FUNCTIONS (usable in effects and expressions):
---------------------------------------------------------

Core Functions:
- roll(sides, var_name=None): Rolls a die with given sides, optionally stores result in page var
  Example: roll(6) - returns 1-6, roll(12, damage) - stores result in page_vars["damage"]

- toss(num_coins=None, var_name=None): Tosses coins, returns "heads"/"tails" for toss() or numbers for toss(num_coins)
  Example: toss() - returns "heads" or "tails", toss(3) - returns 0-3 (heads count), toss(2, luck_test) - stores result in page_vars["luck_test"]

- check(stat_value, target): Performs a stat check, sets success/failure/check/roll page vars
  Example: check(stat.luck, 12) - compares luck against 1-12 roll

- stat(name, min_val, max_val): Gets or creates a player stat, returns current value
  Example: stat("strength", 1, 20) - ensures stat exists, returns current value

- get_stat(name, attr="current"): Gets stat value (current/max/min)
  Example: get_stat("luck") - returns current luck, get_stat("skill", "max") - returns max skill

CONTENT PROCESSING SYNTAX:
--------------------------

Conditional Content:
- [condition]: text - Shows text only if condition is true
- [condition](effect): text - Shows text and applies effect if condition true
- [!condition]: text - Shows text only if condition is false
- Comparisons: [var>5], [var<=10], [var=0] - Numeric comparisons
- Multiple conditions: [cond1,cond2]: text - All must be true
  Examples: [success]: You succeed!, [damage=0](stat.luck+1): #positive> **Luck +1**
  Global vars: [global.has_key]: You have the key!, [!global.defeated]: Enemy appears

Formatted Quotes:
- #info> text - Blue info box
- #success> text - Green success box  
- #failure> text - Red failure box
- #warning> text - Orange warning box
- #positive> text - Emerald positive box
- #negative> text - Rose negative box
- #> text - Default gray box

Text Formatting:
- **text** - Bold text
- *text* - Italic text
- {center} - Center the entire paragraph (place at start of paragraph)

Placeholders:
- <stat.name> - Inserts stat value (e.g., <stat.luck>)
- <player.stat> - Same as above
- <var_name> - Inserts page/global variable value
- <global.var_name> - Inserts global variable value

OPTION PROCESSING SYNTAX:
-------------------------

Conditional Options:
- [condition]: Option Text - Shows option only if condition true
- [condition](effect): Option Text - Shows option and applies effect if condition true
- [!condition]: Option Text - Shows option only if condition false
- Comparisons: [var>5], [var<=10], [var=0] - Numeric comparisons
  Examples: [success]: Continue, [damage=0](stat.luck+1): Retreat safely
  Global vars: [global.has_key]: Use key, [!global.defeated]: Fight enemy

PAGE EFFECTS:
-------------

Page effects run when a page is first visited. Examples:
- check(stat.luck, 12) - Automatic luck check on page load
- roll(6, damage) - Roll and store damage
- toss(3, coin_flip) - Toss coins and store heads count
- stat("health", 0, 100) - Ensure health stat exists
- global.has_sword = true - Set global variable
- reveal = true - Set page variable
- ?global.debug - Toggle global variable between true/false
- ?reveal - Toggle page variable between true/false

OPTION EFFECTS:
---------------

Option effects run when an option is chosen. Same syntax as page effects.
Examples:
- check(stat.skill, 10) - Skill check when option chosen
- roll(20, attack) - Attack roll
- toss(2, luck_toss) - Toss coins for luck test
- global.defeated = true - Set global variable
- -global.has_sword - Remove global variable (set to false)
- ?global.hazrukiel - Toggle global variable
"""

def story_detail(request, story_id):
    story = get_object_or_404(Story, id=story_id)
    player_save = PlayerSave.objects.filter(user=request.user, story=story).first()
    last_page = VisitedPage.objects.filter(player_save=player_save).order_by('-visited_at').first() if player_save else None

    context = {
        'story': story,
        'player_save': player_save,
        'last_page': last_page,
    }
    return render(request, '_PLAYER/initial-templates/story_detail.html', context)


def process_page_content(raw_content, player_vars, player_save, visited_page, defeat=False):
    """Process raw content based on player variables."""
    
    if not raw_content:
        raw_content = ""
    
    # Normalize newlines
    raw_content = raw_content.replace('\r\n', '\n').replace('\r', '\n')
    
    # Parse enemy tags: [enemy: name(skill,stamina)]:
    enemy_pattern = r'\[enemy:\s*([^(\]]+)\s*\(\s*(\d+)\s*,\s*(\d+)\s*\)\]:?'
    enemies = []
    for match in re.finditer(enemy_pattern, raw_content):
        name = match.group(1).strip()
        skill = int(match.group(2))
        stamina = int(match.group(3))
        enemy = {
            'name': name,
            'skill': skill,
            'stamina': stamina,
            'current_stamina': stamina  # assuming starts with full stamina
        }
        enemies.append(enemy)
    
    # Add index to enemies for uniqueness
    for i, enemy in enumerate(enemies):
        enemy['index'] = i + 1
    
    # Add enemies to visited_page
    if not visited_page.page_vars.get('enemies_added'):
        if enemies:
            current_enemies = visited_page.enemies or []
            current_enemies.extend(enemies)
            visited_page.enemies = current_enemies
            visited_page.page_vars['enemies_added'] = True
            visited_page.save()
    
    # Remove enemy tags from content
    raw_content = re.sub(enemy_pattern, '', raw_content)
    
    # Split into lines
    sections = raw_content.split('\n')
    processed_sections = []
    current_paragraph = []
    
    def process_conditional(condition, text, page_vars):
        parts = [p.strip() for p in condition.split(',')]
        for part in parts:
            negate = False
            if part.startswith('!'):
                negate = True
                part = part[1:]
            
            # Determine operator
            if '>=' in part:
                op = '>='
            elif '>' in part:
                op = '>'
            elif '<=' in part:
                op = '<='
            elif '<' in part:
                op = '<'
            elif '=' in part:
                op = '='
            else:
                op = None  # presence check
            
            if op:
                var, val = part.split(op, 1)
                var = var.strip()
                val = val.strip()
                
                # Check for global.variable syntax
                if '.' in var:
                    namespace, var_name = var.split('.', 1)
                    if namespace == 'global':
                        # Check global vars - remove 'global.' prefix for lookup
                        actual_var = var_name
                        value = page_vars.get(actual_var, None)
                    else:
                        # For now, treat other dotted vars as page vars
                        value = page_vars.get(var, None)
                else:
                    # Regular page var
                    value = page_vars.get(var, None)
                
                if value is None:
                    is_true = False
                else:
                    try:
                        num_value = float(value)
                        num_val = float(val)
                        if op == '=':
                            is_true = num_value == num_val
                        elif op == '>':
                            is_true = num_value > num_val
                        elif op == '<':
                            is_true = num_value < num_val
                        elif op == '>=':
                            is_true = num_value >= num_val
                        elif op == '<=':
                            is_true = num_value <= num_val
                    except (ValueError, TypeError):
                        if op == '=':
                            is_true = str(value) == val
                        else:
                            is_true = False  # comparisons only for numbers
            else:
                # Presence check
                var = part
                
                # Check for global.variable syntax
                if '.' in var:
                    namespace, var_name = var.split('.', 1)
                    if namespace == 'global':
                        # Check global vars - remove 'global.' prefix for lookup
                        actual_var = var_name
                        value = page_vars.get(actual_var, False)
                    else:
                        # For now, treat other dotted vars as page vars
                        value = page_vars.get(var, False)
                else:
                    # Regular page var
                    value = page_vars.get(var, False)
                
                is_true = bool(value)
            
            if negate:
                is_true = not is_true
            
            if not is_true:
                return ""
        return text
    
    for section in sections:
        section = section.strip()
        if not section:
            if current_paragraph:
                processed_sections.append('\n'.join(current_paragraph))
                current_paragraph = []
            continue
        match = re.match(r'\[([^\]]+)\](?:\(([^)]+)\))?:\s*(.*)', section)
        if match:
            condition = match.group(1)
            if match.lastindex >= 3:
                effect = match.group(2)
                text = match.group(3)
            else:
                effect = None
                text = match.group(2)
            result = process_conditional(condition, text, player_vars)
            if result and effect:
                # Apply simple effect
                if effect.startswith('stat.'):
                    match_eff = re.match(r'stat\.(\w+)([+-]\d+(?:\.\d+)?)', effect)
                    if match_eff:
                        slug = match_eff.group(1)
                        val = float(match_eff.group(2))
                        try:
                            stat = PlayerStat.objects.get(player_save=player_save, slug=slug)
                            stat.current_value += val
                            stat.save()
                        except (ValueError, TypeError, PlayerStat.DoesNotExist):
                            pass
            if result:
                current_paragraph.append(result)
        else:
            current_paragraph.append(section)
    if current_paragraph:
        processed_sections.append('\n'.join(current_paragraph))
    
    processed_content = '\n\n'.join(processed_sections)
    
    # Process quotes: #keyword> text
    def format_quote(keyword, text):
        if keyword and keyword in ['info', 'success', 'failure', 'warning', 'positive', 'negative', 'victory']:
            if keyword == 'info':
                cls = 'bg-blue-50 border-l-4 border-blue-500 p-2 italic text-blue-800 my-[20px] mb-4'
            elif keyword == 'success':
                cls = 'bg-green-50 border-l-4 border-green-500 p-2 italic text-green-800 my-[20px] mb-4'
            elif keyword == 'failure':
                cls = 'bg-red-50 border-l-4 border-red-500 p-2 italic text-red-800 my-[20px] mb-4'
            elif keyword == 'warning':
                cls = 'bg-orange-50 border-l-4 border-orange-500 p-2 italic text-orange-800 my-[20px] mb-4'
            elif keyword == 'positive':
                cls = 'bg-emerald-50 border-l-4 border-emerald-500 p-2 italic text-emerald-800 my-[20px] mb-4'
            elif keyword == 'negative':
                cls = 'bg-rose-50 border-l-4 border-rose-500 p-2 italic text-rose-800 my-[20px] mb-4'
            elif keyword == 'victory':
                cls = 'bg-yellow-50 border-l-4 border-yellow-500 p-2 italic text-yellow-800 my-[20px] mb-4'
        else:  # default #> or unrecognized keyword
            cls = 'bg-gray-50 border-l-4 border-gray-500 p-2 italic text-gray-800 my-[20px] mb-4'
        return f'<blockquote class="{cls}">{text.strip()}</blockquote>'
    
    def get_quote_class(keyword):
        if keyword and keyword in ['info', 'success', 'failure', 'warning', 'positive', 'negative', 'victory']:
            if keyword == 'info':
                cls = 'bg-blue-50 border-l-4 border-blue-500 p-2 italic text-blue-800 my-[20px] mb-4'
            elif keyword == 'success':
                cls = 'bg-green-50 border-l-4 border-green-500 p-2 italic text-green-800 my-[20px] mb-4'
            elif keyword == 'failure':
                cls = 'bg-red-50 border-l-4 border-red-500 p-2 italic text-red-800 my-[20px] mb-4'
            elif keyword == 'warning':
                cls = 'bg-orange-50 border-l-4 border-orange-500 p-2 italic text-orange-800 my-[20px] mb-4'
            elif keyword == 'positive':
                cls = 'bg-emerald-50 border-l-4 border-emerald-500 p-2 italic text-emerald-800 my-[20px] mb-4'
            elif keyword == 'negative':
                cls = 'bg-rose-50 border-l-4 border-rose-500 p-2 italic text-rose-800 my-[20px] mb-4'
            elif keyword == 'victory':
                cls = 'bg-yellow-50 border-l-4 border-yellow-500 p-2 italic text-yellow-800 my-[20px] mb-4'
        else:  # default #> or unrecognized keyword
            cls = 'bg-gray-50 border-l-4 border-gray-500 p-2 italic text-gray-800 my-[20px] mb-4'
        return cls
    
    # Process quotes: group consecutive #> lines into single blockquotes
    def process_quotes(content):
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
                    blockquote = f'<blockquote class="{get_quote_class(keyword)}">{quote_html}</blockquote>'
                    new_lines.append(blockquote)
                    continue
            new_lines.append(lines[i])
            i += 1
        return '\n'.join(new_lines)
    
    processed_content = process_quotes(processed_content)
    
    # Process markdown
    processed_content = re.sub(r'\*\*(.*?)\*\*', r'<em>\1</em>', processed_content)
    processed_content = re.sub(r'\*(.*?)\*', r'<strong>\1</strong>', processed_content)
    
    # Process centering
    lines = processed_content.split('\n')
    new_lines = []
    for line in lines:
        stripped = line.strip()
        if stripped.startswith('{center}'):
            content = stripped[8:].strip()
            content = content.strip('"')
            new_lines.append(f'<div class="text-center">{content}</div>')
        else:
            new_lines.append(line)
    processed_content = '\n'.join(new_lines)
    
    # Wrap paragraphs in <p class="indent-8">
    paragraphs = processed_content.split('\n\n')
    wrapped_paragraphs = []
    for para in paragraphs:
        para = para.strip()
        if para:
            if para.startswith('<') and (para.endswith('>') or '>' in para):
                # Already HTML, don't wrap
                wrapped_paragraphs.append(para)
            else:
                wrapped_paragraphs.append(f'<p class="indent-8">{para}</p>')
    processed_content = '\n\n'.join(wrapped_paragraphs)
    def get_placeholder(key, player_vars, player_save):
        if key.startswith('global.'):
            var_name = key[7:]  # Remove 'global.' prefix
            return str(player_vars.get(var_name, 'error'))  # Look up without 'global.' prefix
        elif key.startswith('player.'):
            slug = key[7:]  # e.g., skill.max
            from .models import PlayerStat
            try:
                stat = PlayerStat.objects.get(player_save=player_save, slug=slug)
                return str(stat.current_value)
            except PlayerStat.DoesNotExist:
                return "error"
        elif key.startswith('stat.'):
            full = key[5:]
            parts = full.split('.')
            from .models import PlayerStat
            if len(parts) == 2:
                stat_slug, attr = parts
                try:
                    stat = PlayerStat.objects.get(player_save=player_save, slug=stat_slug)
                    if attr == 'max':
                        return str(stat.max_value)
                    elif attr == 'min':
                        return str(stat.min_value)
                    elif attr in ['current', 'value']:
                        return str(stat.current_value)
                    else:
                        return "error"
                except PlayerStat.DoesNotExist:
                    return "error"
            else:
                # fallback
                slug = full
                try:
                    stat = PlayerStat.objects.get(player_save=player_save, slug=slug)
                    return str(stat.current_value)
                except PlayerStat.DoesNotExist:
                    return "error"
        else:
            return str(player_vars.get(key, ''))  # Return empty string for unknown placeholders
    
    processed_content = re.sub(r'<(\w+(?:\.\w+)*)>', lambda m: get_placeholder(m.group(1), visited_page.page_vars, player_save), processed_content)
    
    # Process emphasis:
    # - ### (three stars) -> smaller text
    # - ** (two stars) -> <em>
    # - * (one star) -> <strong>
    processed_content = re.sub(r'\*\*\*(.*?)\*\*\*', r'<span class="text-xs">\1</span>', processed_content)
    processed_content = re.sub(r'\*\*(.*?)\*\*', r'<em>\1</em>', processed_content)
    processed_content = re.sub(r'\*(.*?)\*', r'<strong>\1</strong>', processed_content)
    
    # Clean up extra whitespace and empty lines
    processed_content = re.sub(r'\n\s*\n\s*\n', '\n\n', processed_content)  # Replace 3+ newlines with 2
    
    # Remove carriage returns
    processed_content = processed_content.replace('\r', '')
    
    # Replace --- with divider
    processed_content = re.sub(r'\n---\n', '\n<hr class="my-4 border-amber-600">\n', processed_content)
    
    # Process paragraphs - each line is a paragraph
    lines = processed_content.split('\n')
    processed_parts = []
    is_first = True
    for line in lines:
        line = line.strip()
        if not line:
            # Empty line: maintain spacing
            processed_parts.append('<br class="mb-3">')
            continue
        # Check for centering marker
        is_centered = line.startswith('{center}')
        if is_centered:
            line = line[8:].lstrip()  # Remove {center} and leading space
        
        # If first paragraph starts with a quote, remove the quote
        if is_first and line.startswith('“'):
            line = line[1:].lstrip()
        # Check if paragraph starts with ordered or unordered list marker
        if re.match(r'^\d+\.\s+', line):
            # Ordered list item
            match = re.match(r'^(\d+\.\s+)(.*)', line)
            num = match.group(1)
            content = match.group(2)
            class_attr = 'flex'
            if is_centered:
                class_attr += ' text-center justify-center'
            processed_parts.append(f'<div class="{class_attr}"><span class="w-8 flex-shrink-0 font-semibold">{num}</span><span>{content}</span></div>')
        elif re.match(r'^-\s+', line):
            # Unordered list item
            match = re.match(r'^(-\s+)(.*)', line)
            content = match.group(2)
            class_attr = 'flex'
            if is_centered:
                class_attr += ' text-center justify-center'
            processed_parts.append(f'<div class="{class_attr}"><span class="w-8 flex-shrink-0 font-semibold">•</span><span>{content}</span></div>')
        else:
            # Regular paragraph or HTML element
            if line.startswith('<'):
                # Already HTML, append as is
                processed_parts.append(line)
            else:
                class_attr = 'indent-8'
                if is_centered:
                    class_attr = 'text-center'  # Remove indent when centering
                processed_parts.append(f'<p class="{class_attr}">{line}</p>')
        is_first = False
    processed_content = '\n'.join(processed_parts)
    
    return processed_content.strip()


def process_options(choices, player_vars, player_save):
    """Process options based on player variables."""
    processed_options = []
    for choice in choices:
        text = choice.text.strip()
        # Process conditionals: [!var]: text or [var]: text
        match = re.match(r'\[([^\]]+)\](?:\(([^)]+)\))?:\s*(.*)', text)
        if match:
            condition = match.group(1)
            if match.lastindex >= 3:
                effect = match.group(2)
                txt = match.group(3)
            else:
                effect = None
                txt = match.group(2)
            parts = [p.strip() for p in condition.split(',')]
            show = True
            for part in parts:
                negate = False
                if part.startswith('!'):
                    negate = True
                    part = part[1:]
                
                # Determine operator
                if '>=' in part:
                    op = '>='
                elif '>' in part:
                    op = '>'
                elif '<=' in part:
                    op = '<='
                elif '<' in part:
                    op = '<'
                elif '=' in part:
                    op = '='
                else:
                    op = None  # presence check
                
                if op:
                    var, val = part.split(op, 1)
                    var = var.strip()
                    val = val.strip()
                    
                    # Check for global.variable syntax
                    if '.' in var:
                        namespace, var_name = var.split('.', 1)
                        if namespace == 'global':
                            # Check global vars - remove 'global.' prefix for lookup
                            actual_var = var_name
                            value = player_vars.get(actual_var, None)
                        else:
                            # For now, treat other dotted vars as page vars
                            value = player_vars.get(var, None)
                    else:
                        # Regular page var
                        value = player_vars.get(var, None)
                    
                    if value is None:
                        is_true = False
                    else:
                        try:
                            num_value = float(value)
                            num_val = float(val)
                            if op == '=':
                                is_true = num_value == num_val
                            elif op == '>':
                                is_true = num_value > num_val
                            elif op == '<':
                                is_true = num_value < num_val
                            elif op == '>=':
                                is_true = num_value >= num_val
                            elif op == '<=':
                                is_true = num_value <= num_val
                        except (ValueError, TypeError):
                            if op == '=':
                                is_true = str(value) == val
                            else:
                                is_true = False  # comparisons only for numbers
                else:
                    # Presence check
                    var = part
                    
                    # Check for global.variable syntax
                    if '.' in var:
                        namespace, var_name = var.split('.', 1)
                        if namespace == 'global':
                            # Check global vars - remove 'global.' prefix for lookup
                            actual_var = var_name
                            value = player_vars.get(actual_var, False)
                        else:
                            # For now, treat other dotted vars as page vars
                            value = player_vars.get(var, False)
                    else:
                        # Regular page var
                        value = player_vars.get(var, False)
                    
                    is_true = bool(value)
                
                if negate:
                    is_true = not is_true
                
                if not is_true:
                    show = False
                    break
            if not show:
                continue
            text = txt
            if effect:
                # Apply simple effect
                if effect.startswith('stat.') and '+' in effect:
                    parts = effect.split('+')
                    if len(parts) == 2:
                        stat_part = parts[0].strip()
                        val_expr = parts[1].strip()
                        if stat_part.startswith('stat.'):
                            slug = stat_part[5:]
                            try:
                                stat = PlayerStat.objects.get(player_save=player_save, slug=slug)
                                val = float(val_expr)
                                stat.current_value += val
                                stat.save()
                            except (ValueError, TypeError, PlayerStat.DoesNotExist):
                                pass
        
        # Process emphasis for all option text: * -> bold, ** -> italic
        text = re.sub(r'\*\*(.*?)\*\*', r'<em>\1</em>', text)
        text = re.sub(r'\*(.*?)\*', r'<strong>\1</strong>', text)
        
        # Handle pipe separator for right-aligning part after |
        if "|" in text:
            left, right = text.split("|", 1)
            text = f'<span>{left.strip()}</span><span class="pr-2">{right.strip()}</span>'
        elif "^" in text:
            left, right = text.split("^", 1)
            text = f'<span>{left.strip()}</span><span class="pr-2 text-sm">{right.strip()}</span>'
        else:
            text = f'<span>{text}</span>'
        
        if text:  # Only add if text is not empty after processing
            processed_options.append({
                'text': text,
                'next_page': choice.next_page.id,
                'effects': choice.effects or [],
                'choice_id': choice.id,
                'is_debug': '[global.debug]:' in choice.text
            })
    return processed_options


def evaluate_condition(condition, player_vars):
    """Evaluate a condition against player variables."""
    # Parse condition: remove brackets if present
    if condition.startswith('[') and condition.endswith(']'):
        condition = condition[1:-1]
    if condition.startswith('!'):
        var = condition[1:]
        return var not in player_vars
    else:
        return condition in player_vars


def apply_effects(effects, player_vars, player_stats, player_save, visited_page):
    """Apply effects to player vars and stats."""
    updated = False
    notifications = []
    
    def roll(sides, var_name=None):
        import random
        result = random.randint(1, sides)
        if var_name:
            visited_page.page_vars[var_name] = result
        else:
            visited_page.page_vars['roll'] = result
        visited_page.page_vars['rolled'] = True
        return result
    
    def toss(num_coins=None, var_name=None):
        import random
        if num_coins is None:
            # toss() - return "heads" or "tails"
            result = "heads" if random.choice([True, False]) else "tails"
        else:
            # toss(num_coins) or toss(num_coins, var_name) - return numbers
            if num_coins == 1:
                result = 1 if random.choice([True, False]) else 0
            else:
                result = sum(1 for _ in range(num_coins) if random.choice([True, False]))
        if var_name:
            visited_page.page_vars[var_name] = result
        else:
            visited_page.page_vars['toss'] = result
        visited_page.page_vars['tossed'] = True
        return result
    
    def check(stat_value, target):
        roll_result = random.randint(1, target)
        success = stat_value >= roll_result
        visited_page.page_vars['roll'] = roll_result
        visited_page.page_vars['success'] = success
        visited_page.page_vars['failure'] = not success
        visited_page.page_vars['check'] = True
        notifications.append(f"🎲 Luck check: {stat_value} vs {roll_result} - {'Success!' if success else 'Failure!'}")
        return roll_result
    
    def stat(name, min_val, max_val):
        from .models import PlayerStat
        stat, created = PlayerStat.objects.get_or_create(
            player_save=player_save,
            slug=name,
            defaults={'name': name, 'min_value': min_val, 'max_value': max_val, 'starting_value': 0, 'current_value': 0}
        )
        return stat.current_value  # return current value, or 0 for new
    
    def get_stat(name, attr='current'):
        from .models import PlayerStat
        try:
            stat = PlayerStat.objects.get(player_save=player_save, slug=name)
        except PlayerStat.DoesNotExist:
            # Try to get default value from global_vars
            stats = player_save.global_vars.get('stats', {})
            default_value = stats.get(name, 0)
            stat = PlayerStat.objects.create(
                player_save=player_save,
                slug=name,
                name=name,
                current_value=default_value,
                starting_value=default_value,
                min_value=0,
                max_value=100
            )
        if attr == 'max':
            return stat.max_value
        elif attr == 'min':
            return stat.min_value
        else:
            return stat.current_value
    
    def evaluate_expression(expr, page_vars):
        # Safe eval with page_vars keys as strings
        # First, quote var names in roll calls
        expr = re.sub(r'roll\((\d+),\s*(\w+)\)', r'roll(\1, "\2")', expr)
        # Quote var names in toss calls
        expr = re.sub(r'toss\(([^,]+),\s*(\w+)\)', r'toss(\1, "\2")', expr)
        # Replace stat.name or stat.name.attr with get_stat calls
        def replace_stat(match):
            name = match.group(1)
            attr = match.group(2)
            if attr:
                return f'get_stat("{name}", "{attr}")'
            else:
                return f'get_stat("{name}")'
        expr = re.sub(r'stat\.(\w+)(?:\.(\w+))?', replace_stat, expr)
        allowed_names = {"roll": roll, "check": check, "toss": toss, "stat": stat, "get_stat": get_stat, "__builtins__": __builtins__}
        globals_dict = allowed_names.copy()
        for key in page_vars:
            globals_dict[key] = page_vars[key]  # actual values for other uses
        return eval(expr, globals_dict)
    
    for effect in effects:
        effect = effect.strip()
        
        # Handle toggle effects: ?variable or ?global.variable
        if effect.startswith('?'):
            var_name = effect[1:]  # Remove '?' prefix
            if var_name.startswith('global.'):
                # Global variable toggle
                global_var = var_name[7:]  # Remove 'global.' prefix
                current_value = player_save.global_vars.get(global_var, False)
                new_value = not bool(current_value)
                player_save.global_vars[global_var] = new_value
                notifications.append(f"🔄 {global_var} toggled to {new_value} (was {current_value})")
            else:
                # Page variable toggle
                current_value = visited_page.page_vars.get(var_name, False)
                new_value = not bool(current_value)
                visited_page.page_vars[var_name] = new_value
                notifications.append(f"🔄 {var_name} toggled to {new_value} (was {current_value})")
            updated = True
            continue
        
        if '=' in effect:
            left, right = effect.split('=', 1)
            left = left.strip()
            right = right.strip()
            value = evaluate_expression(right, visited_page.page_vars)
            if left.startswith('global.'):
                var_name = left[7:]  # Remove 'global.' prefix
                old_value = player_save.global_vars.get(var_name, 'not set')
                player_save.global_vars[var_name] = value
                notifications.append(f"🌍 {var_name} set to {value} (was {old_value})")
                updated = True
            elif left.startswith('player.') or left.startswith('stat.'):
                if left.startswith('stat.'):
                    full = left[5:]
                    parts = full.split('.')
                    if len(parts) == 2:
                        stat_slug, attr = parts
                        stat = PlayerStat.objects.get(player_save=player_save, slug=stat_slug)
                        if attr in ['max', 'max_value']:
                            old_value = stat.max_value
                            stat.max_value = value
                        elif attr in ['min', 'min_value']:
                            old_value = stat.min_value
                            stat.min_value = value
                        elif attr in ['current', 'value']:
                            old_value = stat.current_value
                            stat.current_value = value
                        stat.save()
                        notifications.append(f"🎯 {stat_slug}.{attr} set to {value} (was {old_value})")
                        updated = True
                    else:
                        # fallback: set stat by slug (create or update existing)
                        slug = full
                        stat, created = PlayerStat.objects.get_or_create(
                            player_save=player_save,
                            slug=slug,
                            defaults={
                                'name': slug,
                                'current_value': value,
                                'starting_value': value,
                                'min_value': 0,
                                'max_value': 100,
                            }
                        )
                        if not created:
                            old_value = stat.current_value
                            stat.current_value = value
                        else:
                            old_value = 'created'
                        stat.save()
                        notifications.append(f"🎯 {slug} set to {value} (was {old_value})")
                        updated = True
                else:
                    slug = left[7:]
                    stat, created = PlayerStat.objects.get_or_create(
                        player_save=player_save, 
                        slug=slug, 
                        defaults={'name': slug, 'current_value': 0}
                    )
                    old_value = stat.current_value
                    stat.current_value = value
                    stat.save()
                    notifications.append(f"🎯 {slug} set to {value} (was {old_value})")
                    updated = True
            else:
                # Page variable assignment
                old_value = visited_page.page_vars.get(left, 'not set')
                visited_page.page_vars[left] = value
                notifications.append(f"📄 {left} set to {value} (was {old_value})")
                updated = True
        else:
            # Check if it's a function call
            if '(' in effect and ')' in effect:
                # Evaluate as expression
                evaluate_expression(effect, visited_page.page_vars)
                updated = True
            else:
                # Check if it's an arithmetic assignment like var+1, var-1, stat.stamina-damage
                match = re.match(r'^([\w.]+)([+\-*/])(.+)$', effect)
                if match:
                    var, op, right_expr = match.groups()
                    value = evaluate_expression(right_expr, visited_page.page_vars)
                    print(f"DEBUG: effect={effect}, var={var}, op={op}, right_expr={right_expr}, value={repr(value)}, type={type(value)}")
                    if var.startswith('stat.'):
                        slug = var[5:]
                        parts = slug.split('.')
                        if len(parts) == 2:
                            stat_slug, attr = parts
                            stat, created = PlayerStat.objects.get_or_create(
                                player_save=player_save,
                                slug=stat_slug,
                                defaults={'name': stat_slug, 'current_value': 0, 'max_value': 100, 'min_value': 0, 'starting_value': 0}
                            )
                            if attr in ['current', 'value']:
                                current = stat.current_value
                            elif attr == 'max':
                                current = stat.max_value
                            elif attr == 'min':
                                current = stat.min_value
                            else:
                                continue  # invalid attr
                            if op == '+':
                                new_val = current + value
                            elif op == '-':
                                new_val = current - value
                            elif op == '*':
                                new_val = current * value
                            elif op == '/':
                                new_val = current / value if value != 0 else current
                            if attr in ['current', 'value']:
                                stat.current_value = new_val
                            elif attr == 'max':
                                stat.max_value = new_val
                            elif attr == 'min':
                                stat.min_value = new_val
                            stat.save()
                            notifications.append(f"🎯 {stat_slug}.{attr} {op}= {value} → {new_val}")
                            updated = True
                        else:
                            stat, created = PlayerStat.objects.get_or_create(
                                player_save=player_save,
                                slug=slug,
                                defaults={'name': slug, 'current_value': 0, 'max_value': 100, 'min_value': 0, 'starting_value': 0}
                            )
                            current = stat.current_value
                            if op == '+':
                                new_val = current + value
                            elif op == '-':
                                new_val = current - value
                            elif op == '*':
                                new_val = current * value
                            elif op == '/':
                                new_val = current / value if value != 0 else current
                            stat.current_value = new_val
                            stat.save()
                            notifications.append(f"🎯 {slug} {op}= {value} → {new_val}")
                            updated = True
                    else:
                        current = visited_page.page_vars.get(var, 0)
                        if op == '+':
                            new_val = current + value
                        elif op == '-':
                            new_val = current - value
                        elif op == '*':
                            new_val = current * value
                        elif op == '/':
                            new_val = current / value if value != 0 else current
                        visited_page.page_vars[var] = new_val
                        notifications.append(f"📄 {var} {op}= {value} → {new_val}")
                        updated = True
                else:
                    # Simple effect: just set as page/global variable to True
                    if effect.startswith('global.'):
                        var_name = effect[7:]
                        player_save.global_vars[var_name] = True
                        notifications.append(f"🌍 {var_name} activated")
                    else:
                        visited_page.page_vars[effect] = True
                        notifications.append(f"✨ {effect} activated")
                    updated = True
    
    if notifications:
        visited_page.page_vars['notifications'] = notifications
    
    if updated:
        player_save.save()
        visited_page.save()


def choose_option(request, story_id, choice_id):
    story = get_object_or_404(Story, id=story_id)
    choice = get_object_or_404(Option, id=choice_id)
    page = choice.page
    
    # Get player save
    player_save = get_object_or_404(PlayerSave, user=request.user, story=story)
    visited_page = get_object_or_404(VisitedPage, player_save=player_save, page=page)
    
    # Ensure page_vars is a dict (migrate old list data)
    if not isinstance(visited_page.page_vars, dict):
        visited_page.page_vars = {}
        visited_page.save()
    
    # Store scroll position if provided via HTMX header
    scroll_position = request.headers.get('X-Scroll-Position')
    if scroll_position:
        try:
            visited_page.page_vars['scroll_position'] = int(float(scroll_position))
            visited_page.save()
        except (ValueError, TypeError):
            pass  # Invalid scroll position, ignore
    
    # Merge vars
    player_vars = {**player_save.global_vars, **visited_page.page_vars}
    player_stats = player_save.global_vars.get('stats', {})
    
    # Apply effects
    apply_effects(choice.effects or [], player_vars, player_stats, player_save, visited_page)
    visited_page.save()
    
    # Get next page
    next_page = choice.next_page
    
    # Check if this is an HTMX request
    if request.headers.get('HX-Request'):
        # For HTMX, render the next page content directly
        choices = Option.objects.filter(page=next_page).order_by('sort_order')
        
        # Get or create visited page for next page
        next_visited_page, created = VisitedPage.objects.get_or_create(
            player_save=player_save,
            page=next_page,
            defaults={'page_vars': {}}
        )
        
        # Ensure page_vars is a dict (migrate old list data)
        if not isinstance(next_visited_page.page_vars, dict):
            next_visited_page.page_vars = {}
            next_visited_page.save()
        
        # Apply page effects if first visit
        if created:
            apply_effects(next_page.effects, {}, {}, player_save, next_visited_page)
            next_visited_page.save()
        
        # Merge vars for next page
        next_player_vars = {**player_save.global_vars, **next_visited_page.page_vars}
        
        # Process content and options for next page
        processed_content = process_page_content(next_page.content, next_player_vars, player_save, next_visited_page)
        processed_options = process_options(choices, next_player_vars, player_save)
        
        context = {
            'story': story,
            'page': next_page,
            'processed_content': processed_content,
            'processed_options': processed_options,
            'player_vars': next_player_vars,
            'visited_page': next_visited_page,
            'player_save': player_save,
            'player_stats': list(player_save.playerstat_set.all()),
            'global_vars': player_save.global_vars,
            'page_vars': next_visited_page.page_vars,
        }
        return render(request, '_PLAYER/hx-templates/hx-page.html', context)
    else:
        # Regular request, redirect to next page
        next_page_id = choice.next_page.id
        return redirect('page_detail', story_id=story_id, page_id=next_page_id)


def battle_action(request, story_id, page_id):
    if request.method != 'POST':
        return JsonResponse({'error': 'Method not allowed'}, status=405)
    
    story = get_object_or_404(Story, id=story_id)
    page = get_object_or_404(Page, id=page_id, story=story)
    
    # Get player save and visited page
    player_save = get_object_or_404(PlayerSave, user=request.user, story=story)
    visited_page = get_object_or_404(VisitedPage, player_save=player_save, page=page)
    
    action = request.POST.get('action')
    enemy_name = request.POST.get('enemy_name')
    
    # Merge vars
    player_vars = {**player_save.global_vars, **visited_page.page_vars}
    
    notifications = player_vars.get('notifications', [])
    
    can_test_luck_attack = False
    can_test_luck_defense = False
    luck_enemy_name = None
    
    if action == 'attack' and enemy_name:
        # Find the enemy
        enemies = visited_page.enemies or []
        enemy_index = None
        for i, enemy in enumerate(enemies):
            if f'{enemy["name"]} {enemy["index"]}' == enemy_name:
                enemy_index = i
                break
        
        if enemy_index is not None:
            enemy = enemies[enemy_index]
            
            # Get player skill
            try:
                skill_stat = PlayerStat.objects.get(player_save=player_save, slug='skill')
                player_skill = skill_stat.current_value
            except PlayerStat.DoesNotExist:
                player_skill = 6  # default
            
            # Simultaneous rolls: both roll 2d6 + skill
            player_roll1 = random.randint(1, 6)
            player_roll2 = random.randint(1, 6)
            player_roll = player_roll1 + player_roll2 + player_skill
            
            enemy_roll1 = random.randint(1, 6)
            enemy_roll2 = random.randint(1, 6)
            enemy_roll = enemy_roll1 + enemy_roll2 + enemy['skill']
            
            if player_roll > enemy_roll:
                # Player hits: enemy loses 2 STAMINA
                damage = 2
                enemy['current_stamina'] -= damage
                notifications.append(f"You hit the {enemy_name} for {damage} STAMINA! (Your attack: {player_roll}, Enemy attack: {enemy_roll})")
                
                if enemy['current_stamina'] <= 0:
                    notifications.append(f"You defeated the {enemy_name}!")
                    # Remove enemy
                    enemies.pop(enemy_index)
                    # Check if all enemies defeated
                    if not enemies:
                        player_vars['victory'] = True
                        player_vars['battle'] = False
                        notifications.append("Battle won!")
                else:
                    notifications.append(f"The {enemy_name} has {enemy['current_stamina']} STAMINA left.")
                    can_test_luck_attack = True
                    luck_enemy_name = enemy_name
            elif enemy_roll > player_roll:
                # Enemy hits: player loses 2 STAMINA
                damage = 2
                try:
                    stamina_stat = PlayerStat.objects.get(player_save=player_save, slug='stamina')
                    stamina_stat.current_value -= damage
                    stamina_stat.save()
                    notifications.append(f"The {enemy_name} hits you for {damage} STAMINA! (Your attack: {player_roll}, Enemy attack: {enemy_roll})")
                    if stamina_stat.current_value <= 0:
                        notifications.append("You are defeated!")
                        player_vars['defeat'] = True
                        player_vars['battle'] = False
                        # Maybe end game or something
                    else:
                        can_test_luck_defense = True
                except PlayerStat.DoesNotExist:
                    pass
            else:
                # Tie: no damage
                notifications.append(f"Attack strengths are equal - no damage! (Your attack: {player_roll}, Enemy attack: {enemy_roll})")
            
            visited_page.enemies = enemies
            visited_page.save()
            
            player_vars['round'] = player_vars.get('round', 1) + 1
            
            player_vars['notifications'] = notifications
            visited_page.page_vars.update(player_vars)
            visited_page.save()
    
    elif action == 'test_luck_attack' and enemy_name:
        # Test luck on attack
        try:
            luck_stat = PlayerStat.objects.get(player_save=player_save, slug='luck')
            if luck_stat.current_value > 0:
                luck_roll = random.randint(1, 6) + random.randint(1, 6)
                lucky = luck_roll <= luck_stat.current_value
                luck_stat.current_value -= 1
                luck_stat.save()
                # Find the enemy
                enemies = visited_page.enemies or []
                enemy_index = None
                for i, enemy in enumerate(enemies):
                    if enemy['name'] == enemy_name:
                        enemy_index = i
                        break
                if enemy_index is not None:
                    if lucky:
                        extra_damage = 1
                        enemies[enemy_index]['current_stamina'] -= extra_damage
                        notifications.append(f"You test your luck and are lucky! The {enemy_name} loses +{extra_damage} extra STAMINA.")
                        if enemies[enemy_index]['current_stamina'] <= 0:
                            notifications.append(f"You defeated the {enemy_name}!")
                            enemies.pop(enemy_index)
                            if not enemies:
                                player_vars['battle'] = False
                                notifications.append("Battle won!")
                        else:
                            notifications.append(f"The {enemy_name} has {enemies[enemy_index]['current_stamina']} STAMINA left.")
                    else:
                        reduced_damage = 1
                        enemies[enemy_index]['current_stamina'] += reduced_damage
                        notifications.append(f"You test your luck and are unlucky! The damage is reduced by 1 - the {enemy_name} only loses 1 STAMINA.")
                    visited_page.enemies = enemies
                    visited_page.save()
        except PlayerStat.DoesNotExist:
            pass
    
    elif action == 'test_luck_defense':
        # Test luck on defense
        try:
            luck_stat = PlayerStat.objects.get(player_save=player_save, slug='luck')
            if luck_stat.current_value > 0:
                luck_roll = random.randint(1, 6) + random.randint(1, 6)
                lucky = luck_roll <= luck_stat.current_value
                luck_stat.current_value -= 1
                luck_stat.save()
                # Adjust player's stamina
                stamina_stat = PlayerStat.objects.get(player_save=player_save, slug='stamina')
                if lucky:
                    # Lucky: reduce damage by 1 (gain back 1 stamina)
                    stamina_stat.current_value += 1
                    stamina_stat.save()
                    notifications.append("You test your luck and are lucky! You regain 1 STAMINA.")
                else:
                    # Unlucky: increase damage by 1 (lose extra 1 stamina)
                    stamina_stat.current_value -= 1
                    stamina_stat.save()
                    notifications.append("You test your luck and are unlucky! You lose 1 extra STAMINA.")
                    if stamina_stat.current_value <= 0:
                        notifications.append("You are defeated!")
        except PlayerStat.DoesNotExist:
            pass
    
    # Re-render the page content
    choices = Option.objects.filter(page=page).order_by('sort_order')
    processed_content = process_page_content(page.content, player_vars, player_save, visited_page, defeat=player_vars.get('defeat', False))
    processed_options = process_options(choices, player_vars, player_save)
    
    if player_vars.get('defeat'):
        processed_options = []
    
    # Append battle notifications to content
    if notifications and not player_vars.get('defeat'):
        battle_log = '\n\n'.join(notifications)
        processed_content += f'\n\n<hr class="my-4 border-red-600">\n\n{battle_log}'
        # Clear notifications after appending
        visited_page.page_vars.pop('notifications', None)
        visited_page.save()
    
    # Add battle options if still in battle
    battle_options = []
    if can_test_luck_attack and luck_enemy_name and any(e['name'] == luck_enemy_name for e in visited_page.enemies or []):
        battle_options.append({
            'text': 'Test Luck on Attack',
            'action': 'test_luck_attack',
            'enemy_name': luck_enemy_name
        })
    
    if can_test_luck_defense:
        battle_options.append({
            'text': 'Test Luck on Defense',
            'action': 'test_luck_defense'
        })
    
    if player_vars.get('battle') and visited_page.enemies:
        use_ordinal = len(set(e['name'] for e in visited_page.enemies)) < len(visited_page.enemies)
        # Fight one at a time: only attack the first enemy
        if visited_page.enemies:
            enemy = visited_page.enemies[0]
            if use_ordinal:
                ordinals = ["", "First", "Second", "Third", "Fourth", "Fifth"]
                ordinal = ordinals[enemy["index"]] if enemy["index"] < len(ordinals) else f"{enemy['index']}th"
                text = f'Attack {ordinal} {enemy["name"].capitalize()}'
            else:
                text = f'Attack {enemy["name"].capitalize()}'
            battle_options.append({
                'text': text,
                'action': 'attack',
                'enemy_name': f'{enemy["name"]} {enemy["index"]}'
            })
    
    if player_vars.get('defeated'):
        battle_options = []

    
    context = {
        'story': story,
        'page': page,
        'processed_content': processed_content,
        'processed_options': processed_options,
        'battle_options': battle_options,
        'player_vars': player_vars,
        'visited_page': visited_page,
        'player_save': player_save,
        'player_stats': list(player_save.playerstat_set.all()),
        'global_vars': player_save.global_vars,
        'page_vars': visited_page.page_vars,
    }
    return render(request, '_PLAYER/hx-templates/hx-page.html', context)


def page_detail(request, story_id, page_id):
    story = get_object_or_404(Story, id=story_id)
    page = get_object_or_404(Page, id=page_id, story=story)
    choices = Option.objects.filter(page=page).order_by('sort_order')
    
    # Check if this is a preview request - delete existing save if so
    if request.GET.get('preview') == '1':
        PlayerSave.objects.filter(user=request.user, story=story).delete()
    
    # Get or create player save
    player_save, created = PlayerSave.objects.get_or_create(
        user=request.user,
        story=story,
        defaults={'global_vars': {'debug': True}}
    )
    
    # Ensure default stats exist for new saves if debug is enabled
    if created and player_save.global_vars.get('debug', False):
        from .models import PlayerStat
        PlayerStat.objects.get_or_create(
            player_save=player_save,
            slug='skill',
            defaults={'name': 'Skill', 'current_value': 6, 'max_value': 12, 'min_value': 1, 'starting_value': 6}
        )
        PlayerStat.objects.get_or_create(
            player_save=player_save,
            slug='stamina',
            defaults={'name': 'Stamina', 'current_value': 12, 'max_value': 24, 'min_value': 0, 'starting_value': 12}
        )
        PlayerStat.objects.get_or_create(
            player_save=player_save,
            slug='luck',
            defaults={'name': 'Luck', 'current_value': 6, 'max_value': 12, 'min_value': 0, 'starting_value': 6}
        )
        PlayerStat.objects.get_or_create(
            player_save=player_save,
            slug='fear',
            defaults={'name': 'Fear', 'current_value': 0, 'max_value': 10, 'min_value': 0, 'starting_value': 0}
        )
    
    # Get last visited page for copying vars
    last_visited = VisitedPage.objects.filter(player_save=player_save).order_by('-visited_at').first()
    
    # Get or create visited page
    visited_page, created = VisitedPage.objects.get_or_create(
        player_save=player_save,
        page=page
    )
    
    # Ensure page_vars is a dict (migrate old list data)
    if not isinstance(visited_page.page_vars, dict):
        visited_page.page_vars = {}
        visited_page.save()
    
    # Apply page effects if not initialized
    if not visited_page.page_vars.get('initialized', False):
        apply_effects(page.effects, {}, {}, player_save, visited_page)
        visited_page.page_vars['initialized'] = True
        visited_page.save()
    
    # Merge vars: page_vars take precedence
    player_vars = {**player_save.global_vars, **visited_page.page_vars}
    player_stats = player_save.global_vars.get('stats', {})
    
    defeat = player_vars.get('defeat', False)
    
    # Process content and options
    processed_content = process_page_content(page.content, player_vars, player_save, visited_page, defeat=defeat)
    processed_options = process_options(choices, player_vars, player_save)
    
    if defeat:
        processed_options = []
    
    # Append any notifications to content
    notifications = player_vars.get('notifications', [])
    if notifications:
        battle_log = '\n\n'.join(notifications)
        processed_content += f'\n\n<hr class="my-4 border-amber-600">\n\n{battle_log}'
        # Clear notifications after appending
        visited_page.page_vars.pop('notifications', None)
        visited_page.save()
    
    # Add battle options if in battle
    battle_options = []
    if 'battle' in page.effects and visited_page.enemies:
        use_ordinal = len(set(e['name'] for e in visited_page.enemies)) < len(visited_page.enemies)
        if 'round' not in player_vars:
            player_vars['round'] = 1
        # Fight one at a time: only attack the first enemy
        if visited_page.enemies:
            enemy = visited_page.enemies[0]
            if use_ordinal:
                ordinals = ["", "First", "Second", "Third", "Fourth", "Fifth"]
                ordinal = ordinals[enemy["index"]] if enemy["index"] < len(ordinals) else f"{enemy['index']}th"
                text = f'Attack {ordinal} {enemy["name"].capitalize()}'
            else:
                text = f'Attack {enemy["name"].capitalize()}'
            battle_options.append({
                'text': text,
                'action': 'attack',
                'enemy_name': f'{enemy["name"]} {enemy["index"]}'
            })
    
    print(f"Page {page_id}: battle in effects: {'battle' in page.effects}, enemies: {visited_page.enemies}, battle_options: {len(battle_options)}")
    
    
    context = {
        'story': story,
        'page': page,
        'processed_content': processed_content,
        'processed_options': processed_options,
        'battle_options': battle_options,
        'player_vars': player_vars,  # For debugging
        'visited_page': visited_page,  # For debug info
        'player_save': player_save,  # For debug info
        'player_stats': list(player_save.playerstat_set.all()),  # PlayerStat objects
        'global_vars': player_save.global_vars,
        'page_vars': visited_page.page_vars,
    }
    return render(request, '_PLAYER/initial-templates/page_detail.html', context)
