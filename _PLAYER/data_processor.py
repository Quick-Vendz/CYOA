# CYOA Data Processing Module
# This module handles data-related processing: stat changes, calculations, rolls, etc.
# It processes the original content and options to apply effects and resolve placeholders.

import re
import random
from .models import PlayerStat, PlayerItem
from _DASHBOARD.models import StoryStat


def process_data(raw_content, choices, var_dict, player_save, visited_page, is_preview=False):
    """
    Process data-related aspects: parse enemies, apply effects, resolve placeholders.
    Returns the content with data processed.
    """
    # Parse enemy tags (adds enemies to visited_page, but doesn't modify content)
    parse_enemy_tags(raw_content, visited_page)
    
    # Apply effects from options conditionals
    apply_options_effects(choices, var_dict, player_save, visited_page, is_preview)
    
    # Resolve placeholders in content
    processed_content = resolve_placeholders(raw_content, var_dict, player_save, is_preview)

    return processed_content


def parse_enemy_tags(raw_content, visited_page):
    """Parse [enemy:name(skill,stamina)] and [enemies:name(skill,stamina),...] tags, create enemy objects, and add to visited_page."""
    if raw_content is None:
        raw_content = ""
    enemy_pattern = r'\[enemy:\s*([^(\]]+)\s*\(\s*(\d+)\s*,\s*(\d+)\s*\)\]:?'
    enemies_pattern = r'\[enemies:\s*([^]]+)\]'
    
    enemies = []
    
    # Parse single enemies
    for match in re.finditer(enemy_pattern, raw_content):
        name = match.group(1).strip()
        skill = int(match.group(2))
        stamina = int(match.group(3))
        enemy = {
            'name': name,
            'skill': skill,
            'stamina': stamina,
            'current_stamina': stamina,
            'type': 'sequential'
        }
        enemies.append(enemy)
    
    # Parse multiple enemies
    for match in re.finditer(enemies_pattern, raw_content):
        enemies_str = match.group(1)
        # Find all enemy specs: name(skill,stamina)
        spec_matches = re.findall(r'(\w+)\s*\(\s*(\d+)\s*,\s*(\d+)\s*\)', enemies_str)
        for spec_match in spec_matches:
            name = spec_match[0].strip()
            skill = int(spec_match[1])
            stamina = int(spec_match[2])
            enemy = {
                'name': name,
                'skill': skill,
                'stamina': stamina,
                'current_stamina': stamina,
                'type': 'simultaneous'
            }
            enemies.append(enemy)
    
    # Assign indices within type
    sequential_count = 0
    simultaneous_count = 0
    for enemy in enemies:
        if enemy['type'] == 'sequential':
            sequential_count += 1
            enemy['index'] = sequential_count
        else:
            simultaneous_count += 1
            enemy['index'] = simultaneous_count
    
    if not visited_page.page_vars.get('enemies_added') or not visited_page.enemies:
        current_enemies = visited_page.enemies or []
        current_enemies.extend(enemies)
        visited_page.enemies = current_enemies
        visited_page.page_vars['enemies_added'] = True
        if enemies and not visited_page.page_vars.get('victory') and not visited_page.page_vars.get('defeat'):
            visited_page.page_vars['battle'] = True
            has_sequential = any(e['type'] == 'sequential' for e in enemies)
            has_simultaneous = any(e['type'] == 'simultaneous' for e in enemies)
            if has_sequential and has_simultaneous:
                visited_page.page_vars['battle_mode'] = 'mixture'
            elif has_simultaneous:
                visited_page.page_vars['battle_mode'] = 'simultaneous'
            else:
                visited_page.page_vars['battle_mode'] = 'sequential'
        visited_page.save()


def apply_page_effects(raw_content, var_dict, player_save, visited_page):
    """Apply effects from content conditionals."""
    if raw_content is None:
        raw_content = ""
    sections = raw_content.split('\n')
    for section in sections:
        section = section.strip()
        if not section:
            continue
        match = re.match(r'\[([^\]]+)\](?:\(([^)]+)\))?:\s*(.*)', section)
        if match:
            condition = match.group(1)
            effect = match.group(2) if match.lastindex >= 3 else None
            if effect and evaluate_condition(condition, player_save, var_dict, visited_page.page_vars):
                apply_effect(effect, player_save, visited_page)


