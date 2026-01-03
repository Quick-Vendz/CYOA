from .models import PlayerStat
import random


def handle_battle_end(visited_page, var_dict, notifications):
    """Handle battle ending logic - remove battle state and perform cleanup."""
    if var_dict.get('victory') or var_dict.get('defeat') or visited_page.page_vars.get('victory') or visited_page.page_vars.get('defeat'):
        # Only add notification if battle was actually active
        battle_was_active = 'battle' in visited_page.page_vars
        visited_page.page_vars.pop('battle', None)
        # Clear battle-related temporary variables
        visited_page.page_vars.pop('round', None)
        visited_page.page_vars.pop('battle_mode', None)
        # Clear luck test flags
        var_dict.pop('can_test_luck_attack', None)
        var_dict.pop('can_test_luck_defense', None)
        var_dict.pop('luck_enemy_name', None)
        var_dict.pop('luck_enemy_index', None)
        if battle_was_active:
            notifications.append("Battle ended!" if var_dict.get('victory') or visited_page.page_vars.get('victory') else "Battle lost!")


def handle_attack_effect(visited_page, player_save, var_dict, notifications, enemy_index=None):
    """Handle the 'attack' effect. If enemy_index is provided, attack that specific enemy."""
    enemies = visited_page.enemies or []
    battle_mode = visited_page.page_vars.get('battle_mode', 'sequential')
    
    # Separate enemies by type
    sequential_enemies = [e for e in enemies if e.get('type') == 'sequential']
    simultaneous_enemies = [e for e in enemies if e.get('type') == 'simultaneous']
    
    # Determine which enemy to attack
    enemy = None
    if enemy_index is not None:
        # Specific enemy requested (for simultaneous battles)
        if battle_mode == 'simultaneous' or (battle_mode == 'mixture' and not sequential_enemies):
            alive_simultaneous = [e for e in simultaneous_enemies if e['current_stamina'] > 0]
            if 0 <= enemy_index < len(alive_simultaneous):
                enemy = alive_simultaneous[enemy_index]
                # Store the actual index in the enemies list for later use
                enemy_index = enemies.index(enemy)
    else:
        # Auto-select enemy based on battle mode (for sequential battles)
        if battle_mode == 'sequential' or (battle_mode == 'mixture' and sequential_enemies):
            if sequential_enemies:
                enemy = sequential_enemies[0]
                enemy_index = enemies.index(enemy)
        elif battle_mode == 'simultaneous' or (battle_mode == 'mixture' and not sequential_enemies):
            if simultaneous_enemies:
                round_num = visited_page.page_vars.get('round', 0)
                alive_simultaneous = [e for e in simultaneous_enemies if e['current_stamina'] > 0]
                if alive_simultaneous:
                    target_index = round_num % len(alive_simultaneous)
                    enemy = alive_simultaneous[target_index]
                    enemy_index = enemies.index(enemy)
    
    if enemy and enemy_index is not None:
        try:
            skill_stat = PlayerStat.objects.get(player_save=player_save, slug='skill')
            player_skill = skill_stat.current_value
        except PlayerStat.DoesNotExist:
            player_skill = 6  # default
        
        player_roll1 = random.randint(1, 6)
        player_roll2 = random.randint(1, 6)
        player_total = player_roll1 + player_roll2 + player_skill
        enemy_roll1 = random.randint(1, 6)
        enemy_roll2 = random.randint(1, 6)
        enemy_total = enemy_roll1 + enemy_roll2 + enemy['skill']
        
        if player_total > enemy_total:
            damage = 2
            enemy['current_stamina'] -= damage
            notifications.append(f"You hit the {enemy['name']} for {damage} STAMINA! (Your attack: {player_total}, Enemy attack: {enemy_total})")
            
            if enemy['current_stamina'] <= 0:
                notifications.append(f"You defeated the {enemy['name']}!")
                # Remove defeated enemy
                enemies.pop(enemy_index)
                # Check if all enemies defeated
                alive_enemies = [e for e in enemies if e['current_stamina'] > 0]
                if not alive_enemies:
                    visited_page.page_vars['victory'] = True
                    var_dict['victory'] = True
                    handle_battle_end(visited_page, var_dict, notifications)
            else:
                notifications.append(f"The {enemy['name']} has {enemy['current_stamina']} STAMINA left.")
                var_dict['can_test_luck_attack'] = True
                var_dict['luck_enemy_name'] = enemy['name']
                var_dict['luck_enemy_index'] = enemy_index
        elif enemy_total > player_total:
            damage = 2
            try:
                stamina_stat = PlayerStat.objects.get(player_save=player_save, slug='stamina')
                stamina_stat.current_value -= damage
                stamina_stat.save()
                notifications.append(f"The {enemy['name']} hits you for {damage} STAMINA! (Your attack: {player_total}, Enemy attack: {enemy_total})")
                if stamina_stat.current_value <= 0:
                    notifications.append("You are defeated!")
                    visited_page.page_vars['defeat'] = True
                    handle_battle_end(visited_page, var_dict, notifications)
                else:
                    var_dict['can_test_luck_defense'] = True
            except PlayerStat.DoesNotExist:
                notifications.append(f"The {enemy['name']} hits you, but you have no stamina stat!")
        else:
            notifications.append(f"Attack strengths are equal - no damage! (Your attack: {player_total}, Enemy attack: {enemy_total})")
        
        visited_page.enemies = enemies
        old_round = visited_page.page_vars.get('round', 0)
        new_round = old_round + 1
        visited_page.page_vars['round'] = new_round
        var_dict['round'] = new_round  # Also update var_dict for immediate use
        print(f"DEBUG: Battle round incremented from {old_round} to {new_round}")
        
        # Handle battle ending if victory or defeat was set during this attack
        handle_battle_end(visited_page, var_dict, notifications)
        
        visited_page.save()


