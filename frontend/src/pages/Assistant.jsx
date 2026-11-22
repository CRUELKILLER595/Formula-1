
import { useEffect, useRef, useState } from 'react';
import './Assistant.css';

const configuredApiBase = import.meta.env.VITE_API_BASE_URL;
const API_BASE = (
    configuredApiBase !== undefined
        ? configuredApiBase
        : (import.meta.env.DEV ? 'http://127.0.0.1:5000' : '')
).replace(/\/$/, '');

const SUGGESTED_QUESTIONS = [
    'What is Max Verstappen\'s current ELO rating?',
    'Compare Max Verstappen and Lando Norris.',
    'Summarize Red Bull Racing.',
    'What happened in the 2026 Formula 1 season?',
    'Explain how the ELO rating system works.',
    'Tell me about the latest indexed F1 news.'
];


// ---------------------------------------------------------
// INLINE MARKDOWN RENDERER
// Supports bold, italic, inline code and HTTP(S) links.
// ---------------------------------------------------------

function renderInlineMarkdown(text, keyPrefix) {
    const pattern =
        /(\*\*[^*]+\*\*|__[^_]+__|`[^`]+`|\*[^*\n]+\*|_[^_\n]+_|\[[^\]]+\]\(https?:\/\/[^)\s]+\))/g;

    return String(text).split(pattern).map((part, index) => {
        const key = `${keyPrefix}-${index}`;

        if (!part) return null;

        const linkMatch = part.match(
            /^\[([^\]]+)\]\((https?:\/\/[^)\s]+)\)$/
        );

        if (linkMatch) {
            return (
                <a
                    key={key}
                    href={linkMatch[2]}
                    target="_blank"
                    rel="noopener noreferrer"
                >
                    {linkMatch[1]}
                </a>
            );
        }

        if (
            (part.startsWith('**') && part.endsWith('**')) ||
            (part.startsWith('__') && part.endsWith('__'))
        ) {
            return (
                <strong key={key}>
                    {part.slice(2, -2)}
                </strong>
            );
        }

        if (
            part.startsWith('`') &&
            part.endsWith('`')
        ) {
            return (
                <code key={key}>
                    {part.slice(1, -1)}
                </code>
            );
        }

        if (
            (part.startsWith('*') && part.endsWith('*')) ||
            (part.startsWith('_') && part.endsWith('_'))
        ) {
            return (
                <em key={key}>
                    {part.slice(1, -1)}
                </em>
            );
        }

        return part;
    });
}


// ---------------------------------------------------------
// BLOCK MARKDOWN RENDERER
// Supports headings, paragraphs, lists, code and dividers.
// ---------------------------------------------------------

