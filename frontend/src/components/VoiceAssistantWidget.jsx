import { useEffect, useRef, useState } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import { playTrackSideSpeech, primeTrackSideAudio, stopTrackSideSpeech } from '../utils/speechPlayback';
import './VoiceAssistantWidget.css';

const API_BASE = (import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:5000').replace(/\/$/, '');

const VOICE_LANGUAGE = 'en-IN';
const TRANSCRIPTION_LANGUAGE = 'en';

const NAV_COMMANDS = [
    { path: '/', label: 'Home', words: /\b(home|homepage|dashboard)\b/i },
    { path: '/drivers', label: 'Drivers', words: /\b(drivers?|racers?)\b/i },
    { path: '/teams', label: 'Teams', words: /\b(teams?|constructors?)\b/i },
    { path: '/circuits', label: 'Circuits', words: /\b(circuits?|tracks?)\b/i },
    { path: '/schedule', label: 'Schedule', words: /\b(schedule|calendar|race calendar|upcoming races?)\b/i },
    { path: '/standings', label: 'Standings', words: /\b(standings?|leaderboard|points table)\b/i },
    { path: '/news', label: 'News', words: /\b(news|articles?|headlines?)\b/i },
    { path: '/compare', label: 'Compare', words: /\b(compare|comparison)\b/i },
    { path: '/assistant', label: 'AI Assistant', words: /\b(ai assistant|assistant page)\b/i },
    { path: '/about', label: 'About', words: /\b(about page|about trackside)\b/i },
];

function navigationIntent(text) {
    const value = String(text || '').trim();
    if (/^(?:please\s+)?(?:go\s+)?back(?:\s+to\s+(?:the\s+)?previous\s+page)?[.!\s]*$/i.test(value)) {
        return { back: true, label: 'previous page' };
    }
    const action = /\b(open|show(?: me)?|take me to|go to|navigate to|visit|display)\b/i;
    if (!action.test(value)) return null;
    return NAV_COMMANDS.find((item) => item.words.test(value)) || null;
}

export default function VoiceAssistantWidget() {
    const navigate = useNavigate();
    const location = useLocation();
    const [open, setOpen] = useState(false);
    const [input, setInput] = useState('');
    const [messages, setMessages] = useState([
        { role: 'assistant', text: 'Hi! I can answer Formula 1 questions and help you navigate TrackSide. What would you like to explore?' }
    ]);
    const [status, setStatus] = useState('Ready to help');
    const [error, setError] = useState('');
    const [listening, setListening] = useState(false);
    const [transcribing, setTranscribing] = useState(false);
    const [busy, setBusy] = useState(false);
    const [speaking, setSpeaking] = useState(false);

    const recorderRef = useRef(null);
    const streamRef = useRef(null);
    const chunksRef = useRef([]);
    const requestLockRef = useRef(false);
    const discardRecordingRef = useRef(false);

    function stopSpeaking() {
        stopTrackSideSpeech();
        setSpeaking(false);
    }

    async function speak(text) {
        const result = await playTrackSideSpeech(text, VOICE_LANGUAGE, API_BASE, {
            onState: (state) => setSpeaking(state !== 'idle'),
            onError: (message) => setError(message),
        });
        if (!result.ok && !result.cancelled && result.error) setError(result.error);
        return result;
    }

    function stopRecording(discard = false) {
        const recorder = recorderRef.current;
        if (!recorder || recorder.state === 'inactive') return;
        discardRecordingRef.current = Boolean(discard);
        if (discard) chunksRef.current = [];
        recorder.stop();
    }

    async function transcribeAndSubmit(blob) {
        if (!blob || !blob.size) {
            setError('The recording was empty. Try speaking a little longer.');
            setStatus('Ready to help');
            return;
        }
        setTranscribing(true);
        setStatus('Transcribing your question…');
        try {
            const form = new FormData();
            const extension = blob.type.includes('ogg') ? 'ogg' : blob.type.includes('mp4') ? 'mp4' : 'webm';
            form.append('audio', blob, `trackside-question.${extension}`);
            form.append('language', TRANSCRIPTION_LANGUAGE);
            const response = await fetch(`${API_BASE}/api/voice/transcribe`, { method: 'POST', body: form });
            const payload = await response.json().catch(() => ({}));
            if (!response.ok || !payload.success) throw new Error(payload.message || `Transcription failed (${response.status}).`);
            const transcript = String(payload.text || '').trim();
            if (!transcript) throw new Error('I could not hear clear words. Please try again.');
            setInput(transcript);
            await submitText(transcript);
        } catch (err) {
            setError(err.message || 'Could not transcribe your recording.');
            setStatus('Transcription failed');
        } finally {
            setTranscribing(false);
        }
    }

    async function startRecording() {
        setError('');
        primeTrackSideAudio();
        if (!navigator.mediaDevices?.getUserMedia || !window.MediaRecorder) {
            setError('Microphone recording is unavailable. Use Chrome or Edge on localhost or HTTPS.');
            return;
        }
        try {
            stopSpeaking();
            const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
            streamRef.current = stream;
            chunksRef.current = [];
            const mimeCandidates = ['audio/webm;codecs=opus', 'audio/ogg;codecs=opus', 'audio/webm', 'audio/ogg'];
            const mimeType = mimeCandidates.find((type) => MediaRecorder.isTypeSupported?.(type));
            const recorder = mimeType ? new MediaRecorder(stream, { mimeType }) : new MediaRecorder(stream);
            recorder.ondataavailable = (event) => {
                if (event.data?.size) chunksRef.current.push(event.data);
            };
            recorder.onerror = () => {
                setError('Recording failed. Check microphone permissions and try again.');
                setListening(false);
                stream.getTracks().forEach((track) => track.stop());
                streamRef.current = null;
            };
            recorder.onstop = () => {
                const discarded = discardRecordingRef.current;
                discardRecordingRef.current = false;
                const blob = new Blob(chunksRef.current, { type: recorder.mimeType || 'audio/webm' });
                chunksRef.current = [];
                recorderRef.current = null;
                stream.getTracks().forEach((track) => track.stop());
                streamRef.current = null;
                setListening(false);
                if (!discarded) void transcribeAndSubmit(blob);
            };
            recorderRef.current = recorder;
            discardRecordingRef.current = false;
            recorder.start(250);
            setListening(true);
            setStatus('Listening… press Finish & send when done.');
        } catch (err) {
            setListening(false);
            setError(err.name === 'NotAllowedError'
                ? 'Microphone permission was denied. Allow microphone access in your browser settings.'
                : err.message || 'Could not access the microphone.');
            if (streamRef.current) streamRef.current.getTracks().forEach((track) => track.stop());
            streamRef.current = null;
        }
    }

    async function submitText(rawText) {
        const text = String(rawText || '').trim();
        if (!text || requestLockRef.current) return;
        requestLockRef.current = true;
        setBusy(true);
        setError('');
        setInput('');
        setMessages((current) => [...current, { role: 'user', text }]);
        setStatus('Thinking…');
        primeTrackSideAudio();
        stopSpeaking();

        try {
            const intent = navigationIntent(text);
            if (intent) {
                if (intent.back) navigate(-1);
                else navigate(intent.path);
                const reply = intent.back ? 'Going back.' : `Opening ${intent.label}.`;
                setMessages((current) => [...current, { role: 'assistant', text: reply }]);
                setStatus('Ready to help');
                await speak(reply);
                return;
            }

            const history = messages.slice(-8).map((message) => ({ role: message.role, text: message.text }));
            const response = await fetch(`${API_BASE}/api/ai/chat`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ query: text, limit: 4, history, page: location.pathname })
            });
            const payload = await response.json().catch(() => ({}));
            if (!response.ok || !payload.success) throw new Error(payload.message || `Assistant request failed (${response.status}).`);
            const answer = String(payload.answer || 'I could not prepare a useful response.');
            setMessages((current) => [...current, { role: 'assistant', text: answer }]);
            setStatus('Ready to help');
            // CropMandi-style automatic spoken reply. The AudioContext is
            // unlocked on the original button/submit interaction above.
            await speak(answer);
        } catch (err) {
            setError(err.message || 'Unable to contact TrackSide AI.');
            setStatus('Connection problem');
        } finally {
            requestLockRef.current = false;
            setBusy(false);
        }
    }

    function handleSubmit(event) {
        event.preventDefault();
        void submitText(input);
    }

    function clearChat() {
        stopSpeaking();
        setMessages([{ role: 'assistant', text: 'I can answer F1 questions and navigate you around TrackSide. What would you like to do?' }]);
        setError('');
        setStatus('Ready to help');
    }

    useEffect(() => () => {
        const recorder = recorderRef.current;
        if (recorder && recorder.state !== 'inactive') {
            recorder.onstop = null;
            try { recorder.stop(); } catch (_error) { /* noop */ }
        }
        if (streamRef.current) streamRef.current.getTracks().forEach((track) => track.stop());
        stopTrackSideSpeech();
    }, []);

    return (
        <div className="ts-voice-root" data-trackside-translate-ignore="true">
            <button
                type="button"
                className={`ts-voice-fab${open ? ' is-open' : ''}`}
                aria-label={open ? 'Close TrackSide voice assistant' : 'Open TrackSide voice assistant'}
                aria-expanded={open}
                onClick={() => setOpen((value) => !value)}
            >🎙️</button>

            {open && (
                <section className="ts-voice-panel" aria-label="TrackSide voice assistant">
                    <header className="ts-voice-header">
                        <div><strong>TrackSide Assistant</strong><small>{status}</small></div>
                        <div className="ts-voice-header-actions">
                            <button type="button" className="ts-voice-icon-button" onClick={clearChat} aria-label="Clear conversation">↺</button>
                            <button type="button" className="ts-voice-icon-button" onClick={() => { stopRecording(true); stopSpeaking(); setOpen(false); }} aria-label="Close assistant">×</button>
                        </div>
                    </header>
                    <div className="ts-voice-language-row">
                        <span className="ts-voice-language-fixed">F1 questions & navigation</span>
                        <button type="button" className="ts-voice-small-button" onClick={clearChat}>Clear</button>
                    </div>
                    <div className="ts-voice-messages" aria-live="polite">
                        {messages.map((message, index) => (
                            <div className={`ts-voice-message ${message.role}`} key={`${message.role}-${index}`}>{message.text}</div>
                        ))}
                        {busy && <div className="ts-voice-message assistant">Thinking…</div>}
                    </div>
                    {error && <p className="ts-voice-error" role="alert">{error}</p>}
                    <form className="ts-voice-compose" onSubmit={handleSubmit}>
                        <input value={input} onChange={(event) => setInput(event.target.value)} placeholder="Ask about Formula 1…" maxLength={1200} aria-label="Type a question" />
                        <button type="submit" disabled={busy || !input.trim()} aria-label="Send question">➤</button>
                    </form>
                    <div className="ts-voice-actions">
                        <button type="button" className={`ts-voice-mic${listening ? ' is-listening' : ''}`} onClick={() => listening ? stopRecording(false) : void startRecording()} disabled={busy || transcribing}>
                            {listening ? '■ Finish & send' : transcribing ? 'Transcribing…' : '🎤 Speak'}
                        </button>
                        <button type="button" className="ts-voice-small-button" onClick={stopSpeaking} disabled={!speaking}>Stop audio</button>
                    </div>
                    <p className="ts-voice-hint">Ask about Formula 1, or say “open standings”, “show schedule” or “take me to news”. Use the microphone to send a spoken question; replies can be played aloud.</p>
                </section>
            )}
        </div>
    );
}