def handle_test_luck_attack_effect(visited_page, player_save, var_dict, notifications):
    """Handle the 'test_luck_attack' effect."""
    try:
        luck_stat = PlayerStat.objects.get(player_save=player_save, slug='luck')
        if luck_stat.current_value > 0:
            luck_roll = random.randint(1, 6) + random.randint(1, 6)
            lucky = luck_roll <= luck_stat.current_value
            luck_stat.current_value -= 1
            luck_stat.save()
            enemies = visited_page.enemies or []
            luck_enemy_name = var_dict.get('luck_enemy_name')
            if enemies and luck_enemy_name:
                enemy_index = None
                for i, e in enumerate(enemies):
                    if e['name'] == luck_enemy_name:
                        enemy_index = i
                        break
            enemies = visited_page.enemies or []
            luck_enemy_index = var_dict.get('luck_enemy_index')
            if luck_enemy_index is not None and 0 <= luck_enemy_index < len(enemies):
                enemy = enemies[luck_enemy_index]
                luck_enemy_name = enemy['name']
                if lucky:
                    extra_damage = 1
                    enemy['current_stamina'] -= extra_damage
                    notifications.append(f"You test your luck and are lucky! The {luck_enemy_name} loses +{extra_damage} extra STAMINA.")
                    if enemy['current_stamina'] <= 0:
                        notifications.append(f"You defeated the {luck_enemy_name}!")
                        enemies.pop(luck_enemy_index)
                        # Check if all enemies defeated
                        alive_enemies = [e for e in enemies if e['current_stamina'] > 0]
                        if not alive_enemies:
                            visited_page.page_vars['victory'] = True
                            var_dict['victory'] = True
                            handle_battle_end(visited_page, var_dict, notifications)
                    else:
                        notifications.append(f"The {luck_enemy_name} has {enemy['current_stamina']} STAMINA left.")
                else:
                    reduced_damage = 1
                    enemy['current_stamina'] += reduced_damage
                    notifications.append(f"You test your luck and are unlucky! The damage is reduced by 1 - the {luck_enemy_name} only loses 1 STAMINA.")
                visited_page.enemies = enemies
                visited_page.save()
            var_dict.pop('can_test_luck_attack', None)
            var_dict.pop('luck_enemy_name', None)
            var_dict.pop('luck_enemy_index', None)
            
            # Handle battle ending if victory was set during luck test
            handle_battle_end(visited_page, var_dict, notifications)
            
        else:
            notifications.append("You have no luck points left!")
    except PlayerStat.DoesNotExist:
        notifications.append("You have no luck stat!")


