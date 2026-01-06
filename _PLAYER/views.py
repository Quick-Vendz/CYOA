from django.shortcuts import render, redirect, get_object_or_404
from django.http import JsonResponse
from _DASHBOARD.models import Story, Page, Option
from .models import PlayerSave, VisitedPage, PlayerStat, PlayerItem
from .content_processor import process_page_content
from .data_processor import process_data
from .options_processor import process_options
from .battle_processor import (
    handle_attack_effect,
    handle_test_luck_attack_effect,
    handle_test_luck_defense_effect,
    process_battle_options,
    handle_battle_end
)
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
- entry: Automatically set to true on first visit, false on return visits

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
- Entry conditions: [entry]: text - Shows text only on first visit to page
- Return conditions: [!entry]: text - Shows text only on return visits to page
  Examples: [success]: You succeed!, [entry]: Welcome to this page!, [!entry]: Welcome back!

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
- Entry conditions: [entry]: Option Text - Shows option only on first visit
- Return conditions: [!entry]: Option Text - Shows option only on return visits
  Examples: [success]: Continue, [entry]: Read the room, [!entry]: Continue exploring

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


def apply_effects(effects, var_dict, player_save, visited_page):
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
            # toss() - return "heads" or "tails", set toss to 0 or 1, and set 'heads' or 'tails' to True
            is_heads = random.choice([True, False])
            result = "heads" if is_heads else "tails"
            toss_value = 1 if is_heads else 0
            visited_page.page_vars['toss'] = toss_value
            if var_name:
                visited_page.page_vars[var_name] = toss_value
            visited_page.page_vars[result] = True  # set 'heads' or 'tails' to True
        else:
            # toss(num_coins) - return number of heads, set toss to number of heads
            if num_coins == 1:
                result = 1 if random.choice([True, False]) else 0
            else:
                result = sum(1 for _ in range(num_coins) if random.choice([True, False]))
            visited_page.page_vars['toss'] = result
            if var_name:
                visited_page.page_vars[var_name] = result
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
            # Create new stat with default value
            stat = PlayerStat.objects.create(
                player_save=player_save,
                slug=name,
                name=name,
                current_value=0,
                starting_value=0,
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
        # Don't override reserved function names with page variables
        reserved_names = set(allowed_names.keys())
        for key in page_vars:
            if key not in reserved_names:
                globals_dict[key] = page_vars[key]  # actual values for other uses
        return eval(expr, globals_dict)
    
    for effect in effects:
        effect = effect.strip()
        
        # Handle attack effects
        if effect == 'attack':
            handle_attack_effect(visited_page, player_save, var_dict, notifications)
            updated = True
            continue
        
        # Handle specific enemy attack effects (for simultaneous battles)
        if effect.startswith('attack_enemy_'):
            try:
                enemy_index = int(effect.split('attack_enemy_')[1])
                handle_attack_effect(visited_page, player_save, var_dict, notifications, enemy_index=enemy_index)
                updated = True
                continue
            except (ValueError, IndexError):
                # Invalid enemy index, ignore
                continue
        
        # Handle test_luck_attack
        if effect == 'test_luck_attack':
            handle_test_luck_attack_effect(visited_page, player_save, var_dict, notifications)
            updated = True
            continue
        
        # Handle test_luck_defense
        if effect == 'test_luck_defense':
            handle_test_luck_defense_effect(visited_page, player_save, var_dict, notifications)
            updated = True
            continue
        
        # Handle variable removal (effects starting with -)
        if effect.startswith('-'):
            var_to_remove = effect[1:]  # Remove the - prefix
            if var_to_remove.startswith('global.'):
                var_name = var_to_remove[7:]  # Remove 'global.' prefix
                old_value = player_save.global_vars.pop(var_name, 'not set')
                notifications.append(f"🌍 {var_name} removed (was {old_value})")
                updated = True
            else:
                old_value = visited_page.page_vars.pop(var_to_remove, 'not set')
                notifications.append(f"📄 {var_to_remove} removed (was {old_value})")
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
            elif left.startswith('item.'):
                # Item effects: item.item_name or item.item_name=quantity
                item_name = left[5:]  # Remove 'item.' prefix
                if '=' in effect:
                    # item.item_name=quantity
                    quantity = value
                else:
                    # item.item_name (add 1)
                    quantity = 1
                
                # Store items in global_vars like inventory
                current_quantity = player_save.global_vars.get(f'item.{item_name}', 0)
                player_save.global_vars[f'item.{item_name}'] = current_quantity + quantity
                notifications.append(f"🎒 {item_name} +{quantity} (was {current_quantity}, now {current_quantity + quantity})")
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
                    elif effect.startswith('item.'):
                        item_name = effect[5:]  # Remove 'item.' prefix
                        # Store items in global_vars like inventory
                        current_quantity = player_save.global_vars.get(f'item.{item_name}', 0)
                        player_save.global_vars[f'item.{item_name}'] = current_quantity + 1
                        notifications.append(f"🎒 {item_name} +1 (was {current_quantity}, now {current_quantity + 1})")
                        updated = True
                    else:
                        visited_page.page_vars[effect] = True
                        var_dict[effect] = True  # Update var_dict too
                        notifications.append(f"✨ {effect} activated")
                    updated = True
    
    # Handle battle ending if victory or defeat was set
    handle_battle_end(visited_page, var_dict, notifications)
    
    if notifications:
        visited_page.page_vars['notifications'] = notifications
    
    if updated:
        player_save.save()
        visited_page.save()


def choose_option(request, story_id, choice_id):
    story = get_object_or_404(Story, id=story_id)
    
    # Handle auto-generated battle options
    if str(choice_id).startswith('auto_'):
        player_save = get_object_or_404(PlayerSave, user=request.user, story=story)
        page = None  # Will determine from choice_id
        if '_attack_' in str(choice_id):
            # Handle both old format (auto_attack_{page_id}) and new format (auto_attack_{page_id}_{enemy_index})
            parts = str(choice_id).split('_attack_')[1].split('_')
            page_id = parts[0]
            if len(parts) > 1:
                # New format with enemy index
                enemy_index = int(parts[1])
                effects = [f'attack_enemy_{enemy_index}']
            else:
                # Old format
                effects = ['attack']
        elif '_luck_attack_' in str(choice_id):
            effects = ['test_luck_attack']
            page_id = str(choice_id).split('_luck_attack_')[1]
        elif '_luck_defense_' in str(choice_id):
            effects = ['test_luck_defense']
            page_id = str(choice_id).split('_luck_defense_')[1]
        else:
            effects = []
            page_id = None
        
        if page_id:
            page = get_object_or_404(Page, id=page_id, story=story)
            visited_page = get_object_or_404(VisitedPage, player_save=player_save, page=page)
            
            # Ensure page_vars is a dict
            if not isinstance(visited_page.page_vars, dict):
                visited_page.page_vars = {}
                visited_page.save()
            
            # Merge vars
            var_dict = {**player_save.global_vars, **visited_page.page_vars}
            
            # Add current stat values from PlayerStat models
            from .models import PlayerStat
            player_stats = PlayerStat.objects.filter(player_save=player_save)
            for stat in player_stats:
                var_dict[f'stat.{stat.slug}'] = stat.current_value
            
            # Apply effects
            apply_effects(effects, var_dict, player_save, visited_page)
            visited_page.save()
            
            # Always redirect to the page
            return redirect('page_detail', story_id=story_id, page_id=page_id)
        else:
            return redirect('story_detail', story_id=story_id)
    
    # Normal option handling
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
    var_dict = {**player_save.global_vars, **visited_page.page_vars}
    
    # Add current stat values from PlayerStat models
    from .models import PlayerStat
    player_stats = PlayerStat.objects.filter(player_save=player_save)
    for stat in player_stats:
        var_dict[f'stat.{stat.slug}'] = stat.current_value
    
    # Apply effects
    apply_effects(choice.effects or [], var_dict, player_save, visited_page)
    visited_page.save()
    
    # Get next page
    next_page = choice.next_page
    
    # Always redirect to next page for consistency
    next_page_id = choice.next_page.id
    return redirect('page_detail', story_id=story_id, page_id=next_page_id)


def page_detail(request, story_id, page_id):
    story = get_object_or_404(Story, id=story_id)
    page = get_object_or_404(Page, id=page_id, story=story)
    choices = Option.objects.filter(page=page).order_by('sort_order')
    
    # Check if this is a preview request - delete existing save if so
    is_preview = request.GET.get('preview') == '1'
    if is_preview:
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
            defaults={'name': 'Skill', 'current_value': 12, 'max_value': 12, 'min_value': 1, 'starting_value': 12}
        )
        PlayerStat.objects.get_or_create(
            player_save=player_save,
            slug='stamina',
            defaults={'name': 'Stamina', 'current_value': 24, 'max_value': 24, 'min_value': 0, 'starting_value': 24}
        )
        PlayerStat.objects.get_or_create(
            player_save=player_save,
            slug='luck',
            defaults={'name': 'Luck', 'current_value': 12, 'max_value': 12, 'min_value': 0, 'starting_value': 12}
        )
        PlayerStat.objects.get_or_create(
            player_save=player_save,
            slug='fear',
            defaults={'name': 'Fear', 'current_value': 0, 'max_value': 10, 'min_value': 0, 'starting_value': 0}
        )
        
    # Get or create visited page
    visited_page, created = VisitedPage.objects.get_or_create(
        player_save=player_save,
        page=page
    )
    
    # # Ensure page_vars is a dict (migrate old list data)
    # if not isinstance(visited_page.page_vars, dict):
    #     visited_page.page_vars = {}
    #     visited_page.save()
    
    # Apply page effects if not initialized
    if created or not visited_page.page_vars.get('initialized', False):
        # Create basic var_dict for page initialization
        var_dict = {**player_save.global_vars, **visited_page.page_vars}
        apply_effects(page.effects, var_dict, player_save, visited_page)
        visited_page.page_vars['initialized'] = True
        visited_page.page_vars['entry'] = True  # First time visiting this page
        visited_page.save()
    else:
        visited_page.page_vars['entry'] = False  # Returning to this page
        visited_page.save()
    
    # Merge vars: page_vars take precedence
    var_dict = {**player_save.global_vars, **visited_page.page_vars}
    
    if is_preview:
        if player_save.global_vars.get('debug', False):
            # Use debug starting values
            var_dict['stat.skill'] = 12
            var_dict['stat.stamina'] = 24
            var_dict['stat.luck'] = 12
            var_dict['stat.fear'] = 0
        else:
            # For preview, use story stat starting values
            for story_stat in story.storystat_set.all():
                var_dict[f'stat.{story_stat.stat.slug}'] = story_stat.get_starting_value()
    else:
        # Add current stat values from PlayerStat models
        from .models import PlayerStat
        player_stats = PlayerStat.objects.filter(player_save=player_save)
        for stat in player_stats:
            var_dict[f'stat.{stat.slug}'] = stat.current_value
    
    defeat = var_dict.get('defeat', False)
    
    # Get notifications before processing content (for enemy tag replacement)
    notifications = var_dict.get('notifications', [])
    
    # Process content and options
    processed_content = process_data(page.content, choices, var_dict, player_save, visited_page, is_preview)
    # Update var_dict to reflect any changes from page effects
    var_dict = {**player_save.global_vars, **visited_page.page_vars}
    # Re-add stat values after update
    if is_preview:
        if player_save.global_vars.get('debug', False):
            var_dict['stat.skill'] = 12
            var_dict['stat.stamina'] = 24
            var_dict['stat.luck'] = 12
            var_dict['stat.fear'] = 0
        else:
            for story_stat in story.storystat_set.all():
                var_dict[f'stat.{story_stat.stat.slug}'] = story_stat.get_starting_value()
    else:
        for stat in player_stats:
            var_dict[f'stat.{stat.slug}'] = stat.current_value
    processed_content = process_page_content(processed_content, var_dict, player_save, visited_page, defeat=defeat, notifications=notifications, is_preview=is_preview)
    processed_options = process_options(choices, var_dict, player_save, visited_page, is_preview)
    
    # Add auto battle options if in battle
    battle_options = process_battle_options(visited_page, var_dict, page)
    processed_options = battle_options + processed_options
    
    # Debug: ensure content is not empty
    if not processed_content.strip():
        processed_content = '<p class="indent-8">This page appears to have no content. Raw content: "' + str(page.content) + '"</p>'
    
    if defeat:
        processed_options = []
    
    # Clear notifications after processing (they've been inserted into content)
    if notifications:
        visited_page.page_vars.pop('notifications', None)
        visited_page.save()
    
    # Debug navigation
    previous_page = None
    next_page = None
    if player_save.global_vars.get('debug', False):
        pages = list(Page.objects.filter(story=story).order_by('title').values_list('id', flat=True))
        try:
            current_index = pages.index(page.id)
            if current_index > 0:
                previous_page = pages[current_index - 1]
            if current_index < len(pages) - 1:
                next_page = pages[current_index + 1]
        except ValueError:
            pass  # Page not in list, skip navigation
    
    context = {
        'story': story,
        'page': page,
        'processed_content': processed_content,
        'processed_options': processed_options,
        'var_dict': var_dict,  # For debugging
        'visited_page': visited_page,  # For debug info
        'player_save': player_save,  # For debug info
        'player_stats': list(player_save.playerstat_set.all()),  # PlayerStat objects
        'global_vars': player_save.global_vars,
        'page_vars': visited_page.page_vars,
        'previous_page': previous_page,
        'next_page': next_page,
    }
    return render(request, '_PLAYER/initial-templates/page_detail.html', context)
