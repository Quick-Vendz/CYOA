/**
 * Syntax Highlighting for CYOA Content Editor
 * Provides real-time highlighting of formatting elements in textareas
 */

document.addEventListener('DOMContentLoaded', function() {
    initAllSyntaxEditors();
});

// Also listen for HTMX content swaps
document.addEventListener('htmx:afterSwap', function() {
    initAllSyntaxEditors();
});

// Also listen for HTMX after settle (when DOM is fully ready)
document.addEventListener('htmx:afterSettle', function() {
    // Double-check that all editors are properly sized
    document.querySelectorAll('.syntax-editor-container').forEach(function(container) {
        if (container.hasAttribute('data-syntax-initialized')) {
            const textarea = container.querySelector('.syntax-textarea');
            if (textarea) {
                autoResizeTextarea(textarea);
            }
        }
    });
});

// Function to initialize all syntax editors on the page
function initAllSyntaxEditors() {
    document.querySelectorAll('.syntax-editor-container').forEach(function(container) {
        // Check if already initialized
        if (!container.hasAttribute('data-syntax-initialized')) {
            initSyntaxHighlighting(container);
            container.setAttribute('data-syntax-initialized', 'true');
        }
    });
}

function initSyntaxHighlighting(container) {
    const textarea = container.querySelector('.syntax-textarea');
    const overlay = container.querySelector('.syntax-highlight-overlay');

    if (!textarea || !overlay) return;

    // Auto-resize textarea
    autoResizeTextarea(textarea);

    // Initial highlighting
    updateHighlighting(textarea, overlay);

    // Update highlighting on input
    textarea.addEventListener('input', function() {
        updateHighlighting(textarea, overlay);
        autoResizeTextarea(textarea);
    });

    // Sync scrolling
    textarea.addEventListener('scroll', function() {
        overlay.scrollTop = textarea.scrollTop;
        overlay.scrollLeft = textarea.scrollLeft;
    });

    // Handle window resize
    window.addEventListener('resize', function() {
        updateHighlighting(textarea, overlay);
    });

    // Handle tab key for indentation
    textarea.addEventListener('keydown', function(e) {
        if (e.key === 'Tab') {
            e.preventDefault();

            const start = this.selectionStart;
            const end = this.selectionEnd;

            // Insert 4 spaces for tab
            this.value = this.value.substring(0, start) + '    ' + this.value.substring(end);
            this.selectionStart = this.selectionEnd = start + 4;

            updateHighlighting(textarea, overlay);
            autoResizeTextarea(textarea);
        }
    });
}

function autoResizeTextarea(textarea) {
    // Temporarily reset height to auto and allow scrolling to measure scrollHeight
    const originalHeight = textarea.style.height;
    const originalOverflow = textarea.style.overflow;
    textarea.style.height = 'auto';
    textarea.style.overflow = 'visible';
    
    // Get the scroll height
    const scrollHeight = textarea.scrollHeight;
    const minHeight = 160; // Minimum height (roughly 10 rows)
    const buffer = 4; // Small buffer to ensure no scrolling
    const newHeight = Math.max(scrollHeight + buffer, minHeight);
    
    // Restore original styles
    textarea.style.height = originalHeight;
    textarea.style.overflow = originalOverflow;
    
    // Set the new height
    textarea.style.height = newHeight + 'px';
    
    // Also update overlay height
    const overlay = textarea.parentNode.querySelector('.syntax-highlight-overlay');
    if (overlay) {
        overlay.style.height = newHeight + 'px';
    }
}

function updateHighlighting(textarea, overlay) {
    const text = textarea.value;
    const highlighted = highlightSyntax(text);
    overlay.innerHTML = highlighted;

    // Ensure overlay matches textarea dimensions
    overlay.style.width = textarea.clientWidth + 'px';
    overlay.style.height = textarea.clientHeight + 'px';
}

function highlightSyntax(text) {
    // First, decode HTML entities that might be in the text
    text = decodeHtmlEntities(text);

    // Escape HTML characters for display
    let highlighted = escapeHtml(text);

    // Define highlighting patterns (applied to escaped text)
    const patterns = [
        // Enemy tags: [enemy: ...] and [enemies: ...]
        {
            regex: /\[(?:enemy|enemies):[^\]]+\]/g,
            replacement: function(match) {
                return '<span class="enemy-tag">' + match + '</span>';
            }
        },

        // Quote keywords: #positive>, #warning>, etc.
        {
            regex: /#(positive|success|failure|warning|info|negative|victory)&gt;(.*)$/gm,
            replacement: '<span class="quote-$1">#$1&gt;</span>$2'
        },

        // Default quotes: #>
        {
            regex: /#&gt;(.*)$/gm,
            replacement: '<span class="quote-default">#&gt;</span>$1'
        },

        // Small caps: ***text***
        {
            regex: /\*\*\*(.*?)\*\*\*/g,
            replacement: '<span class="small-caps">***$1***</span>'
        },

        // Italic: **text**
        {
            regex: /\*\*(.*?)\*\*/g,
            replacement: '<span class="italic-text">**$1**</span>'
        },

        // Bold: *text*
        {
            regex: /\*(.*?)\*/g,
            replacement: '<span class="bold-text">*$1*</span>'
        },

        // Status conditions: [success]: and [failure]: (with or without effects)
        {
            regex: /\[(success|failure)\](\(([^)]*)\))?:/g,
            replacement: function(match, status) {
                return '<span class="quote-' + status + '">' + match + '</span>';
            }
        },

        // General conditions: [condition](effect): or [condition]:
        {
            regex: /\[(?!(success|failure))([^\]]+)\](\(([^)]*)\))?:/g,
            replacement: function(match) {
                return '<span class="text-indigo-500">' + match + '</span>';
            }
        },

        // Placeholders: <variable>
        {
            regex: /&lt;(\w+)&gt;/g,
            replacement: '<span class="text-amber-500">&lt;$1&gt;</span>'
        }
    ];

    // Apply each pattern
    patterns.forEach(pattern => {
        highlighted = highlighted.replace(pattern.regex, pattern.replacement);
    });

    // Convert newlines to <br> for HTML display
    highlighted = highlighted.replace(/\n/g, '<br>');

    return highlighted;
}

function decodeHtmlEntities(text) {
    const textarea = document.createElement('textarea');
    textarea.innerHTML = text;
    return textarea.value;
}

function escapeHtml(text) {
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}

// Utility function to get cursor position for potential future enhancements
function getCursorPosition(textarea) {
    return {
        start: textarea.selectionStart,
        end: textarea.selectionEnd
    };
}

// Utility function to set cursor position
function setCursorPosition(textarea, position) {
    textarea.selectionStart = position;
    textarea.selectionEnd = position;
}