def apply_options_effects(choices, var_dict, player_save, visited_page, is_preview=False):
    """Apply effects from options conditionals."""
    for choice in choices:
        text = choice.text.strip()
        match = re.match(r'\[([^\]]+)\](?:\(([^)]+)\))?:\s*(.*)', text)
        if match:
            condition = match.group(1)
            effect = match.group(2) if match.lastindex >= 3 else None
            if effect and evaluate_condition(condition, player_save, var_dict, visited_page.page_vars, is_preview):
                apply_effect(effect, player_save, visited_page, is_preview)


def evaluate_condition(condition, player_save, var_dict, page_vars, is_preview=False):
    """Evaluate a condition string against player variables.
    
    Supports AND (,) and OR (|) operators.
    AND has higher precedence than OR.
    Examples:
    - "a,b|c" means (a AND b) OR c
    - "a|b,c" means a OR (b AND c)
    - "a|b|c" means a OR b OR c
    """
    # Split on | for OR groups
    or_groups = [group.strip() for group in condition.split('|')]
    
    for or_group in or_groups:
        # For each OR group, split on , for AND conditions
        and_parts = [p.strip() for p in or_group.split(',')]
        
        # All AND parts in this group must be true
        group_true = True
        for part in and_parts:
            if not evaluate_single_condition(part, player_save, var_dict, page_vars, is_preview):
                group_true = False
                break
        
        # If any OR group is true, the whole condition is true
        if group_true:
            return True
    
    # No OR group was true
    return False


def evaluate_single_condition(part, player_save, var_dict, page_vars, is_preview=False):
    """Evaluate a single condition part (no AND/OR operators)."""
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
        
        # Check if left side variable exists
        if not variable_exists(var, player_save, page_vars, var_dict, is_preview):
            is_true = False
        else:
            # Get left side value
            left_value = evaluate_expression(var, player_save, page_vars, var_dict, is_preview)
            
            # Get right side value
            right_value = evaluate_expression(val, player_save, page_vars, var_dict, is_preview)
            
            if left_value is None or right_value is None:
                is_true = False
            else:
                try:
                    num_left = float(left_value)
                    num_right = float(right_value)
                    if op == '=':
                        is_true = num_left == num_right
                    elif op == '>':
                        is_true = num_left > num_right
                    elif op == '<':
                        is_true = num_left < num_right
                    elif op == '>=':
                        is_true = num_left >= num_right
                    elif op == '<=':
                        is_true = num_left <= num_right
                except (ValueError, TypeError):
                    if op == '=':
                        is_true = str(left_value) == str(right_value)
                    else:
                        is_true = False
    else:
        # Presence check
        var = part
        
        value = evaluate_expression(var, player_save, page_vars, var_dict, is_preview)
        
        if var == 'toss':
            is_true = value is not None
        else:
            is_true = bool(value)
    
    if negate:
        is_true = not is_true
    
    return is_true


def variable_exists(var, player_save, page_vars, var_dict, is_preview=False):
    """Check if a variable exists in the available contexts."""
    if var.startswith('stat.'):
        parts = var[5:].split('.')
        slug = parts[0]
        if is_preview:
            # For preview, check if story has this stat
            try:
                from _DASHBOARD.models import StoryStat
                story = player_save.story if player_save else None
                if story:
                    return story.storystat_set.filter(stat__slug=slug).exists()
                return False
            except:
                return False
        else:
            # Check if PlayerStat exists
            try:
                PlayerStat.objects.get(player_save=player_save, slug=slug)
                return True
            except PlayerStat.DoesNotExist:
                return False
    elif var.startswith('global.'):
        var_name = var[7:]
        return var_name in var_dict
    else:
        # Page variable
        return var in page_vars


