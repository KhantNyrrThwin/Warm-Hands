"""Warm Hands AI bridge: the React camera streams frames for live LSTM translation."""

from __future__ import annotations

import asyncio
import os
import sys
import threading
from collections.abc import Callable
from pathlib import Path

WH_ROOT = Path(os.environ.get("WH_ROOT", Path(__file__).resolve().parent.parent)).resolve()
if not (WH_ROOT / "sign_app").is_dir():
    raise SystemExit(f"Python sign model not found at {WH_ROOT}. Set WH_ROOT.")
sys.path.insert(0, str(WH_ROOT))

import cv2
import numpy as np
import uvicorn
from fastapi import FastAPI, File, HTTPException, UploadFile, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from sign_app.classifier import SignClassifier
from sign_app.languages import get_profile
from sign_app.msl_dataset import display_name
from sign_app.features import CLIP_SECONDS, FEATURE_SIZE
from sign_app.myanmar_grammar import compose_clinic_sentence, correct_myanmar as correct_labels
from sign_app.landmarks import FrameTrack, LandmarkTracker
from sign_app.live import LiveTranslator
from sign_app.msl77_live import Msl77Live, Msl77Model
from msl77_signs import MODEL_PATH as MSL77_PATH, RECORD_SECONDS as MSL77_SECONDS
from sign_app.phrase import recognize_phrase, split_gloss
from sign_app.setup_assets import ensure_landmark_assets

