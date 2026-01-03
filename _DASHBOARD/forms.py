from django import forms
from django.utils.safestring import mark_safe
from .models import Story, Page, Option, Stat, Item
import re


class SyntaxHighlightedTextarea(forms.Textarea):
    """Textarea with syntax highlighting for CYOA content."""
    
    class Media:
        css = {'all': ('css/syntax_highlight.css',)}
        js = ('js/syntax_highlight.js',)
    
    def __init__(self, attrs=None):
        default_attrs = {
            'class': 'syntax-textarea px-3 py-1.5 block w-full border border-gray-300 rounded-md shadow-sm focus:ring-indigo-500 focus:border-indigo-500 resize-none',
            'rows': 10,
            'spellcheck': 'true',
            'oninput': "this.parentNode.parentNode.dataset.replicatedValue = this.value",
        }
        if attrs:
            default_attrs.update(attrs)
        super().__init__(default_attrs)
    
    def render(self, name, value, attrs=None, renderer=None):
        if value is None:
            value = ''
        
        # Get the rendered textarea
        textarea_html = super().render(name, value, attrs, renderer)
        
        # Wrap it with the syntax highlighting container
        # Note: This will be wrapped by grow-wrap in the template
        container_html = f'''
        <div class="syntax-editor-container" data-textarea-name="{name}">
            <div class="syntax-highlight-overlay"></div>
            {textarea_html}
        </div>
        '''
        
        return mark_safe(container_html)


def parse_effects_input(effects_input):
    """Parse comma-separated effects, ignoring commas inside parentheses."""
    if not effects_input:
        return []
    
    # Split on commas, but not commas inside parentheses
    # This regex finds commas that are not inside parentheses
    effects = []
    current_effect = ""
    paren_depth = 0
    
    for char in effects_input:
        if char == '(':
            paren_depth += 1
            current_effect += char
        elif char == ')':
            paren_depth -= 1
            current_effect += char
        elif char == ',' and paren_depth == 0:
            # Comma at top level - split here
            if current_effect.strip():
                effects.append(current_effect.strip())
            current_effect = ""
        else:
            current_effect += char
    
    # Add the last effect
    if current_effect.strip():
        effects.append(current_effect.strip())
    
    return effects

class StoryForm(forms.ModelForm):
    class Meta:
        model = Story
        fields = ['title', 'image', 'authors', 'genre', 'maturity_rating', 'difficulty_level', 'short_description', 'description']
        widgets = {
            'title': forms.TextInput(attrs={'class': 'mt-1 px-3 py-1.5 block w-full border border-gray-300 rounded-md shadow-sm focus:ring-indigo-500 focus:border-indigo-500'}),
            'authors': forms.TextInput(attrs={'class': 'mt-1 px-3 py-1.5 block w-full border border-gray-300 rounded-md shadow-sm focus:ring-indigo-500 focus:border-indigo-500'}),
            'short_description': forms.TextInput(attrs={'class': 'mt-1 px-3 py-1.5 block w-full border border-gray-300 rounded-md shadow-sm focus:ring-indigo-500 focus:border-indigo-500'}),
            'description': forms.Textarea(attrs={'class': 'mt-1 px-3 py-1.5 block w-full border border-gray-300 rounded-md shadow-sm focus:ring-indigo-500 focus:border-indigo-500', 'rows': 4}),
            'genre': forms.Select(attrs={'class': 'mt-1 px-3 py-1.5 block w-full border border-gray-300 rounded-md shadow-sm focus:ring-indigo-500 focus:border-indigo-500'}),
            'maturity_rating': forms.Select(attrs={'class': 'mt-1 px-3 py-1.5 block w-full border border-gray-300 rounded-md shadow-sm focus:ring-indigo-500 focus:border-indigo-500'}),
            'difficulty_level': forms.Select(attrs={'class': 'mt-1 px-3 py-1.5 block w-full border border-gray-300 rounded-md shadow-sm focus:ring-indigo-500 focus:border-indigo-500'}),
            'image': forms.FileInput(attrs={'class': 'mt-1 px-3 py-1.5 block w-full border border-gray-300 rounded-md shadow-sm focus:ring-indigo-500 focus:border-indigo-500'}),
        }
        

