/**
 * renderer.js — KaTeX math rendering helper
 *
 * Parses text containing:
 *   - $$...$$ for block (display) math
 *   - $...$  for inline math
 *
 * Returns HTML with KaTeX-rendered spans.
 */

const Renderer = (() => {

    /**
     * Render a string that may contain inline ($...$) and block ($$...$$)
     * LaTeX expressions. Returns an HTML string.
     */
    function renderMath(text) {
        if (!text) return '';

        // First, handle block math: $$...$$
        let html = text.replace(/\$\$([\s\S]+?)\$\$/g, (match, latex) => {
            return renderKaTeX(latex.trim(), true);
        });

        // Then, handle inline math: $...$
        // Negative lookbehind for $ to avoid matching already-processed $$
        html = html.replace(/(?<!\$)\$(?!\$)(.+?)(?<!\$)\$(?!\$)/g, (match, latex) => {
            return renderKaTeX(latex.trim(), false);
        });

        // Wrap plain-text lines in <p> tags for better spacing
        // Split by double newlines for paragraphs
        const parts = html.split(/\n\n+/);
        if (parts.length > 1) {
            html = parts.map(p => `<p>${p.trim()}</p>`).join('');
        }

        // Single newlines → <br>
        html = html.replace(/\n/g, '<br>');

        return html;
    }

    /**
     * Render a single LaTeX expression using KaTeX.
     * Falls back gracefully on errors (renders raw text in red).
     */
    function renderKaTeX(latex, displayMode) {
        try {
            return katex.renderToString(latex, {
                displayMode: displayMode,
                throwOnError: false,
                errorColor: '#e74c3c',
                strict: false,
            });
        } catch (e) {
            // Fallback: show raw LaTeX in red
            const escaped = escapeHtml(latex);
            return `<span style="color: var(--danger); font-family: monospace;">${escaped}</span>`;
        }
    }

    /**
     * Escape HTML special characters.
     */
    function escapeHtml(str) {
        const div = document.createElement('div');
        div.textContent = str;
        return div.innerHTML;
    }

    return { renderMath };
})();