app = FastAPI(title="Warm Hands AI", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=r"http://(localhost|127\.0\.0\.1):\d+",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

_lock = threading.Lock()
_tracker: LandmarkTracker | None = None
_load_error = ""
_classifiers: dict[str, SignClassifier] = {}
_msl77: Msl77Model | None = None
# Myanmar uses the trained 79-sign model (models/msl77_model.pt) when it exists.
# Set WH_LEGACY_MODEL=1 to go back to the old five-sign checkpoint.
USE_MSL77 = os.environ.get("WH_LEGACY_MODEL") != "1"
MAX_INFER_FRAMES = 24
REMOVED_CLINIC_GLOSSES = {"thank you", "please", "help"}


def _parse_label(label: str) -> dict:
    text = label
    english = label
    if "  (" in label and label.endswith(")"):
        text, rest = label.rsplit("  (", 1)
        english = rest[:-1]
    return {"text": text, "gloss": label, "english": english}


def _clinic_gloss_enabled(label: str) -> bool:
    key = _parse_label(label)["english"].strip().casefold().replace("_", " ")
    return key not in REMOVED_CLINIC_GLOSSES


def _startup() -> None:
    global _tracker, _load_error
    try:
        ensure_landmark_assets()
        _tracker = LandmarkTracker()
        try:
            correct_labels(["hello"])
        except Exception:
            pass
        _load_error = ""
    except Exception as exc:  # noqa: BLE001
        _load_error = str(exc)


@app.on_event("startup")
def on_startup() -> None:
    _startup()


def _wants_msl77(language: str) -> bool:
    return USE_MSL77 and language == "myanmar" and MSL77_PATH.exists()


def _require_msl77() -> tuple[LandmarkTracker, Msl77Model]:
    global _msl77
    if _load_error or _tracker is None:
        raise HTTPException(status_code=503, detail=_load_error or "Camera tracker is not ready.")
    with _lock:
        if _msl77 is None:
            try:
                _msl77 = Msl77Model(MSL77_PATH)
            except Exception as exc:  # noqa: BLE001
                raise HTTPException(status_code=503, detail=f"Could not load {MSL77_PATH.name}: {exc}") from exc
    return _tracker, _msl77


def _msl77_step(session: Msl77Live, data: bytes) -> dict:
    tracker = _tracker
    if tracker is None:
        raise RuntimeError("Camera tracker is not ready.")
    rgb = _decode_image(data)
    if rgb is None:
        return session.snapshot(hands=False)
    rgb = _shrink(rgb, 480)
    if not rgb.flags["C_CONTIGUOUS"]:
        rgb = np.ascontiguousarray(rgb)
    with _lock:
        track = tracker.process(rgb)
    payload = session.step(track.features, bool(track.left_hand), bool(track.right_hand))
    return _add_hand_overlay(payload, track, rgb)


def _add_hand_overlay(payload: dict, track: FrameTrack, rgb: np.ndarray) -> dict:
    height, width = rgb.shape[:2]
    payload["hand_overlay"] = {
        "width": width,
        "height": height,
        "left": [[point.x * width, point.y * height] for point in track.left_hand],
        "right": [[point.x * width, point.y * height] for point in track.right_hand],
    }
    return payload


def _track_overlay(data: bytes) -> dict:
    rgb = _decode_image(data)
    if rgb is None or _tracker is None:
        return {}
    rgb = np.ascontiguousarray(_shrink(rgb))
    with _lock:
        track = _tracker.process(rgb)
    return _add_hand_overlay({}, track, rgb)


def _require_ready(language: str = "myanmar") -> tuple[LandmarkTracker, SignClassifier]:
    try:
        profile = get_profile(language)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if _load_error or _tracker is None:
        raise HTTPException(status_code=503, detail=_load_error or "Camera tracker is not ready.")
    if not profile.checkpoint.exists():
        raise HTTPException(status_code=503, detail=f"Missing recognition checkpoint: models/{profile.checkpoint.name}.")
    with _lock:
        if language not in _classifiers:
            try:
                classifier = SignClassifier(profile.checkpoint)
                try:
                    expected = [display_name(item) for item in profile.glosses()]
                except FileNotFoundError:
                    # Standalone checkpoints already include their ordered labels.
                    expected = classifier.glosses
            except (OSError, ValueError, KeyError) as exc:
                raise HTTPException(status_code=503, detail=f"Could not load {profile.checkpoint.name}: {exc}") from exc
            if classifier.glosses != expected:
                raise HTTPException(status_code=503, detail=f"Label definitions do not match {profile.checkpoint.name}.")
            _classifiers[language] = classifier
    return _tracker, _classifiers[language]


def _live_step(session: LiveTranslator, data: bytes) -> dict:
    tracker = _tracker
    if tracker is None:
        raise RuntimeError("Camera tracker is not ready.")
    rgb = _decode_image(data)
    if rgb is None:
        return session.snapshot(hands=False)
    rgb = _shrink(rgb)
    if not rgb.flags["C_CONTIGUOUS"]:
        rgb = np.ascontiguousarray(rgb)
    with _lock:
        track = tracker.process(rgb)
    payload = session.step_features(track.features, track.hands_present)
    return _add_hand_overlay(payload, track, rgb)


@app.websocket("/api/live")
async def live(socket: WebSocket, language: str = "myanmar", tracking_only: bool = False) -> None:
    await socket.accept()
    if tracking_only:
        if _tracker is None:
            await socket.send_json({"error": _load_error or "Camera tracker is not ready."})
            await socket.close()
            return
        try:
            while True:
                data = await socket.receive_bytes()
                await socket.send_json(await asyncio.to_thread(_track_overlay, data))
        except WebSocketDisconnect:
            return
    if _wants_msl77(language):
        await _live_msl77(socket)
        return
    try:
        _, classifier = _require_ready(language)
    except HTTPException as exc:
        await socket.send_json({"error": exc.detail})
        await socket.close()
        return
    session = LiveTranslator(classifier, accepts_label=_clinic_gloss_enabled, format_sentence=compose_clinic_sentence)
    await _serve_live_session(socket, session, lambda data: _live_step(session, data))


async def _live_msl77(socket: WebSocket) -> None:
    try:
        _, model = _require_msl77()
    except HTTPException as exc:
        await socket.send_json({"error": exc.detail})
        await socket.close()
        return
    session = Msl77Live(model)
    await _serve_live_session(socket, session, lambda data: _msl77_step(session, data))


async def _serve_live_session(
    socket: WebSocket,
    session: LiveTranslator | Msl77Live,
    step: Callable[[bytes], dict],
) -> None:
    try:
        while True:
            try:
                # Review has no countdown and still accepts edits before Send.
                message = await asyncio.wait_for(socket.receive(), timeout=None if session.completed else 0.5)
            except asyncio.TimeoutError:
                await socket.send_json(await asyncio.to_thread(session.check_idle))
                continue
            if message.get("type") == "websocket.disconnect":
                break
            text = message.get("text")
            if text == "reset":
                await socket.send_json(session.reset())
                continue
            if text == "complete":
                await socket.send_json(await asyncio.to_thread(session.complete))
                continue
            if text == "undo_last":
                await socket.send_json({**session.undo_last(), "action": "undo_last"})
                continue
            data = message.get("bytes")
            if not data or session.completed:
                continue
            try:
                payload = await asyncio.to_thread(step, data)
            except Exception as exc:  # noqa: BLE001
                payload = {**session.snapshot(hands=False), "error": str(exc)}
            await socket.send_json(payload)
    except WebSocketDisconnect:
        return


# ---------------------------------------------------------------------------
# Clinic conversation rooms: a doctor device and a patient device on the same
# Wi-Fi/hotspot join one room code and every chat message is relayed between
# them. Rooms live in memory only; nothing is written to disk.
# ---------------------------------------------------------------------------

ROOM_HISTORY_LIMIT = 200
ROLES = ("doctor", "patient")


class _Room:
    def __init__(self) -> None:
        self.sockets: dict[WebSocket, str] = {}
        self.history: list[dict] = []

    def presence(self) -> dict:
        joined = set(self.sockets.values())
        return {"type": "presence", **{role: role in joined for role in ROLES}}

    async def broadcast(self, payload: dict, skip: WebSocket | None = None) -> None:
        for peer in list(self.sockets):
            if peer is skip:
                continue
            try:
                await peer.send_json(payload)
            except Exception:  # noqa: BLE001 - a dropped peer is cleaned up on its own disconnect
                pass


_rooms: dict[str, _Room] = {}


def _lan_addresses() -> list[str]:
    import socket

    found: list[str] = []
    try:
        probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        probe.connect(("10.255.255.255", 1))  # no packet is sent; picks the LAN interface
        found.append(probe.getsockname()[0])
        probe.close()
    except OSError:
        pass
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            address = info[4][0]
            if address not in found and not address.startswith("127."):
                found.append(address)
    except OSError:
        pass
    return found


@app.get("/api/network")
def network() -> dict:
    return {"addresses": _lan_addresses()}


@app.websocket("/api/room/{code}")
async def room(socket: WebSocket, code: str, role: str = "doctor") -> None:
    await socket.accept()
    if role not in ROLES or not code.isdigit() or len(code) != 4:
        await socket.send_json({"type": "error", "error": "Invalid room code or role."})
        await socket.close()
        return
    current = _rooms.setdefault(code, _Room())
    current.sockets[socket] = role
    try:
        await socket.send_json({"type": "history", "messages": current.history})
        await current.broadcast(current.presence())
        while True:
            data = await socket.receive_json()
            if data.get("type") == "ping":
                await socket.send_json({"type": "pong"})
                continue
            if data.get("type") != "message" or not isinstance(data.get("message"), dict):
                continue
            message = data["message"]
            if message.get("from") != role:
                continue
            current.history.append(message)
            del current.history[:-ROOM_HISTORY_LIMIT]
            await current.broadcast({"type": "message", "message": message}, skip=socket)
            await socket.send_json({"type": "ack", "id": message.get("id")})
    except (WebSocketDisconnect, RuntimeError, ValueError):
        pass
    finally:
        current.sockets.pop(socket, None)
        if current.sockets:
            await current.broadcast(current.presence())
        elif not current.history:
            _rooms.pop(code, None)


@app.get("/api/health")
def health(language: str = "myanmar") -> dict:
    if _wants_msl77(language):
        try:
            _, model = _require_msl77()
            return {"ok": True, "clip_seconds": MSL77_SECONDS, "language": language, "model": model.path.name,
                    "is_msl": True, "glosses": model.labels, "metrics": model.metrics, "error": None}
        except HTTPException as exc:
            return {"ok": False, "clip_seconds": MSL77_SECONDS, "language": language, "error": exc.detail}
    try:
        _, classifier = _require_ready(language)
        return {"ok": True, "clip_seconds": CLIP_SECONDS, "language": language,
                "model": classifier.path.name, "is_msl": classifier.is_msl,
                "glosses": [_parse_label(name) for name in classifier.glosses if _clinic_gloss_enabled(name)],
                "metrics": classifier.metrics, "error": None}
    except HTTPException as exc:
        if exc.status_code == 400:
            raise
        return {"ok": False, "clip_seconds": CLIP_SECONDS, "language": language, "error": exc.detail}


def _decode_image(data: bytes) -> np.ndarray | None:
    arr = np.frombuffer(data, dtype=np.uint8)
    bgr = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    if bgr is None:
        return None
    return cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)