def apply_effect(effect, player_save, visited_page, is_preview=False):
    """Apply an effect string."""
    effect = effect.strip()
    
    # Handle variable removal (effects starting with -)
    if effect.startswith('-'):
        var_to_remove = effect[1:]  # Remove the - prefix
        if var_to_remove.startswith('global.'):
            var_name = var_to_remove[7:]  # Remove 'global.' prefix
            old_value = player_save.global_vars.pop(var_name, 'not set')
            # Note: notifications not available in data_processor
        else:
            old_value = visited_page.page_vars.pop(var_to_remove, 'not set')
        player_save.save()
        visited_page.save()
        return
    
    # Handle assignments: left=right
    if '=' in effect:
        left, right = effect.split('=', 1)
        left = left.strip()
        right = right.strip()
        # Evaluate right as expression
        right_value = evaluate_expression(right, player_save, visited_page.page_vars, player_save.global_vars)
        if left.startswith('global.'):
            var_name = left[7:]
            player_save.global_vars[var_name] = right_value
        elif left.startswith('stat.'):
            # Update actual stat
            parts = left[5:].split('.')
            slug = parts[0]
            attr = parts[1] if len(parts) > 1 else 'current'
            if is_preview:
                # For preview, skip creating/updating PlayerStat
                pass
            else:
                try:
                    stat = PlayerStat.objects.get(player_save=player_save, slug=slug)
                except PlayerStat.DoesNotExist:
                    # Create PlayerStat if it doesn't exist
                    try:
                        story_stat = player_save.story.storystat_set.get(stat__slug=slug)
                        PlayerStat.objects.create(
                            player_save=player_save,
                            slug=slug,
                            name=story_stat.stat.name,
                            min_value=story_stat.stat.min_value,
                            max_value=story_stat.stat.max_value,
                            starting_value=story_stat.get_starting_value(),
                            current_value=story_stat.get_starting_value(),
                        )
                    except StoryStat.DoesNotExist:
                        # Fallback: create with defaults
                        PlayerStat.objects.create(
                            player_save=player_save,
                            slug=slug,
                            name=slug.replace('_', ' ').title(),
                            min_value=0,
                            max_value=100,
                            starting_value=0,
                            current_value=0,
                        )
                    stat = PlayerStat.objects.get(player_save=player_save, slug=slug)
                setattr(stat, f'{attr}_value', float(right_value))
                stat.save()
        else:
            visited_page.page_vars[left] = right_value
    else:
        # Check for shorthand operations: target op value (e.g., stat.stamina-2)
        match = re.match(r'(\w+(?:\.\w+)*)\s*([+\-*/])\s*([^\s]+)', effect)
        if match:
            target = match.group(1)
            op = match.group(2)
            value_str = match.group(3)
            value = evaluate_expression(value_str, player_save, visited_page.page_vars, player_save.global_vars)
            
            if target.startswith('stat.'):
                parts = target[5:].split('.')
                slug = parts[0]
                attr = parts[1] if len(parts) > 1 else 'current'
                if is_preview:
                    # For preview, skip
                    pass
                else:
                    try:
                        stat = PlayerStat.objects.get(player_save=player_save, slug=slug)
                    except PlayerStat.DoesNotExist:
                        # Create PlayerStat if it doesn't exist
                        try:
                            story_stat = player_save.story.storystat_set.get(stat__slug=slug)
                            PlayerStat.objects.create(
                                player_save=player_save,
                                slug=slug,
                                name=story_stat.stat.name,
                                min_value=story_stat.stat.min_value,
                                max_value=story_stat.stat.max_value,
                                starting_value=story_stat.get_starting_value(),
                                current_value=story_stat.get_starting_value(),
                            )
                        except StoryStat.DoesNotExist:
                            # Fallback: create with defaults
                            PlayerStat.objects.create(
                                player_save=player_save,
                                slug=slug,
                                name=slug.replace('_', ' ').title(),
                                min_value=0,
                                max_value=100,
                                starting_value=0,
                                current_value=0,
                            )
                        stat = PlayerStat.objects.get(player_save=player_save, slug=slug)
                    current_value = getattr(stat, f'{attr}_value', 0)
                    if op == '+':
                        new_value = current_value + float(value)
                    elif op == '-':
                        new_value = current_value - float(value)
                    elif op == '*':
                        new_value = current_value * float(value)
                    elif op == '/':
                        new_value = current_value / float(value) if value != 0 else current_value
                    setattr(stat, f'{attr}_value', new_value)
                    stat.save()
            elif target.startswith('global.'):
                var_name = target[7:]
                current_value = float(player_save.global_vars.get(var_name, 0))
                if op == '+':
                    player_save.global_vars[var_name] = current_value + float(value)
                elif op == '-':
                    player_save.global_vars[var_name] = current_value - float(value)
                elif op == '*':
                    player_save.global_vars[var_name] = current_value * float(value)
                elif op == '/':
                    player_save.global_vars[var_name] = current_value / float(value) if value != 0 else current_value
            else:
                current_value = float(visited_page.page_vars.get(target, 0))
                if op == '+':
                    visited_page.page_vars[target] = current_value + float(value)
                elif op == '-':
                    visited_page.page_vars[target] = current_value - float(value)
                elif op == '*':
                    visited_page.page_vars[target] = current_value * float(value)
                elif op == '/':
                    visited_page.page_vars[target] = current_value / float(value) if value != 0 else current_value
        else:
            # Simple set to true
            if effect.startswith('global.'):
                var_name = effect[7:]
                player_save.global_vars[var_name] = True
            else:
                visited_page.page_vars[effect] = True
    player_save.save()
    visited_page.save()