function MarkdownContent({ text }) {
    if (!text) return null;

    const lines = String(text)
        .replace(/\r\n?/g, '\n')
        .split('\n');

    const blocks = [];

    let paragraph = [];
    let listItems = [];
    let listType = null;
    let codeLines = [];
    let inCode = false;
    let codeLanguage = '';

    function flushParagraph() {
        if (paragraph.length) {
            blocks.push({
                type: 'paragraph',
                text: paragraph.join(' ').trim()
            });

            paragraph = [];
        }
    }

    function flushList() {
        if (listItems.length) {
            blocks.push({
                type: listType,
                items: [...listItems]
            });

            listItems = [];
            listType = null;
        }
    }

    function flushAll() {
        flushParagraph();
        flushList();
    }

    lines.forEach((line) => {
        const trimmed = line.trim();

        // Code block handling.
        if (trimmed.startsWith('```')) {
            flushAll();

            if (!inCode) {
                inCode = true;
                codeLanguage = trimmed.slice(3).trim();
                codeLines = [];
            } else {
                blocks.push({
                    type: 'code',
                    language: codeLanguage,
                    text: codeLines.join('\n')
                });

                inCode = false;
                codeLanguage = '';
                codeLines = [];
            }

            return;
        }

        if (inCode) {
            codeLines.push(line);
            return;
        }

        // Empty line.
        if (!trimmed) {
            flushAll();
            return;
        }

        // Markdown heading.
        const headingMatch = trimmed.match(/^(#{1,3})\s+(.+)$/);

        if (headingMatch) {
            flushAll();

            blocks.push({
                type: 'heading',
                level: headingMatch[1].length,
                text: headingMatch[2]
            });

            return;
        }

        // Horizontal divider.
        if (/^([-*_]\s*){3,}$/.test(trimmed)) {
            flushAll();
            blocks.push({ type: 'divider' });
            return;
        }

        // Unordered list.
        const unorderedMatch = trimmed.match(/^[-*+]\s+(.+)$/);

        if (unorderedMatch) {
            flushParagraph();

            if (listType !== 'unordered') {
                flushList();
                listType = 'unordered';
            }

            listItems.push(unorderedMatch[1]);
            return;
        }

        // Ordered list.
        const orderedMatch = trimmed.match(/^\d+[.)]\s+(.+)$/);

        if (orderedMatch) {
            flushParagraph();

            if (listType !== 'ordered') {
                flushList();
                listType = 'ordered';
            }

            listItems.push(orderedMatch[1]);
            return;
        }

        // Blockquote.
        if (trimmed.startsWith('>')) {
            flushAll();

            blocks.push({
                type: 'blockquote',
                text: trimmed.replace(/^>\s?/, '')
            });

            return;
        }

        flushList();
        paragraph.push(trimmed);
    });

    flushAll();

    // Preserve an unfinished code block gracefully.
    if (inCode) {
        blocks.push({
            type: 'code',
            language: codeLanguage,
            text: codeLines.join('\n')
        });
    }

    return (
        <div className="assistant-markdown">
            {blocks.map((block, index) => {
                const key = `block-${index}`;

                if (block.type === 'heading') {
                    const content = renderInlineMarkdown(
                        block.text,
                        key
                    );

                    if (block.level === 1) {
                        return <h2 key={key}>{content}</h2>;
                    }

                    if (block.level === 2) {
                        return <h3 key={key}>{content}</h3>;
                    }

                    return <h4 key={key}>{content}</h4>;
                }

                if (block.type === 'paragraph') {
                    return (
                        <p key={key}>
                            {renderInlineMarkdown(block.text, key)}
                        </p>
                    );
                }

                if (block.type === 'unordered') {
                    return (
                        <ul key={key}>
                            {block.items.map((item, itemIndex) => (
                                <li key={`${key}-${itemIndex}`}>
                                    {renderInlineMarkdown(
                                        item,
                                        `${key}-${itemIndex}`
                                    )}
                                </li>
                            ))}
                        </ul>
                    );
                }

                if (block.type === 'ordered') {
                    return (
                        <ol key={key}>
                            {block.items.map((item, itemIndex) => (
                                <li key={`${key}-${itemIndex}`}>
                                    {renderInlineMarkdown(
                                        item,
                                        `${key}-${itemIndex}`
                                    )}
                                </li>
                            ))}
                        </ol>
                    );
                }

                if (block.type === 'code') {
                    return (
                        <pre key={key}>
                            <code>{block.text}</code>
                        </pre>
                    );
                }

                if (block.type === 'blockquote') {
                    return (
                        <blockquote key={key}>
                            {renderInlineMarkdown(block.text, key)}
                        </blockquote>
                    );
                }

                if (block.type === 'divider') {
                    return <hr key={key} />;
                }

                return null;
            })}
        </div>
    );
}


// ---------------------------------------------------------
// SOURCE CARD
// ---------------------------------------------------------

function SourceList({ sources }) {
    if (!sources?.length) return null;

    return (
        <details className="assistant-sources">
            <summary>
                Sources ({sources.length})
            </summary>

            <ul>
                {sources.map((source, index) => {
                    const url =
                        source?.metadata?.url ||
                        source?.metadata?.link ||
                        source?.url;

                    const safeUrl =
                        typeof url === 'string' &&
                        /^https?:\/\//i.test(url)
                            ? url
                            : null;

                    return (
                        <li key={source.id || index}>
                            <span className="source-id">
                                [{source.id || index + 1}]
                            </span>

                            <span className="source-description">
                                {source.collection || 'F1 Data'}
                                {': '}
                                {source.label || 'Indexed record'}
                            </span>

                            {safeUrl && (
                                <a
                                    href={safeUrl}
                                    target="_blank"
                                    rel="noopener noreferrer"
                                >
                                    Open source ↗
                                </a>
                            )}
                        </li>
                    );
                })}
            </ul>
        </details>
    );
}


// ---------------------------------------------------------
// MAIN ASSISTANT COMPONENT
// ---------------------------------------------------------

export default function Assistant() {

    const [messages, setMessages] = useState([
        {
            role: 'assistant',
            text: 'Welcome to F1 Intelligence. Ask me about drivers, teams, circuits, race results, ELO ratings, standings, schedules or Formula 1 news.'
        }
    ]);

    const [input, setInput] = useState('');
    const [loading, setLoading] = useState(false);
    const [error, setError] = useState('');
    const [failedQuestion, setFailedQuestion] = useState('');

    const transcriptRef = useRef(null);

    // Automatically scroll to the latest message.
    useEffect(() => {
        const transcript = transcriptRef.current;

        if (transcript) {
            transcript.scrollTo({
                top: transcript.scrollHeight,
                behavior: 'smooth'
            });
        }
    }, [messages, loading]);

    // -----------------------------------------------------
    // SEND MESSAGE
    // -----------------------------------------------------

    async function submitQuestion(question, isRetry = false) {

        const cleanQuestion = question.trim();

        if (!cleanQuestion || loading) return;

        if (cleanQuestion.length > 1200) {
            setError('Your question exceeds the 1200-character limit.');
            return;
        }

        if (!isRetry) {
            setMessages((current) => [
                ...current,
                {
                    role: 'user',
                    text: cleanQuestion
                }
            ]);
        }

        setInput('');
        setError('');
        setFailedQuestion('');
        setLoading(true);

        const controller = new AbortController();

        const timeoutId = window.setTimeout(() => {
            controller.abort();
        }, 60000);

        try {
            // The current question is sent separately as `query`. On a retry,
            // remove its already-rendered failed user turn from history so it
            // is not included twice in the model context.
            const conversationHistory = messages.slice(1);
            if (
                isRetry &&
                conversationHistory.length &&
                conversationHistory[conversationHistory.length - 1].role === 'user' &&
                conversationHistory[conversationHistory.length - 1].text === cleanQuestion
            ) {
                conversationHistory.pop();
            }

            const response = await fetch(
                `${API_BASE}/api/ai/chat`,
                {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json'
                    },
                    body: JSON.stringify({
                        query: cleanQuestion,
                        limit: 4,
                        history: conversationHistory.slice(-12).map((item) => ({
                            role: item.role,
                            content: item.text
                        }))
                    }),
                    signal: controller.signal
                }
            );

            const data = await response.json().catch(() => ({}));

            if (!response.ok || !data.success) {
                const requestError = new Error(
                    data.message || `Assistant request failed (${response.status}).`
                );

                requestError.status = response.status;
                throw requestError;
            }

            setMessages((current) => [
                ...current,
                {
                    role: 'assistant',
                    text: data.answer || 'The assistant returned an empty response.',
                    sources: Array.isArray(data.sources)
                        ? data.sources
                        : [],
                    toolsUsed: Array.isArray(data.tools_used)
                        ? data.tools_used
                        : []
                }
            ]);

        } catch (err) {

            let message = err.message || 'Unable to contact the assistant.';

            if (err.name === 'AbortError') {
                message = 'The request timed out. Please try again.';
            } else if (err.status === 503) {
                message = 'The AI service is temporarily unavailable. Please try again shortly.';
            } else if (err.status === 429) {
                message = 'The AI service rate limit has been reached. Please try again later.';
            }

            setError(message);
            setFailedQuestion(cleanQuestion);

        } finally {
            window.clearTimeout(timeoutId);
            setLoading(false);
        }
    }

    function handleSubmit(event) {
        event.preventDefault();
        submitQuestion(input);
    }

    function handleRetry() {
        if (failedQuestion) {
            submitQuestion(failedQuestion, true);
        }
    }

    // -----------------------------------------------------
    // RENDER
    // -----------------------------------------------------

    return (
        <main className="assistant-page">

            <header className="assistant-header">
                <p className="assistant-eyebrow">
                    FORMULA 1 INTELLIGENCE
                </p>

                <div className="assistant-title-row">
                    <div>
                        <h1>F1 Assistant</h1>

                        <p className="assistant-subtitle">
                            Your personal Formula 1 research assistant.
                            Explore the data behind the sport.
                        </p>
                    </div>

                    <div className="assistant-header-actions">
                        <div className="assistant-status">
                            <span className="assistant-status-dot" />
                            <span>AI Agent</span>
                        </div>
                        <button type="button" className="assistant-new-chat" onClick={() => { setMessages([{ role: 'assistant', text: 'New conversation started. Ask me about drivers, teams, circuits, race results, ELO ratings, standings, schedules or Formula 1 news.' }]); setError(''); setFailedQuestion(''); setInput(''); }} disabled={loading}>
                            + New chat
                        </button>
                    </div>
                </div>
            </header>


            {/* Suggested questions */}

            {messages.length === 1 && !loading && (
                <section className="assistant-suggestions">

                    <p className="assistant-section-label">
                        EXPLORE F1 INTELLIGENCE
                    </p>

                    <div className="assistant-suggestion-grid">
                        {SUGGESTED_QUESTIONS.map((question, index) => (
                            <button
                                type="button"
                                className="assistant-suggestion"
                                key={index}
                                onClick={() => submitQuestion(question)}
                                disabled={loading}
                            >
                                <span>{question}</span>
                                <span className="suggestion-arrow">↗</span>
                            </button>
                        ))}
                    </div>

                </section>
            )}


            {/* Chat transcript */}

            <section
                className="assistant-transcript"
                aria-label="Conversation"
                aria-live="polite"
                ref={transcriptRef}
            >

                <div className="assistant-transcript-inner">

                    {messages.map((message, index) => (
                        <article
                            className={`assistant-message ${message.role}`}
                            key={`${message.role}-${index}`}
                        >

                            <div className="assistant-avatar">
                                {message.role === 'user' ? 'YOU' : 'F1'}
                            </div>

                            <div className="assistant-message-content">

                                <div className="assistant-message-heading">
                                    <strong>
                                        {message.role === 'user'
                                            ? 'You'
                                            : 'F1 Assistant'}
                                    </strong>

                                    {message.role === 'assistant' && (
                                        <span className="assistant-message-tag">
                                            AI
                                        </span>
                                    )}
                                </div>

                                {message.role === 'assistant' ? (
                                    <MarkdownContent text={message.text} />
                                ) : (
                                    <p className="assistant-user-text">
                                        {message.text}
                                    </p>
                                )}

                                {message.role === 'assistant' && message.toolsUsed?.length > 0 && (
                                    <div className="assistant-tool-activity" aria-label="Tools used">
                                        {message.toolsUsed.map((tool) => <span key={tool}>{tool.replaceAll('_', ' ')}</span>)}
                                    </div>
                                )}

                                {message.role === 'assistant' && (
                                    <SourceList sources={message.sources} />
                                )}

                            </div>

                        </article>
                    ))}


                    {/* Loading state */}

                    {loading && (
                        <div className="assistant-message assistant">

                            <div className="assistant-avatar">
                                F1
                            </div>

                            <div className="assistant-message-content">

                                <div className="assistant-message-heading">
                                    <strong>F1 Assistant</strong>
                                </div>

                                <div className="assistant-typing">
                                    <span />
                                    <span />
                                    <span />
                                    <small>
                                        Analysing F1 data...
                                    </small>
                                </div>

                            </div>
                        </div>
                    )}

                </div>

            </section>


            {/* Error and retry */}

            {error && (
                <div className="assistant-error" role="alert">

                    <div>
                        <strong>Something went wrong</strong>
                        <p>{error}</p>
                    </div>

                    {failedQuestion && (
                        <button
                            type="button"
                            onClick={handleRetry}
                            disabled={loading}
                        >
                            Retry
                        </button>
                    )}

                </div>
            )}


            {/* Input */}

            <form
                className="assistant-input-row"
                onSubmit={handleSubmit}
            >

                <input
                    type="text"
                    value={input}
                    onChange={(event) => setInput(event.target.value)}
                    placeholder="Ask anything about Formula 1..."
                    maxLength={1200}
                    disabled={loading}
                    aria-label="Ask an F1 question"
                />

                <span className="assistant-character-count">
                    {input.length}/1200
                </span>

                <button
                    type="submit"
                    disabled={loading || !input.trim()}
                >
                    {loading ? 'Thinking...' : 'Send ↗'}
                </button>

            </form>

            <p className="assistant-disclaimer">
                Responses are generated using the project's indexed Formula 1 data.
                Verify important statistics against their original sources.
            </p>

        </main>
    );
}
