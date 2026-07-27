/**
 * timer.js — active-time tracker
 *
 * Measures how long a study run actually took, counting only the time this
 * window was in the foreground. Time is discarded while the window is
 * minimized, hidden, or another application has focus.
 *
 * How "in the foreground" is decided, in order of authority:
 *   1. document.hidden       → minimized or otherwise not rendered. Instant
 *                              and reliable, so it wins outright.
 *   2. the operating system  → the backend reports whether the foreground
 *                              window belongs to this app. This is the ground
 *                              truth, polled about once a second, because the
 *                              embedded browser control reports hasFocus() as
 *                              false even when the window is plainly in front.
 *   3. in-page signals       → document.hasFocus() or input within the last
 *                              moment, used when the OS cannot answer (other
 *                              platforms, or the answer has gone stale). You
 *                              cannot type into a window that is not in front.
 *
 * Time is summed in short steps rather than from a single start timestamp, and
 * each step is capped, so a machine sleeping mid-session cannot inflate the
 * total.
 */

const ActiveTimer = (() => {

    const STEP_MS = 500;         // sampling interval
    const MAX_STEP_MS = 1500;    // credit no more than this per sample
    const INPUT_GRACE_MS = 1500; // treat very recent input as proof of focus
    const NATIVE_POLL_MS = 900;  // how often to ask the OS
    const NATIVE_STALE_MS = 2600; // past this, the OS answer is not trusted

    let elapsedMs = 0;
    let lastSample = null;
    let running = false;
    let ticker = null;
    let nativePoller = null;
    let lastInput = 0;
    let onTick = null;

    // Last answer from the operating system about which window is in front.
    let nativeForeground = null;
    let nativeAt = 0;

    // ── Foreground detection ──────────────────────────────────────
    function isForeground() {
        if (document.hidden) return false;
        if (nativeForeground !== null && performance.now() - nativeAt < NATIVE_STALE_MS) {
            return nativeForeground;
        }
        if (document.hasFocus()) return true;
        return performance.now() - lastInput < INPUT_GRACE_MS;
    }

    async function _pollNative() {
        const api = window.pywebview && window.pywebview.api;
        if (!api || typeof api.is_app_foreground !== 'function') return;
        try {
            const res = JSON.parse(await api.is_app_foreground());
            nativeForeground = res.supported ? res.foreground : null;
            nativeAt = performance.now();
        } catch (e) {
            nativeForeground = null;   // fall back to the in-page signals
        }
    }

    // ── Accumulation ──────────────────────────────────────────────
    function _sample() {
        const now = performance.now();
        if (running && lastSample !== null && isForeground()) {
            elapsedMs += Math.min(now - lastSample, MAX_STEP_MS);
        }
        lastSample = now;
        if (onTick) onTick(seconds(), running && isForeground());
    }

    function _startTicker() {
        if (ticker === null) ticker = setInterval(_sample, STEP_MS);
        if (nativePoller === null) nativePoller = setInterval(_pollNative, NATIVE_POLL_MS);
    }

    function _stopTicker() {
        clearInterval(ticker);
        clearInterval(nativePoller);
        ticker = null;
        nativePoller = null;
    }

    // ── Public API ────────────────────────────────────────────────
    function start() {
        elapsedMs = 0;
        lastSample = performance.now();
        running = true;
        _pollNative();
        _startTicker();
        if (onTick) onTick(0, isForeground());
    }

    /** Stop counting and return the foreground-only seconds measured. */
    function stop() {
        _sample();
        running = false;
        _stopTicker();
        return seconds();
    }

    function seconds() { return elapsedMs / 1000; }
    function isRunning() { return running; }
    function setTickHandler(fn) { onTick = fn; }

    /** Format seconds as m:ss, or h:mm:ss past an hour. */
    function format(totalSeconds) {
        const s = Math.max(0, Math.round(totalSeconds || 0));
        const hrs = Math.floor(s / 3600);
        const mins = Math.floor((s % 3600) / 60);
        const secs = s % 60;
        const pad = n => String(n).padStart(2, '0');
        return hrs > 0 ? `${hrs}:${pad(mins)}:${pad(secs)}` : `${mins}:${pad(secs)}`;
    }

    /** Format seconds as prose, e.g. "4m 12s" — used in summaries. */
    function humanize(totalSeconds) {
        const s = Math.max(0, Math.round(totalSeconds || 0));
        if (s < 60) return `${s}s`;
        const mins = Math.floor(s / 60);
        const secs = s % 60;
        if (mins < 60) return secs ? `${mins}m ${secs}s` : `${mins}m`;
        const hrs = Math.floor(mins / 60);
        return `${hrs}h ${mins % 60}m`;
    }

    // ── Focus signals ─────────────────────────────────────────────
    function _onFocusChange() {
        _sample();
        if (running) _pollNative();
    }

    function init() {
        // React at once on any focus change instead of waiting out the
        // interval: re-ask the OS and re-sample immediately.
        ['focus', 'blur'].forEach(evt => window.addEventListener(evt, _onFocusChange));
        document.addEventListener('visibilitychange', _onFocusChange);

        ['pointerdown', 'keydown', 'wheel', 'pointermove'].forEach(evt => {
            document.addEventListener(evt, () => { lastInput = performance.now(); }, { passive: true });
        });
    }
    document.addEventListener('DOMContentLoaded', init);

    return { start, stop, seconds, isRunning, isForeground, setTickHandler, format, humanize };
})();