def resolve_placeholders(content, var_dict, player_save, is_preview=False):
    """Resolve <stat.name>, <var>, etc. placeholders."""
    if content is None:
        return ""
    
    def get_placeholder_value(key):
        if key.startswith('global.'):
            var_name = key[7:]
            return str(var_dict.get(var_name, 'error'))
        elif key.startswith('player.'):
            slug = key[7:]
            try:
                stat = PlayerStat.objects.get(player_save=player_save, slug=slug)
                return str(stat.current_value)
            except PlayerStat.DoesNotExist:
                return "error"
        elif key.startswith('stat.'):
            full = key[5:]
            parts = full.split('.')
            if len(parts) == 2:
                stat_slug, attr = parts
                if is_preview:
                    return "0"
                try:
                    stat = PlayerStat.objects.get(player_save=player_save, slug=stat_slug)
                except PlayerStat.DoesNotExist:
                    # Create PlayerStat if it doesn't exist
                    try:
                        story_stat = player_save.story.storystat_set.get(stat__slug=stat_slug)
                        PlayerStat.objects.create(
                            player_save=player_save,
                            slug=stat_slug,
                            name=story_stat.stat.name,
                            min_value=story_stat.stat.min_value,
                            max_value=story_stat.stat.max_value,
                            starting_value=story_stat.get_starting_value(),
                            current_value=story_stat.get_starting_value(),
                        )
                    except StoryStat.DoesNotExist:
                        # Fallback: create with defaults
                        PlayerStat.objects.create(
                            player_save=player_save,
                            slug=stat_slug,
                            name=stat_slug.replace('_', ' ').title(),
                            min_value=0,
                            max_value=100,
                            starting_value=0,
                            current_value=0,
                        )
                    stat = PlayerStat.objects.get(player_save=player_save, slug=stat_slug)
                if attr == 'max':
                    return str(stat.max_value)
                elif attr == 'min':
                    return str(stat.min_value)
                elif attr in ['current', 'value']:
                    return str(stat.current_value)
                else:
                    return "error"
            else:
                slug = full
                if is_preview:
                    return "0"
                try:
                    stat = PlayerStat.objects.get(player_save=player_save, slug=slug)
                except PlayerStat.DoesNotExist:
                    # Create PlayerStat if it doesn't exist
                    try:
                        story_stat = player_save.story.storystat_set.get(stat__slug=slug)
                        PlayerStat.objects.create(
                            player_save=player_save,
                            slug=slug,
                            name=story_stat.stat.name,
                            min_value=story_stat.stat.min_value,
                            max_value=story_stat.stat.max_value,
                            starting_value=story_stat.get_starting_value(),
                            current_value=story_stat.get_starting_value(),
                        )
                    except StoryStat.DoesNotExist:
                        # Fallback: create with defaults
                        PlayerStat.objects.create(
                            player_save=player_save,
                            slug=slug,
                            name=slug.replace('_', ' ').title(),
                            min_value=0,
                            max_value=100,
                            starting_value=0,
                            current_value=0,
                        )
                    stat = PlayerStat.objects.get(player_save=player_save, slug=slug)
                return str(stat.current_value)
        else:
            return str(var_dict.get(key, ''))

    content = re.sub(r'<(\w+(?:\.\w+)*)>', lambda m: get_placeholder_value(m.group(1)), content)
    return content


