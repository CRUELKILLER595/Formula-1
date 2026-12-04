
import { useEffect, useRef, useState } from 'react';
import { playTrackSideSpeech, primeTrackSideAudio, stopTrackSideSpeech } from '../utils/speechPlayback';
import './Assistant.css';

const API_BASE = (
    import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:5000'
).replace(/\/$/, '');

const VOICE_LANGUAGE = 'en-IN';
const TRANSCRIPTION_LANGUAGE = 'en';

const SUGGESTED_QUESTIONS = [
    'What is Max Verstappen\'s current ELO rating?',
    'Compare Max Verstappen and Lando Norris.',
    'Summarize Red Bull Racing.',
    'What happened in the 2026 Formula 1 season?',
    'Explain how the ELO rating system works.',
    'What are the latest Formula 1 news stories?'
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


// Remove provenance/tooling artefacts from legacy or provider-generated replies.
function cleanAssistantText(value) {
    let text = String(value || '').replace(/\r\n?/g, '\n');
    text = text.replace(/\s*\[(?:S\d+(?:\s*[-–,]\s*S?\d+)*(?:\s*,\s*S\d+)*)\]/gi, '');
    const lines = text.split('\n');
    const kept = [];
    for (const line of lines) {
        const plain = line.trim().replace(/^#{1,6}\s*/, '').replace(/^[*_]{1,2}|[*_]{1,2}$/g, '').trim();
        if (/^(sources?|references?|citations?)(?:\s*\(\d+\))?\s*:?$/i.test(plain)) break;
        if (/responses are generated using .*indexed formula 1 data|verify important statistics against their original sources/i.test(plain)) continue;
        kept.push(line);
    }
    const actions = ['getraceschedule', 'getdriverstandings', 'getconstructorstandings', 'searchf1knowledge'];
    const last = (kept[kept.length - 1] || '').trim().toLowerCase().replace(/[^a-z0-9]/g, '');
    let cursor = 0;
    while (cursor < last.length) {
        const action = actions.find((item) => last.startsWith(item, cursor));
        if (!action) break;
        cursor += action.length;
    }
    if (last && cursor === last.length) kept.pop();
    return kept.join('\n').replace(/\n{3,}/g, '\n\n').trim();
}

// ---------------------------------------------------------
// BLOCK MARKDOWN RENDERER
// Supports headings, paragraphs, lists, code and dividers.
// ---------------------------------------------------------

function MarkdownContent({ text }) {
    if (!text) return null;

    const lines = String(text)
        .replace(/\r\n?/g, '\n')
        .replace(/\\(?=#{1,6}\s)/g, '')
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
        const headingMatch = trimmed.match(/^(#{1,6})\s+(.+)$/);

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
// MAIN ASSISTANT COMPONENT
// ---------------------------------------------------------

export default function Assistant() {

    const [messages, setMessages] = useState([
        {
            role: 'assistant',
            text: 'Welcome to TrackSide AI. Ask me anything about Formula 1—from race strategy and car technology to driver ratings, team comparisons and championship history.'
        }
    ]);

    const [input, setInput] = useState('');
    const [loading, setLoading] = useState(false);
    const [error, setError] = useState('');
    const [failedQuestion, setFailedQuestion] = useState('');

    const transcriptRef = useRef(null);
    const mediaRecorderRef = useRef(null);
    const audioStreamRef = useRef(null);
    const speakingMessageRef = useRef(null);
    const audioChunksRef = useRef([]);

    const [speakingMessageId, setSpeakingMessageId] = useState(null);
    const [loadingSpeakMessageId, setLoadingSpeakMessageId] = useState(null);

    const [isRecording, setIsRecording] = useState(false);
    const [isTranscribing, setIsTranscribing] = useState(false);
    const [voiceStatus, setVoiceStatus] = useState('Tap the microphone to record a question.');
    const [voiceError, setVoiceError] = useState('');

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

    // Stop microphone and audio resources when leaving the assistant page.
    useEffect(() => {
        return () => {
            const recorder = mediaRecorderRef.current;
            if (recorder && recorder.state !== 'inactive') {
                recorder.onstop = null;
                recorder.stop();
            }
            if (audioStreamRef.current) {
                audioStreamRef.current.getTracks().forEach((track) => track.stop());
            }
            // The playback coordinator is shared with the global widget. Only
            // stop it here when this page itself owns the active Speak button.
            if (speakingMessageRef.current !== null) stopTrackSideSpeech();
        };
    }, []);

    // -----------------------------------------------------
    // VOICE INPUT + OUTPUT
    // -----------------------------------------------------

    async function startVoiceRecording() {
        setVoiceError('');
        primeTrackSideAudio();
        stopSpokenAudio();
        if (!navigator.mediaDevices?.getUserMedia || !window.MediaRecorder) {
            setVoiceError('Voice recording is not supported by this browser. Use a recent version of Chrome, Edge or Firefox over HTTPS or localhost.');
            return;
        }

        try {
            const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
            audioStreamRef.current = stream;
            audioChunksRef.current = [];

            const mimeCandidates = [
                'audio/webm;codecs=opus',
                'audio/ogg;codecs=opus',
                'audio/webm',
                'audio/ogg'
            ];
            const mimeType = mimeCandidates.find((type) => MediaRecorder.isTypeSupported?.(type));
            const recorder = mimeType
                ? new MediaRecorder(stream, { mimeType })
                : new MediaRecorder(stream);

            recorder.ondataavailable = (event) => {
                if (event.data && event.data.size > 0) audioChunksRef.current.push(event.data);
            };

            recorder.onerror = () => {
                setVoiceError('The microphone recording failed. Please check microphone permissions and try again.');
                setIsRecording(false);
                stream.getTracks().forEach((track) => track.stop());
                audioStreamRef.current = null;
            };

            recorder.onstop = async () => {
                setIsRecording(false);
                stream.getTracks().forEach((track) => track.stop());
                audioStreamRef.current = null;
                mediaRecorderRef.current = null;

                const recordingType = recorder.mimeType || 'audio/webm';
                const recording = new Blob(audioChunksRef.current, { type: recordingType });
                audioChunksRef.current = [];
                if (!recording.size) {
                    setVoiceError('The recording was empty. Please try again.');
                    setVoiceStatus('Recording stopped.');
                    return;
                }

                setIsTranscribing(true);
                setVoiceStatus('Transcribing your recording…');
                try {
                    const extension = recordingType.includes('ogg') ? 'ogg' : recordingType.includes('mp4') ? 'mp4' : 'webm';
                    const formData = new FormData();
                    formData.append('audio', recording, `trackside-voice.${extension}`);
                    formData.append('language', TRANSCRIPTION_LANGUAGE);

                    const response = await fetch(`${API_BASE}/api/voice/transcribe`, {
                        method: 'POST',
                        body: formData
                    });
                    const data = await response.json().catch(() => ({}));
                    if (!response.ok || !data.success) {
                        const problem = new Error(data.message || `Transcription failed (${response.status}).`);
                        problem.status = response.status;
                        throw problem;
                    }
                    const transcript = String(data.text || '').trim();
                    if (!transcript) throw new Error('I could not detect clear speech. Please try again.');
                    const spokenQuestion = transcript.slice(0, 1200);
                    setIsTranscribing(false);
                    setVoiceStatus('Transcription complete. Sending your question to TrackSide…');
                    // Submit the recognized speech immediately; no manual Send click is needed.
                    void submitQuestion(spokenQuestion, false, true);
                } catch (err) {
                    setVoiceError(err.message || 'Could not transcribe the recording.');
                    setVoiceStatus('Transcription unsuccessful.');
                } finally {
                    setIsTranscribing(false);
                }
            };

            mediaRecorderRef.current = recorder;
            recorder.start();
            setIsRecording(true);
            setVoiceStatus('Listening… Press Stop when you have finished speaking.');
        } catch (err) {
            if (audioStreamRef.current) {
                audioStreamRef.current.getTracks().forEach((track) => track.stop());
                audioStreamRef.current = null;
            }
            setIsRecording(false);
            setVoiceError(err.name === 'NotAllowedError'
                ? 'Microphone access was denied. Allow microphone access in your browser settings.'
                : err.message || 'Could not start the microphone.');
        }
    }

    function stopVoiceRecording() {
        const recorder = mediaRecorderRef.current;
        if (recorder && recorder.state === 'recording') {
            recorder.stop();
            setVoiceStatus('Finishing recording…');
        }
    }

    function stopSpokenAudio() {
        stopTrackSideSpeech();
        speakingMessageRef.current = null;
        setSpeakingMessageId(null);
        setLoadingSpeakMessageId(null);
        setVoiceStatus('Ready to speak.');
    }

    async function speakText(value, messageId) {
        if (speakingMessageRef.current === messageId) {
            stopSpokenAudio();
            return;
        }

        const text = String(value || '').trim().slice(0, 4000);
        if (!text) return;

        stopSpokenAudio();
        speakingMessageRef.current = messageId;
        setLoadingSpeakMessageId(messageId);
        setSpeakingMessageId(null);
        setVoiceError('');

        const result = await playTrackSideSpeech(text, VOICE_LANGUAGE, API_BASE, {
            onState: (state) => {
                if (speakingMessageRef.current !== messageId) return;
                if (state === 'loading') {
                    setLoadingSpeakMessageId(messageId);
                    setSpeakingMessageId(null);
                    setVoiceStatus('Preparing spoken response…');
                } else if (state === 'speaking') {
                    setLoadingSpeakMessageId(null);
                    setSpeakingMessageId(messageId);
                    setVoiceStatus('Speaking…');
                } else {
                    speakingMessageRef.current = null;
                    setLoadingSpeakMessageId(null);
                    setSpeakingMessageId(null);
                    setVoiceStatus('Ready to speak.');
                }
            },
            onError: (message) => setVoiceError(message),
        });

        if (!result.ok && !result.cancelled) {
            speakingMessageRef.current = null;
            setLoadingSpeakMessageId(null);
            setSpeakingMessageId(null);
            if (result.error) setVoiceError(result.error);
        }
    }

    // -----------------------------------------------------
    // SEND MESSAGE
    // -----------------------------------------------------

    async function submitQuestion(question, isRetry = false, fromVoice = false) {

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
        setVoiceError('');
        primeTrackSideAudio();
        stopSpokenAudio();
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
                    text: cleanAssistantText(data.answer) || 'I could not put together a useful answer. Please try rephrasing your question.'
                }
            ]);
            if (fromVoice) setVoiceStatus('Your spoken question was processed. You can speak again.');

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
            if (fromVoice) setVoiceStatus('Your spoken question could not be processed. Check the error above and try again.');

        } finally {
            window.clearTimeout(timeoutId);
            setLoading(false);
        }
    }

    function handleSubmit(event) {
        event.preventDefault();
        primeTrackSideAudio();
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
                            Ask about Formula 1, compare drivers and teams, or explore statistics, standings and race history.
                        </p>
                    </div>

                    <div className="assistant-header-actions">
                        <div className="assistant-status">
                            <span className="assistant-status-dot" />
                            <span>AI Agent</span>
                        </div>
                        <button type="button" className="assistant-new-chat" onClick={() => { setMessages([{ role: 'assistant', text: 'A new conversation is ready. What would you like to know about Formula 1?' }]); setError(''); setFailedQuestion(''); setInput(''); }} disabled={loading}>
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
                                        <>
                                            <span className="assistant-message-tag">AI</span>
                                            <button
                                                type="button"
                                                onClick={() => speakText(message.text, index)}
                                                disabled={loadingSpeakMessageId !== null && loadingSpeakMessageId !== index}
                                                className={`assistant-speak-button${speakingMessageId === index ? ' is-speaking' : ''}`}
                                                title={speakingMessageId === index ? 'Stop playback' : 'Read this response aloud'}
                                                aria-label={speakingMessageId === index ? 'Stop spoken response' : 'Read this response aloud'}
                                            >
                                                <span aria-hidden="true">{loadingSpeakMessageId === index ? '…' : speakingMessageId === index ? '■' : '▶'}</span> {loadingSpeakMessageId === index ? 'Preparing…' : speakingMessageId === index ? 'Stop' : 'Speak'}
                                            </button>
                                        </>
                                    )}
                                </div>

                                {message.role === 'assistant' ? (
                                    <MarkdownContent text={message.text} />
                                ) : (
                                    <p className="assistant-user-text">
                                        {message.text}
                                    </p>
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
                                        Thinking...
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


            {/* Voice assistant controls */}
            <section className="assistant-voice-panel" aria-label="Voice assistant">
                <div className="assistant-voice-heading">
                    <div>
                        <strong>Voice assistant</strong>
                        <p>Ask TrackSide by speaking, or listen to an answer.</p>
                    </div>
                </div>
                <div className="assistant-voice-actions">
                    {!isRecording ? (
                        <button
                            type="button"
                            className="assistant-record-button"
                            onClick={startVoiceRecording}
                            disabled={loading || isTranscribing}
                        >
                            <span aria-hidden="true">🎙</span>
                            {isTranscribing ? 'Transcribing…' : 'Start speaking'}
                        </button>
                    ) : (
                        <button
                            type="button"
                            className="assistant-record-button recording"
                            onClick={stopVoiceRecording}
                        >
                            <span className="assistant-recording-dot" aria-hidden="true" />
                            Stop recording
                        </button>
                    )}
                    <span className="assistant-voice-status" role="status">{voiceStatus}</span>
                </div>
                {voiceError && <p className="assistant-voice-error" role="alert">{voiceError}</p>}
            </section>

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


        </main>
    );
}
