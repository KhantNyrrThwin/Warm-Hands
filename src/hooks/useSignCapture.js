import { useCallback, useEffect, useRef, useState } from 'react';
import { LIVE_FRAME_MS, captureVideoFrame, connectLiveTranslator, getAiHealth, } from '../api/signLanguage';
/**
 * Patient camera → MSL recognition. Streams frames to the AI server's live
 * translator and exposes the recognised Myanmar sentence.
 */
export function useSignCapture(language, onError) {
    const [camera, setCamera] = useState('off');
    const [recognizer, setRecognizer] = useState('unknown');
    const [sentence, setSentence] = useState('');
    const [latest, setLatest] = useState('');
    const [hands, setHands] = useState(false);
    const [waitingForNextPose, setWaitingForNextPose] = useState(false);
    const [handOverlay, setHandOverlay] = useState(null);
    const [signNumber, setSignNumber] = useState(1);
    const [remaining, setRemaining] = useState(5);
    const [completed, setCompleted] = useState(false);
    const [canUndo, setCanUndo] = useState(false);
    const [isUndoing, setIsUndoing] = useState(false);
    const [isFinishing, setIsFinishing] = useState(false);
    const videoRef = useRef(null);
    const streamRef = useRef(null);
    const liveRef = useRef(null);
    const timerRef = useRef(null);
    const cancelledRef = useRef(false);
    const reviewingRef = useRef(false);
    const pendingSendRef = useRef(null);
    const errorRef = useRef(onError);
    useEffect(() => { errorRef.current = onError; });
    const checkRecognizer = useCallback(async () => {
        try {
            const health = await getAiHealth(language);
            setRecognizer(health.ok ? 'ready' : 'offline');
            return health.ok;
        }
        catch {
            setRecognizer('offline');
            return false;
        }
    }, [language]);
    useEffect(() => {
        let live = true;
        getAiHealth(language)
            .then((health) => { if (live)
            setRecognizer(health.ok ? 'ready' : 'offline'); })
            .catch(() => { if (live)
            setRecognizer('offline'); });
        return () => { live = false; };
    }, [language]);
    const stopTimers = () => {
        if (timerRef.current)
            window.clearInterval(timerRef.current);
        timerRef.current = null;
    };
    const stopCamera = useCallback(() => {
        stopTimers();
        streamRef.current?.getTracks().forEach((track) => track.stop());
        streamRef.current = null;
        if (videoRef.current)
            videoRef.current.srcObject = null;
        setHandOverlay(null);
        setCamera((current) => (current === 'blocked' ? 'blocked' : 'off'));
    }, []);
    const stopStream = useCallback(() => {
        liveRef.current?.close();
        liveRef.current = null;
        stopCamera();
    }, [stopCamera]);
    const clear = useCallback(() => {
        reviewingRef.current = false;
        pendingSendRef.current = null;
        setSentence('');
        setLatest('');
        setHandOverlay(null);
        setSignNumber(1);
        setRemaining(5);
        setWaitingForNextPose(false);
        setCompleted(false);
        setCanUndo(false);
        setIsUndoing(false);
        setIsFinishing(false);
    }, []);
    /** Resolves to false when the camera or recogniser could not start. */
    const start = useCallback(async () => {
        if (liveRef.current)
            stopStream();
        clear();
        cancelledRef.current = false;
        if (!window.isSecureContext || !navigator.mediaDevices?.getUserMedia) {
            setCamera('blocked');
            errorRef.current('ကင်မရာသုံးရန် HTTPS လိပ်စာဖြင့် ဖွင့်ရပါမည်။ (npm run dev:clinic)');
            return false;
        }
        setCamera('starting');
        if (!(await checkRecognizer())) {
            setCamera('off');
            errorRef.current('လက်ဟန်မှတ်သားသည့် AI server မဖွင့်ရသေးပါ။ (npm run dev:ai)');
            return false;
        }
        try {
            streamRef.current = await navigator.mediaDevices.getUserMedia({
                video: { facingMode: 'user', width: { ideal: 1280 }, height: { ideal: 720 } },
                audio: false,
            });
            if (cancelledRef.current) {
                streamRef.current.getTracks().forEach((track) => track.stop());
                streamRef.current = null;
                setCamera('off');
                return false;
            }
            setCamera('on');
            return true;
        }
        catch {
            setCamera('blocked');
            errorRef.current('ကင်မရာကို ဖွင့်မရပါ။ Camera ခွင့်ပြုချက်ကို စစ်ဆေးပါ။');
            return false;
        }
    }, [checkRecognizer, clear, stopStream]);
    // Once the <video> is mounted with the stream, start streaming frames.
    useEffect(() => {
        if (camera !== 'on')
            return;
        const video = videoRef.current;
        const stream = streamRef.current;
        if (!video || !stream)
            return;
        video.srcObject = stream;
        let started = false;
        const onUpdate = (update) => {
            if (liveRef.current !== connection)
                return;
            setRemaining(Math.max(0, Math.ceil(update.sign_remaining)));
            setSignNumber(update.sign_number);
            setHands(update.hands);
            setWaitingForNextPose(update.waiting_for_next_pose ?? false);
            setHandOverlay(update.hand_overlay ?? null);
            setSentence(update.myanmar);
            setLatest(update.latest);
            setCanUndo(update.can_undo);
            if (update.action === 'undo_last')
                setIsUndoing(false);
            if (update.completed) {
                const send = pendingSendRef.current;
                pendingSendRef.current = null;
                setIsFinishing(false);
                if (send && update.myanmar.trim()) {
                    send(update.myanmar);
                    return;
                }
                if (!reviewingRef.current) {
                    reviewingRef.current = true;
                    cancelledRef.current = true;
                    setCompleted(true);
                    stopCamera();
                }
            }
        };
        const connection = connectLiveTranslator(onUpdate, (message) => {
            if (liveRef.current !== connection)
                return;
            pendingSendRef.current = null;
            setIsFinishing(false);
            setIsUndoing(false);
            setHandOverlay(null);
            if (!cancelledRef.current || reviewingRef.current)
                errorRef.current(message);
        }, language);
        liveRef.current = connection;
        const grab = () => {
            void captureVideoFrame(video).then((blob) => {
                if (blob && !cancelledRef.current && liveRef.current === connection)
                    connection.sendFrame(blob);
            });
        };
        const begin = () => {
            if (started || cancelledRef.current)
                return;
            started = true;
            grab();
            timerRef.current = window.setInterval(grab, LIVE_FRAME_MS);
        };
        const onReady = () => { void video.play().then(begin).catch(begin); };
        video.addEventListener('loadedmetadata', onReady);
        if (video.readyState >= 1)
            onReady();
        return () => {
            video.removeEventListener('loadedmetadata', onReady);
            stopTimers();
            if (reviewingRef.current && liveRef.current === connection)
                return;
            connection.close();
            if (liveRef.current === connection)
                liveRef.current = null;
        };
    }, [camera, language, stopCamera]);
    const restart = useCallback(() => {
        liveRef.current?.reset();
        clear();
    }, [clear]);
    const undoLast = useCallback(() => {
        if (liveRef.current?.undoLast())
            setIsUndoing(true);
        else
            errorRef.current('နောက်ဆုံးလက်ဟန်ကို ဖျက်မရပါ။ AI ချိတ်ဆက်မှုကို စစ်ဆေးပါ။');
    }, []);
    const send = useCallback((onSend) => {
        if (pendingSendRef.current)
            return;
        if (reviewingRef.current) {
            if (sentence.trim())
                onSend(sentence);
            return;
        }
        if (!liveRef.current?.complete()) {
            errorRef.current('လက်ဟန်စာကို ပို့မရပါ။ AI ချိတ်ဆက်မှုကို စစ်ဆေးပါ။');
            return;
        }
        // Wait for the server to classify the current round before sending its text.
        pendingSendRef.current = onSend;
        setIsFinishing(true);
    }, [sentence]);
    const cancel = useCallback(() => {
        cancelledRef.current = true;
        stopStream();
        clear();
    }, [clear, stopStream]);
    useEffect(() => () => {
        cancelledRef.current = true;
        pendingSendRef.current = null;
        stopTimers();
        liveRef.current?.close();
        streamRef.current?.getTracks().forEach((track) => track.stop());
    }, []);
    return {
        videoRef, camera, recognizer, sentence, latest, hands, handOverlay, waitingForNextPose, signNumber, remaining,
        completed, canUndo, isUndoing, isFinishing, start, restart, undoLast, send, cancel, clear,
    };
}
