export const LIVE_FRAME_MS = 120;
export async function getAiHealth(language) {
    const response = await fetch(`/api/health?language=${language}`);
    if (!response.ok) {
        throw new Error('AI server မဖွင့်ရသေးပါ။');
    }
    return response.json();
}
function connectCameraStream(onUpdate, onError, query) {
    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    const socket = new WebSocket(`${protocol}//${window.location.host}/api/live?${query}`);
    socket.binaryType = 'arraybuffer';
    let inflight = false;
    let pending = null;
    let closed = false;
    let pendingCommand = null;
    let frameVersion = 0;
    const discardQueuedFrames = () => {
        pending = null;
        frameVersion += 1;
        inflight = false;
    };
    const pump = () => {
        if (closed || pendingCommand || inflight || !pending || socket.readyState !== WebSocket.OPEN)
            return;
        const frame = pending;
        const version = frameVersion;
        pending = null;
        inflight = true;
        void frame.arrayBuffer().then((buffer) => {
            if (version !== frameVersion)
                return;
            if (closed || socket.readyState !== WebSocket.OPEN) {
                inflight = false;
                return;
            }
            socket.send(buffer);
        });
    };
    socket.onmessage = (event) => {
        inflight = false;
        try {
            const update = JSON.parse(String(event.data));
            if (update.error || (pendingCommand === 'undo_last' && update.action === 'undo_last') ||
                (pendingCommand === 'complete' && update.completed))
                pendingCommand = null;
            if (update.error)
                onError(update.error);
            else
                onUpdate(update);
        }
        catch {
            pendingCommand = null;
            onError('လက်ဟန်ရလဒ်ကို ဖတ်မရပါ။ ပြန်စမ်းကြည့်ပါ။');
        }
        pump();
    };
    socket.onerror = () => {
        pendingCommand = null;
        inflight = false;
        onError('လက်ဟန်ဘာသာပြန် ချိတ်ဆက်မှု ပြတ်သွားပါသည်။');
    };
    socket.onclose = () => {
        if (!closed && pendingCommand)
            onError('AI နှင့် ချိတ်ဆက်မှု ပြတ်သွားပါသည်။');
        pendingCommand = null;
        closed = true;
        inflight = false;
    };
    const sendCommand = (command) => {
        if (closed || pendingCommand || socket.readyState !== WebSocket.OPEN)
            return false;
        pendingCommand = command;
        discardQueuedFrames();
        socket.send(command);
        return true;
    };
    return {
        sendFrame(frame) {
            if (closed || pendingCommand)
                return;
            pending = frame;
            pump();
        },
        reset() {
            discardQueuedFrames();
            if (socket.readyState === WebSocket.OPEN)
                socket.send('reset');
        },
        undoLast: () => sendCommand('undo_last'),
        complete: () => sendCommand('complete'),
        close() {
            closed = true;
            pending = null;
            if (socket.readyState === WebSocket.OPEN || socket.readyState === WebSocket.CONNECTING) {
                socket.close();
            }
        },
    };
}
export function connectLiveTranslator(onUpdate, onError, language) {
    return connectCameraStream(onUpdate, onError, `language=${language}`);
}
export function connectHandTracker(onFrame) {
    return connectCameraStream((update) => onFrame(update.hand_overlay ?? null), () => onFrame(null), 'tracking_only=true');
}
export function captureVideoFrame(video, maxWidth = 320) {
    const sourceWidth = video.videoWidth;
    const sourceHeight = video.videoHeight;
    if (!sourceWidth || !sourceHeight)
        return Promise.resolve(null);
    const scale = Math.min(1, maxWidth / sourceWidth);
    const canvas = document.createElement('canvas');
    canvas.width = Math.max(1, Math.round(sourceWidth * scale));
    canvas.height = Math.max(1, Math.round(sourceHeight * scale));
    const context = canvas.getContext('2d');
    if (!context)
        return Promise.resolve(null);
    context.drawImage(video, 0, 0, canvas.width, canvas.height);
    return new Promise((resolve) => {
        canvas.toBlob((blob) => resolve(blob), 'image/jpeg', 0.55);
    });
}
