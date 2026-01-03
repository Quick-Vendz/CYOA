# Copilot Instructions for CYOA Project

## Architecture Overview
This is a Django-based web application for creating and playing Choose Your Own Adventure (CYOA) stories. Key components:
- **Apps**: _ACCOUNTS (user auth with CustomUser), _CORE (project settings), _DASHBOARD (story editing interface), _PLAYER (story playback with complex game logic).
- **Data Model**: Stories contain Pages linked by Options; Options apply Effects (JSON dicts) to player Stats/Items. Narrative text stored in `__stories/` files (e.g., `house_of_horrors.txt`), parsed into DB models via `python manage.py import_story <filepath> --force`.
- **Flow**: Dashboard creates/edits stories; Player navigates pages via options, with stat/item changes applied to session-based player state (PlayerSave, PlayerStat, PlayerItem models).
- **Frontend**: HTMX for dynamic updates, Tailwind CSS (watch with `npm run watch`), minimal JS in `static/js/`.

## Critical Workflows
- **Run Server**: `python manage.py runserver` (starts dev server on port 8000).
- **Database Management**: `python manage.py makemigrations` (create migrations), `python manage.py migrate` (apply). Use `python manage.py shell` for interactive queries, e.g., `from _DASHBOARD.models import Page; Page.objects.get(id=482).option_set.all().order_by('sort_order')`.
- **Import Stories**: `python manage.py import_story __stories/journey_under_the_sea --force` (parses [number] sections into Pages/Options; reformat other formats with `scripts/reformat_story.py` first).
- **Debugging**: Check models in shell; view templates in `_DASHBOARD/templates/_DASHBOARD/`; static assets in `static/`. Player logic in `_PLAYER/views.py` and processors (content_processor.py, data_processor.py, etc.).

## Project-Specific Conventions
- **Model Naming**: Prefix internal apps with `_`; use `sort_order` (int) for ordering options/pages; `effects` (JSONField) for stat/item modifications, e.g., `{"stamina": -1, "luck": 1}` or complex expressions with functions like `roll(6)`.
- **File Structure**: Templates in `app/templates/app_name/`; static files organized by type (css/, js/, images/); stories in `__stories/` as plain text with numbered sections ([1] or (1)).
- **Effects Pattern**: Options' effects are dicts applied to player stats/items via processors; support variables (page/global), conditions, battles (Skill/Stamina rolls), luck tests.
- **Story Parsing**: Text files contain narrative; parse into Page/Option models via regex for sections and "turn to page X" links.
- **Player State**: Session-based with PlayerSave; stats/items from global Stat/Item models instantiated per player.
- **Battle System**: Supports three battle types: sequential ([enemy: ogre(5,5)]: one at a time), simultaneous ([enemies: ogre(6,7), warlock(11,19)]: alternating attacks), mixture (both types, sequential first then simultaneous). Victory var set when all enemies defeated.

## Integration Points
- **Frontend**: Tailwind CSS (via `tailwind.config.js`); HTMX for AJAX updates without full page reloads.
- **Dependencies**: Django ORM for data; no external APIs; media uploads to `media/story_images/`.
- **Cross-Component**: Dashboard views create stories; Player views render pages/options with effects applied to session state; processors handle complex logic like battles and variable evaluation.
Reference: `_DASHBOARD/models.py`, `_DASHBOARD/views/editing_views.py`, `__stories/house_of_horrors.txt`.