def _decode_video(data: bytes) -> list[np.ndarray]:
    tmp = Path(os.environ.get("TEMP", ".")) / "warmhands_clip.webm"
    tmp.write_bytes(data)
    cap = cv2.VideoCapture(str(tmp))
    frames: list[np.ndarray] = []
    try:
        if not cap.isOpened():
            return frames
        while True:
            ok, bgr = cap.read()
            if not ok:
                break
            frames.append(cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB))
    finally:
        cap.release()
        tmp.unlink(missing_ok=True)
    return frames


def _even_sample(items: list, count: int) -> list:
    if len(items) <= count:
        return items
    last = len(items) - 1
    return [items[round(i * last / (count - 1))] for i in range(count)]


def _shrink(rgb: np.ndarray, max_width: int = 320) -> np.ndarray:
    height, width = rgb.shape[:2]
    if width <= max_width:
        return rgb
    scale = max_width / width
    return cv2.resize(rgb, (max_width, max(1, int(height * scale))), interpolation=cv2.INTER_AREA)


def _predict_rgb_frames(frames: list[np.ndarray], language: str = "myanmar") -> dict:
    tracker, classifier = _require_ready(language)
    frames = [_shrink(frame) for frame in _even_sample(frames, MAX_INFER_FRAMES)]
    if len(frames) < 8:
        raise HTTPException(status_code=400, detail="Clip too short. Please sign for the full 5 seconds.")
    features: list[np.ndarray] = []
    hands = 0
    with _lock:
        for rgb in frames:
            if not rgb.flags["C_CONTIGUOUS"]:
                rgb = np.ascontiguousarray(rgb)
            track = tracker.process(rgb)
            if track.features.shape != (FEATURE_SIZE,):
                continue
            features.append(track.features)
            if track.hands_present:
                hands += 1
    if len(features) < 8:
        raise HTTPException(status_code=400, detail="Could not read enough frames from the clip.")
    sequence = np.stack(features)
    if classifier.is_msl:
        sentence, parts = recognize_phrase(classifier, sequence)
        if not parts or not sentence or any(not _clinic_gloss_enabled(label) for label, _ in parts):
            raise HTTPException(status_code=422, detail="No prediction from the sign model.")
        keys = [split_gloss(label)[0] for label, _conf in parts]
        if len(parts) == 1:
            ranked = classifier.predict(sequence, top_k=5)
            alternatives = [{**_parse_label(name), "confidence": conf} for name, conf in ranked
                            if _clinic_gloss_enabled(name)]
            top = _parse_label(parts[0][0])
            top["text"] = sentence
        else:
            alternatives = [
                {
                    "text": split_gloss(label)[1],
                    "gloss": label,
                    "english": split_gloss(label)[0],
                    "confidence": conf,
                }
                for label, conf in parts
            ]
            top = {"text": sentence, "gloss": " + ".join(keys), "english": " ".join(keys)}
        confidence = min(conf for _label, conf in parts)
    else:
        ranked = classifier.predict(sequence, top_k=5)
        if not ranked or not _clinic_gloss_enabled(ranked[0][0]):
            raise HTTPException(status_code=422, detail="No prediction from the sign model.")
        top = _parse_label(ranked[0][0])
        confidence = ranked[0][1]
        alternatives = [{**_parse_label(name), "confidence": conf} for name, conf in ranked
                        if _clinic_gloss_enabled(name)]
    if classifier.is_msl:
        grammar = correct_labels([label for label, _conf in parts])
    else:
        grammar = correct_labels([ranked[0][0]])
    return {
        **top,
        "text": grammar,
        "myanmar": grammar,
        "confidence": confidence,
        "hands_ratio": hands / max(len(features), 1),
        "frame_count": len(features),
        "clip_seconds": CLIP_SECONDS,
        "alternatives": alternatives,
        "grammar": grammar,
        "model": classifier.path.name,
    }


@app.post("/api/recognize")
async def recognize(
    language: str = "myanmar",
    frames: list[UploadFile] = File(default=[]),
    video: UploadFile | None = File(default=None),
) -> dict:
    rgb_frames: list[np.ndarray] = []
    if frames:
        for item in _even_sample(frames, MAX_INFER_FRAMES):
            rgb = _decode_image(await item.read())
            if rgb is not None:
                rgb_frames.append(rgb)
    if not rgb_frames and video is not None:
        rgb_frames = _decode_video(await video.read())
    if not rgb_frames:
        raise HTTPException(status_code=400, detail="Send JPEG frames from the 5-second recording.")
    return _predict_rgb_frames(rgb_frames, language)


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=int(os.environ.get("WH_AI_PORT", "8000")))
