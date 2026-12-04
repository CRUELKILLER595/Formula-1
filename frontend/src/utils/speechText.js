/** Convert assistant Markdown into clean text for speech engines.
 * Emoji glyphs are removed instead of being verbalized by TTS (e.g. "rocket").
 */
export function toSpeechText(value) {
    let text = String(value || '').replace(/\r\n?/g, '\n');

    // Keep link labels, but never read URLs aloud.
    text = text
        .replace(/!\[([^\]]*)\]\([^)]*\)/g, '$1')
        .replace(/\[([^\]]+)\]\(https?:\/\/[^)]+\)/g, '$1')
        .replace(/https?:\/\/\S+/g, ' ');

    // Code blocks, HTML tags, citation markers and Markdown decoration.
    text = text
        .replace(/```[\s\S]*?```/g, ' ')
        .replace(/<[^>]*>/g, ' ')
        .replace(/\[(?:S\d+(?:\s*[-–,]\s*S?\d+)*)(?:\s*,\s*S\d+)*\]/gi, ' ')
        .replace(/^\s{0,3}#{1,6}\s*/gm, '')
        .replace(/^\s*(?:[-*+]|\d+[.)])\s+/gm, '')
        .replace(/\*\*|__|~~|[*_`]/g, ' ')
        .replace(/[|]/g, '. ');

    // Remove emoji glyphs and their joiners/variation selectors. Keep normal
    // punctuation, mathematical signs and language-specific characters.
    try {
        text = text.replace(/[\p{Extended_Pictographic}\p{Emoji_Presentation}\p{Regional_Indicator}\uFE0F\u200D\u20E3]/gu, ' ');
    } catch {
        // Fallback for older JS engines without Unicode property escapes.
        text = text.replace(/[\u{1F000}-\u{1FAFF}\u{2600}-\u{27BF}]/gu, ' ');
    }

    return text
        .replace(/[\t ]+/g, ' ')
        .replace(/\s*\n\s*/g, '. ')
        .replace(/([.!?])\s*\1+/g, '$1')
        .replace(/\s+([,.;:!?])/g, '$1')
        .replace(/([,;:])(?=\S)/g, '$1 ')
        .replace(/\s{2,}/g, ' ')
        .trim();
}