def get_value(key, player_save, var_dict):
    """Get the value of a key, handling stat.*, global.*, and page vars."""
    if key.startswith('stat.'):
        parts = key[5:].split('.')
        slug = parts[0]
        attr = parts[1] if len(parts) > 1 else 'current'
        try:
            stat = PlayerStat.objects.get(player_save=player_save, slug=slug)
        except PlayerStat.DoesNotExist:
            # Create PlayerStat if it doesn't exist
            try:
                story_stat = player_save.story.storystat_set.get(stat__slug=slug)
                PlayerStat.objects.create(
                    player_save=player_save,
                    slug=slug,
                    name=story_stat.stat.name,
                    min_value=story_stat.stat.min_value,
                    max_value=story_stat.stat.max_value,
                    starting_value=story_stat.get_starting_value(),
                    current_value=story_stat.get_starting_value(),
                )
            except StoryStat.DoesNotExist:
                # Fallback: create with defaults
                PlayerStat.objects.create(
                    player_save=player_save,
                    slug=slug,
                    name=slug.replace('_', ' ').title(),
                    min_value=0,
                    max_value=100,
                    starting_value=0,
                    current_value=0,
                )
            stat = PlayerStat.objects.get(player_save=player_save, slug=slug)
        if attr == 'max':
            return stat.max_value
        elif attr == 'min':
            return stat.min_value
        elif attr == 'current':
            return stat.current_value
        else:
            return 0
    elif key.startswith('global.'):
        var_name = key[7:]
        return var_dict.get(var_name, 0)
    else:
        # Try number
        try:
            return float(key)
        except ValueError:
            return var_dict.get(key, 0)


def evaluate_expression(expr, player_save, page_vars, global_vars, is_preview=False):
    """Evaluate a simple expression with stat lookups and arithmetic."""
    # Replace stat.* with values
    def replace_stat(match):
        path = match.group(1)
        parts = path.split('.')
        if len(parts) >= 1:
            slug = parts[0]
            attr = parts[1] if len(parts) > 1 else 'current'
            if is_preview:
                # For preview, return default 0 without creating
                return '0'
            try:
                stat = PlayerStat.objects.get(player_save=player_save, slug=slug)
            except PlayerStat.DoesNotExist:
                # Create PlayerStat if it doesn't exist
                try:
                    story_stat = player_save.story.storystat_set.get(stat__slug=slug)
                    PlayerStat.objects.create(
                        player_save=player_save,
                        slug=slug,
                        name=story_stat.stat.name,
                        min_value=story_stat.stat.min_value,
                        max_value=story_stat.stat.max_value,
                        starting_value=story_stat.get_starting_value(),
                        current_value=story_stat.get_starting_value(),
                    )
                except StoryStat.DoesNotExist:
                    # Fallback: create with defaults
                    PlayerStat.objects.create(
                        player_save=player_save,
                        slug=slug,
                        name=slug.replace('_', ' ').title(),
                        min_value=0,
                        max_value=100,
                        starting_value=0,
                        current_value=0,
                    )
                stat = PlayerStat.objects.get(player_save=player_save, slug=slug)
            if attr == 'max':
                val = str(stat.max_value)
            elif attr == 'min':
                val = str(stat.min_value)
            elif attr == 'current':
                val = str(stat.current_value)
            else:
                val = '0'
            return val
        return match.group(0)
    
    # Replace global.* and page vars
    expr = re.sub(r'\bstat\.(\w+(?:\.\w+)*)\b', replace_stat, expr)
    expr = re.sub(r'\bglobal\.(\w+)\b', lambda m: str(global_vars.get(m.group(1), 0)), expr)
    expr = re.sub(r'\b(\w+)\b', lambda m: str(page_vars.get(m.group(1), 0)) if m.group(1) not in ['stat', 'global'] and not re.match(r'\d+', m.group(1)) else m.group(0), expr)
    
    # Now evaluate the arithmetic expression safely
    try:
        # Use eval with restricted globals
        allowed_names = {"__builtins__": {}}
        result = eval(expr, allowed_names)
        return result
    except:
        return 0


def perform_roll(expression, var_dict):
    """Perform a roll like roll(6, damage) or toss(3, coin_flip)."""
    # Placeholder
    return 0