class PageForm(forms.ModelForm):
    effects_input = forms.CharField(
        required=False,
        label="Effects",
        widget=forms.TextInput(attrs={
            'class': 'mt-1 px-3 py-1.5 block w-full border border-gray-300 rounded-md shadow-sm focus:ring-indigo-500 focus:border-indigo-500',
            'placeholder': 'comma separated effects'
        })
    )

    class Meta:
        model = Page
        fields = ['title', 'content', 'effects', 'status', 'notes']
        widgets = {
            'title': forms.TextInput(attrs={'class': 'mt-1 px-3 py-1.5 block w-full border border-gray-300 rounded-md shadow-sm focus:ring-indigo-500 focus:border-indigo-500' }),
            'content': SyntaxHighlightedTextarea(),
            'effects': forms.HiddenInput(),
            'status': forms.Select(attrs={'class': 'mt-1 px-3 py-1.5 block w-full border border-gray-300 rounded-md shadow-sm focus:ring-indigo-500 focus:border-indigo-500'}),
            'notes': forms.Textarea(attrs={'class': 'mt-1 px-3 py-1.5 block w-full border border-gray-300 rounded-md shadow-sm focus:ring-indigo-500 focus:border-indigo-500', 'rows': 4}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Prepopulate effects_input from effects if editing
        if self.instance and self.instance.pk and self.instance.effects:
            self.fields['effects_input'].initial = ', '.join(str(e) for e in self.instance.effects)

    def clean(self):
        cleaned_data = super().clean()
        # Parse effects_input into effects JSONField
        effects_input = cleaned_data.get('effects_input') or self.data.get('effects_input', '')
        effects_list = parse_effects_input(effects_input)
        cleaned_data['effects'] = effects_list
        return cleaned_data

    def save(self, commit=True):
        instance = super().save(commit=False)
        # Save effects from cleaned_data
        instance.effects = self.cleaned_data.get('effects', [])
        if commit:
            instance.save()
        return instance

    def clean_title(self):
        title = self.cleaned_data.get('title')
        story = getattr(self.instance, 'story', None)
        if story and title:
            existing_page = Page.objects.filter(story=story, title=title).exclude(pk=self.instance.pk).first()
            if existing_page:
                # Add error with page ID for linking
                raise forms.ValidationError(f"A page with this title already exists. <a href='/dashboard/page/edit/{existing_page.id}/' class='text-blue-600 underline'>Go to existing page</a>")
        return title



class OptionForm(forms.ModelForm):
    NEW_PAGE_VALUE = 'NEW_PAGE'
    
    effects_input = forms.CharField(
        required=False,
        label="Effects",
        widget=forms.TextInput(attrs={
            'class': 'mt-1 px-3 py-1.5 block w-full border border-gray-300 rounded-md shadow-sm focus:ring-indigo-500 focus:border-indigo-500',
            'placeholder': 'comma separated effects'
        })
    )

    class Meta:
        model = Option
        fields = ['text', 'next_page', 'effects']
        widgets = {
            'text': forms.TextInput(attrs={'class': 'mt-1 px-3 py-1.5 block w-full border border-gray-300 rounded-md shadow-sm focus:ring-indigo-500 focus:border-indigo-500'}),
            'next_page': forms.Select(attrs={'class': 'mt-1 px-3 py-1.5 block w-full border border-gray-300 rounded-md shadow-sm focus:ring-indigo-500 focus:border-indigo-500'}),
            'effects': forms.HiddenInput(),
        }

    def __init__(self, *args, **kwargs):
        self.story = kwargs.pop('story', None)
        super().__init__(*args, **kwargs)
        # Set default text for new options
        if not self.instance.pk:
            self.fields['text'].initial = 'Continue.'
        # Convert next_page to a ChoiceField with extra option
        page_queryset = self.fields['next_page'].queryset
        page_choices = [(str(p.pk), str(p)) for p in page_queryset]
        page_choices.append((self.NEW_PAGE_VALUE, 'New Page...'))
        self.fields['next_page'] = forms.ChoiceField(
            choices=[('', '---------')] + page_choices,
            required=False,
            widget=self.fields['next_page'].widget
        )
        # Prepopulate effects_input from effects if editing
        if self.instance and self.instance.pk and self.instance.effects:
            self.fields['effects_input'].initial = ', '.join(str(e) for e in self.instance.effects)
    
    def clean_next_page(self):
        value = self.cleaned_data.get('next_page')
        if value == self.NEW_PAGE_VALUE:
            return None
        if value:
            from .models import Page
            return Page.objects.get(pk=value)
        return None

    def clean(self):
        cleaned_data = super().clean()
        next_page = cleaned_data.get('next_page')
        new_page_name = self.data.get('new_page_name')
        if not next_page and not new_page_name:
            self.add_error('next_page', "You must select a page or create a new one.")
        if next_page is None and new_page_name == '':
            self.add_error('next_page', "Please provide a name for the new page.")
        if next_page is None and new_page_name and self.story:
            from .models import Page
            existing_page = Page.objects.filter(story=self.story, title=new_page_name).first()
            if existing_page:
                self.add_error('next_page', mark_safe(f"A page with the title '{new_page_name}' already exists. <a href='#' onclick='selectExistingPage({existing_page.id}); return false;' class='text-blue-600 underline'>Select existing page</a>"))
        # Parse effects_input into effects JSONField
        effects_input = cleaned_data.get('effects_input') or self.data.get('effects_input', '')
        effects_list = parse_effects_input(effects_input)
        cleaned_data['effects'] = effects_list
        return cleaned_data

    def save(self, commit=True):
        instance = super().save(commit=False)
        next_page = self.cleaned_data.get('next_page')
        new_page_name = self.data.get('new_page_name')
        from .models import Page
        if next_page is None and new_page_name:
            story = self.story
            new_page = Page.objects.create(story=story, title=new_page_name)
            instance.next_page = new_page
        elif next_page:
            instance.next_page = next_page
        else:
            instance.next_page = None
        # Save effects from cleaned_data
        instance.effects = self.cleaned_data.get('effects', [])
        if commit:
            instance.save()
        return instance

        
class StatForm(forms.ModelForm):
    class Meta:
        model = Stat
        fields = ['category', 'name', 'slug', 'min_value', 'max_value', 'starting_value']
        widgets = {
            'category': forms.Select(attrs={'class': 'mt-1 px-3 py-1.5 block w-full border border-gray-300 rounded-md shadow-sm focus:ring-indigo-500 focus:border-indigo-500'}),
            'slug': forms.TextInput(attrs={'class': 'mt-1 px-3 py-1.5 block w-full border border-gray-300 rounded-md shadow-sm focus:ring-indigo-500 focus:border-indigo-500'}),
            'name': forms.TextInput(attrs={'class': 'mt-1 px-3 py-1.5 block w-full border border-gray-300 rounded-md shadow-sm focus:ring-indigo-500 focus:border-indigo-500'}),
            'min_value': forms.NumberInput(attrs={'class': 'mt-1 px-3 py-1.5 block w-full border border-gray-300 rounded-md shadow-sm focus:ring-indigo-500 focus:border-indigo-500'}),
            'max_value': forms.NumberInput(attrs={'class': 'mt-1 px-3 py-1.5 block w-full border border-gray-300 rounded-md shadow-sm focus:ring-indigo-500 focus:border-indigo-500'}),
            'starting_value': forms.NumberInput(attrs={'class': 'mt-1 px-3 py-1.5 block w-full border border-gray-300 rounded-md shadow-sm focus:ring-indigo-500 focus:border-indigo-500'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        instance = kwargs.get('instance', None)
        if instance and instance.pk:
            self.fields['slug'].widget.attrs.update({
                'class': 'mt-1 px-3 py-1.5 block w-full border border-gray-300 rounded-md shadow-sm bg-gray-100 text-gray-500 cursor-not-allowed focus:ring-indigo-500 focus:border-indigo-500',
                'readonly': 'readonly',
            })
        else:
            self.fields['slug'].widget.attrs.update({
                'class': 'mt-1 px-3 py-1.5 block w-full border border-gray-300 rounded-md shadow-sm focus:ring-indigo-500 focus:border-indigo-500',
            })
            
class ItemForm(forms.ModelForm):
    class Meta:
        model = Item
        fields = ['name', 'slug', 'description', 'category']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'mt-1 px-3 py-1.5 block w-full border border-gray-300 rounded-md shadow-sm focus:ring-indigo-500 focus:border-indigo-500'}),
            'slug': forms.TextInput(attrs={'class': 'mt-1 px-3 py-1.5 block w-full border border-gray-300 rounded-md shadow-sm focus:ring-indigo-500 focus:border-indigo-500'}),
            'category': forms.Select(attrs={'class': 'mt-1 px-3 py-1.5 block w-full border border-gray-300 rounded-md shadow-sm focus:ring-indigo-500 focus:border-indigo-500'}),
            'description': forms.Textarea(attrs={'class': 'mt-1 px-3 py-1.5 block w-full border border-gray-300 rounded-md shadow-sm focus:ring-indigo-500 focus:border-indigo-500', 'rows': 4}),
        }
    
    def clean_slug(self):
        slug = self.cleaned_data['slug']
        user = getattr(self, 'user', None)
        print(f"Validating item name: {slug} for user: {user}")
        if user and user.username != 'admin' and not slug.startswith('_'):
            raise forms.ValidationError("Custom items must start with an underscore.")
        return slug