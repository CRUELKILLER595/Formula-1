import { toSpeechText } from './speechText';

// A single playback coordinator is shared by the global widget and the
// dedicated Assistant page. Only one neural/browser utterance can run at once.
let sessionId = 0;
let audioContext = null;
let activeSource = null;
let activeUtterance = null;
let activeController = null;
let activeOnState = null;

export function primeTrackSideAudio() {
    if (typeof window === 'undefined') return null;
    const AudioContextClass = window.AudioContext || window.webkitAudioContext;
    if (!AudioContextClass) return null;
    if (!audioContext || audioContext.state === 'closed') {
        audioContext = new AudioContextClass();
    }
    if (audioContext.state === 'suspended') {
        // Call this from the user's click/submit handler to preserve browser
        // user activation before network requests start.
        audioContext.resume().catch(() => {});
    }
    return audioContext;
}

function notify(state, callback = activeOnState) {
    try { callback?.(state); } catch { /* UI callbacks must not break playback. */ }
}

export function stopTrackSideSpeech() {
    sessionId += 1;
    const previousCallback = activeOnState;
    activeOnState = null;

    if (activeController) {
        activeController.abort();
        activeController = null;
    }
    if (activeSource) {
        try {
            activeSource.onended = null;
            activeSource.stop();
        } catch { /* Playback may already have ended. */ }
        activeSource = null;
    }
    if (typeof window !== 'undefined' && 'speechSynthesis' in window) {
        window.speechSynthesis.cancel();
    }
    activeUtterance = null;
    notify('idle', previousCallback);
}

function finishSession(token) {
    if (token !== sessionId) return;
    activeSource = null;
    activeUtterance = null;
    activeController = null;
    const callback = activeOnState;
    activeOnState = null;
    notify('idle', callback);
}

export async function playTrackSideSpeech(rawText, language, apiBase, callbacks = {}) {
    const text = toSpeechText(rawText).slice(0, 4000);
    if (!text) {
        callbacks.onError?.('There is no readable text to speak.');
        return { ok: false, cancelled: false };
    }

    stopTrackSideSpeech();
    const token = sessionId;
    activeOnState = callbacks.onState || null;
    const controller = new AbortController();
    activeController = controller;
    notify('loading');

    // Prime WebAudio synchronously before the first await.
    const context = primeTrackSideAudio();

    try {
        const response = await fetch(`${String(apiBase || '').replace(/\/$/, '')}/api/voice/speak`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ text, language }),
            signal: controller.signal,
        });
        if (token !== sessionId) return { ok: false, cancelled: true };
        if (!response.ok) {
            const payload = await response.json().catch(() => ({}));
            throw new Error(payload.message || `Speech service unavailable (${response.status}).`);
        }

        const audioBytes = await response.arrayBuffer();
        if (token !== sessionId) return { ok: false, cancelled: true };
        if (!context) throw new Error('Browser audio playback is unavailable.');
        if (context.state === 'suspended') await context.resume();
        if (token !== sessionId) return { ok: false, cancelled: true };

        const buffer = await context.decodeAudioData(audioBytes.slice(0));
        if (token !== sessionId) return { ok: false, cancelled: true };

        const source = context.createBufferSource();
        source.buffer = buffer;
        source.connect(context.destination);
        activeSource = source;
        source.onended = () => finishSession(token);
        activeController = null;
        notify('speaking');
        source.start(0);
        return { ok: true, fallback: false };
    } catch (error) {
        if (token !== sessionId || error?.name === 'AbortError') {
            return { ok: false, cancelled: true };
        }

        if (!('speechSynthesis' in window)) {
            const message = error?.message || 'Spoken output is unavailable in this browser.';
            callbacks.onError?.(message);
            finishSession(token);
            return { ok: false, cancelled: false, error: message };
        }

        try {
            const utterance = new SpeechSynthesisUtterance(text);
            utterance.lang = language || 'en-IN';
            utterance.rate = 1;
            utterance.pitch = 1;
            const voices = window.speechSynthesis.getVoices();
            const languagePrefix = utterance.lang.split('-')[0].toLowerCase();
            const preferredVoice = voices.find((voice) => voice.lang.toLowerCase() === utterance.lang.toLowerCase())
                || voices.find((voice) => voice.lang.toLowerCase().startsWith(`${languagePrefix}-`));
            if (preferredVoice) utterance.voice = preferredVoice;
            utterance.onend = () => finishSession(token);
            utterance.onerror = (event) => {
                if (token !== sessionId) return;
                if (event.error !== 'canceled' && event.error !== 'interrupted') {
                    callbacks.onError?.('Your browser could not play the spoken response.');
                }
                finishSession(token);
            };
            activeUtterance = utterance;
            activeController = null;
            notify('speaking');
            window.speechSynthesis.cancel();
            window.speechSynthesis.speak(utterance);
            return { ok: true, fallback: true };
        } catch (fallbackError) {
            const message = fallbackError?.message || error?.message || 'Could not play the spoken response.';
            callbacks.onError?.(message);
            finishSession(token);
            return { ok: false, cancelled: false, error: message };
        }
    } finally {
        if (token === sessionId && activeController === controller) activeController = null;
    }
}