def handle_test_luck_defense_effect(visited_page, player_save, var_dict, notifications):
    """Handle the 'test_luck_defense' effect."""
    try:
        luck_stat = PlayerStat.objects.get(player_save=player_save, slug='luck')
        if luck_stat.current_value > 0:
            luck_roll = random.randint(1, 6) + random.randint(1, 6)
            lucky = luck_roll <= luck_stat.current_value
            luck_stat.current_value -= 1
            luck_stat.save()
            try:
                stamina_stat = PlayerStat.objects.get(player_save=player_save, slug='stamina')
                if lucky:
                    stamina_stat.current_value += 1
                    stamina_stat.save()
                    notifications.append("You test your luck and are lucky! You regain 1 STAMINA.")
                else:
                    stamina_stat.current_value -= 1
                    stamina_stat.save()
                    notifications.append("You test your luck and are unlucky! You lose 1 extra STAMINA.")
                    if stamina_stat.current_value <= 0:
                        notifications.append("You are defeated!")
                        visited_page.page_vars['defeat'] = True
                        var_dict['defeat'] = True
                        handle_battle_end(visited_page, var_dict, notifications)
            except PlayerStat.DoesNotExist:
                notifications.append("You have no stamina stat!")
        else:
            notifications.append("You have no luck points left!")
        var_dict.pop('can_test_luck_defense', None)
        
        # Handle battle ending if defeat was set during luck test
        handle_battle_end(visited_page, var_dict, notifications)
        
    except PlayerStat.DoesNotExist:
        notifications.append("You have no luck stat!")


def process_battle_options(visited_page, var_dict, page):
    """Generate auto battle options for the page."""
    options = []
    if 'battle' in var_dict and visited_page.enemies and not var_dict.get('victory') and not var_dict.get('defeat'):
        enemies = visited_page.enemies or []
        battle_mode = visited_page.page_vars.get('battle_mode', 'sequential')
        
        # Separate enemies by type
        sequential_enemies = [e for e in enemies if e.get('type') == 'sequential']
        simultaneous_enemies = [e for e in enemies if e.get('type') == 'simultaneous']
        
        # Generate attack options based on battle mode
        if battle_mode == 'sequential' or (battle_mode == 'mixture' and sequential_enemies):
            # Sequential: attack the first enemy
            if sequential_enemies:
                enemy = sequential_enemies[0]
                options.append({
                    'text': f'Attack {enemy["name"].capitalize()}',
                    'next_page': page.id,
                    'effects': ['attack'],
                    'choice_id': f'auto_attack_{page.id}',
                    'is_debug': False,
                    'id': f'auto_attack_{page.id}',
                    'original_text': f'Attack {enemy["name"].capitalize()}'
                })
        elif battle_mode == 'simultaneous' or (battle_mode == 'mixture' and not sequential_enemies):
            # Simultaneous: attack any enemy - give options for each
            if simultaneous_enemies:
                alive_simultaneous = [e for e in simultaneous_enemies if e['current_stamina'] > 0]
                for i, enemy in enumerate(alive_simultaneous):
                    options.append({
                        'text': f'Attack {enemy["name"].capitalize()}',
                        'next_page': page.id,
                        'effects': [f'attack_enemy_{i}'],  # Special effect to attack specific enemy
                        'choice_id': f'auto_attack_{page.id}_{i}',
                        'is_debug': False,
                        'id': f'auto_attack_{page.id}_{i}',
                        'original_text': f'Attack {enemy["name"].capitalize()}'
                    })
        
        if var_dict.get('can_test_luck_attack'):
            options.append({
                'text': 'Test Luck on Attack',
                'next_page': page.id,
                'effects': ['test_luck_attack'],
                'choice_id': f'auto_luck_attack_{page.id}',
                'is_debug': False,
                'id': f'auto_luck_attack_{page.id}',
                'original_text': 'Test Luck on Attack'
            })
        
        if var_dict.get('can_test_luck_defense'):
            options.append({
                'text': 'Test Luck on Defense',
                'next_page': page.id,
                'effects': ['test_luck_defense'],
                'choice_id': f'auto_luck_defense_{page.id}',
                'is_debug': False,
                'id': f'auto_luck_defense_{page.id}',
                'original_text': 'Test Luck on Defense'
            })
    return options
