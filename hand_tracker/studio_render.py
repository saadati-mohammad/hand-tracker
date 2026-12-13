"""Premium dark-stage OpenCV renderer for the Air Violin Studio desktop UI."""

from __future__ import annotations

import math

import cv2
import numpy as np

from .calibration import CalibrationProfile, virtual_bow_axis, virtual_fingerboard
from .instrument import FINGER_LANDMARKS
from .music import PerformanceState
from .practice import PracticeSession, midi_name
from .settings import StudioSettings

WIDTH, HEIGHT = 1280, 760
BG_TOP = (17, 19, 29)
BG_BOTTOM = (8, 10, 16)
CARD = (28, 31, 42)
CARD_DARK = (20, 23, 33)
GOLD = (85, 178, 242)
GOLD_BRIGHT = (118, 213, 255)
CREAM = (227, 235, 242)
MUTED = (143, 153, 168)
TEAL = (137, 207, 186)
RED = (97, 103, 230)


class StudioRenderer:
    """Draw screens from real tracking/music state; never fabricates sensor data."""

    def __init__(self, width: int = WIDTH, height: int = HEIGHT):
        self.width = max(900, int(width))
        self.height = max(600, int(height))

    def _canvas(self):
        top = np.array(BG_TOP, dtype=np.float32)
        bottom = np.array(BG_BOTTOM, dtype=np.float32)
        mix = np.linspace(0.0, 1.0, self.height, dtype=np.float32)[:, None, None]
        rows = top[None, None, :] * (1.0 - mix) + bottom[None, None, :] * mix
        return np.broadcast_to(rows, (self.height, self.width, 3)).astype(np.uint8).copy()

    @staticmethod
    def _text(image, text, xy, scale=0.55, color=CREAM, thickness=1, font=cv2.FONT_HERSHEY_SIMPLEX):
        cv2.putText(image, str(text), tuple(map(int, xy)), font, scale, color, thickness, cv2.LINE_AA)

    @staticmethod
    def _card(image, rect, color=CARD, border=None, radius=16):
        x, y, w, h = map(int, rect)
        x1, y1, x2, y2 = x, y, x + w, y + h
        cv2.rectangle(image, (x1 + radius, y1), (x2 - radius, y2), color, -1, cv2.LINE_AA)
        cv2.rectangle(image, (x1, y1 + radius), (x2, y2 - radius), color, -1, cv2.LINE_AA)
        for center in (
            (x1 + radius, y1 + radius),
            (x2 - radius, y1 + radius),
            (x1 + radius, y2 - radius),
            (x2 - radius, y2 - radius),
        ):
            cv2.circle(image, center, radius, color, -1, cv2.LINE_AA)
        if border is not None:
            cv2.rectangle(image, (x1, y1), (x2, y2), border, 1, cv2.LINE_AA)

    def _header(self, canvas, page, audio_ready, camera_error=None, recording=False):
        cv2.rectangle(canvas, (0, 0), (self.width, 68), (14, 16, 24), -1)
        cv2.line(canvas, (0, 67), (self.width, 67), (48, 51, 64), 1, cv2.LINE_AA)
        cv2.circle(canvas, (38, 34), 16, GOLD, 2, cv2.LINE_AA)
        self._text(canvas, "AV", (26, 39), 0.46, GOLD_BRIGHT, 1, cv2.FONT_HERSHEY_DUPLEX)
        self._text(canvas, "AIR VIOLIN", (67, 31), 0.59, CREAM, 1, cv2.FONT_HERSHEY_DUPLEX)
        self._text(canvas, "STUDIO", (67, 49), 0.38, MUTED, 1)
        page_label = {
            "home": "WELCOME",
            "live": "LIVE PERFORMANCE",
            "practice": "PRACTICE STUDIO",
            "calibration": "CALIBRATION",
            "settings": "SETTINGS",
            "summary": "SESSION SUMMARY",
        }.get(page, page.upper())
        self._text(canvas, page_label, (370, 39), 0.48, MUTED, 1)
        if camera_error:
            self._pill(canvas, "CAMERA ISSUE", (self.width - 340, 22), RED)
        else:
            self._pill(canvas, "LOCAL VISION", (self.width - 360, 22), TEAL)
        if recording:
            self._pill(canvas, "REC", (self.width - 204, 22), RED)
        elif audio_ready:
            self._pill(canvas, "AUDIO READY", (self.width - 204, 22), GOLD)
        else:
            self._pill(canvas, "AUDIO OFFLINE", (self.width - 204, 22), MUTED)

    def _pill(self, image, text, origin, color):
        x, y = map(int, origin)
        (tw, _), _ = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, 0.38, 1)
        w = tw + 24
        cv2.rectangle(image, (x, y), (x + w, y + 25), (34, 38, 50), -1, cv2.LINE_AA)
        cv2.circle(image, (x + 12, y + 12), 3, color, -1, cv2.LINE_AA)
        self._text(image, text, (x + 21, y + 17), 0.38, CREAM, 1)

    @staticmethod
    def _camera_point(point, rect, transform=None):
        x, y, w, h = rect
        px, py = point
        if transform is not None:
            crop_x, crop_y, crop_w, crop_h = transform
            px = (px - crop_x) / max(crop_w, 1e-6)
            py = (py - crop_y) / max(crop_h, 1e-6)
        return (int(x + px * w), int(y + py * h))

    def _camera_panel(
        self,
        canvas,
        frame,
        profile,
        instrument_hand,
        state,
        body_visible=False,
        hands_count=0,
        show_landmarks=False,
    ):
        x, y, w, h = 34, 96, 700, 406
        self._card(canvas, (x, y, w, h), CARD_DARK, (47, 51, 65))
        inner = (x + 8, y + 8, w - 16, h - 42)
        ix, iy, iw, ih = inner
        if frame is None:
            self._card(canvas, inner, (16, 19, 28))
            self._text(canvas, "Waiting for webcam frames", (ix + 175, iy + 170), 0.7, CREAM, 1)
            self._text(
                canvas,
                "Check camera permission, connection and selection.",
                (ix + 125, iy + 202),
                0.42,
                MUTED,
                1,
            )
        else:
            source_h, source_w = frame.shape[:2]
            target_aspect = iw / ih
            source_aspect = source_w / max(source_h, 1)
            if source_aspect > target_aspect:
                crop_w = target_aspect / source_aspect
                transform = ((1.0 - crop_w) / 2.0, 0.0, crop_w, 1.0)
                x0 = int(source_w * transform[0])
                crop_width = max(1, int(source_w * crop_w))
                cropped = frame[:, x0 : x0 + crop_width]
            else:
                crop_h = source_aspect / target_aspect
                transform = (0.0, (1.0 - crop_h) / 2.0, 1.0, crop_h)
                y0 = int(source_h * transform[1])
                crop_height = max(1, int(source_h * crop_h))
                cropped = frame[y0 : y0 + crop_height, :]
            resized = cv2.resize(
                cropped, (iw, ih), interpolation=cv2.INTER_AREA if cropped.shape[1] > iw else cv2.INTER_LINEAR
            )
            canvas[iy : iy + ih, ix : ix + iw] = resized
            # A subtle shade behind the top camera label improves contrast.
            overlay = canvas.copy()
            cv2.rectangle(overlay, (ix, iy), (ix + iw, iy + 32), (8, 11, 17), -1)
            cv2.addWeighted(overlay, 0.68, canvas, 0.32, 0.0, canvas)
            self._text(canvas, "MIRRORED CAMERA PREVIEW", (ix + 13, iy + 21), 0.38, CREAM, 1)
            if show_landmarks and instrument_hand is not None:
                self._draw_hand_points(canvas, instrument_hand, inner, transform)
            self._draw_fingerboard(canvas, inner, profile, state, transform, instrument_hand)
            if profile.bow_ready:
                bow_start, bow_end, _ = virtual_bow_axis(profile)
                bow_p0 = self._camera_point(bow_start, inner, transform)
                bow_p1 = self._camera_point(bow_end, inner, transform)
                cv2.line(canvas, bow_p0, bow_p1, TEAL, 2, cv2.LINE_AA)
                cv2.circle(canvas, bow_p0, 5, TEAL, -1, cv2.LINE_AA)
                cv2.circle(canvas, bow_p1, 5, TEAL, -1, cv2.LINE_AA)
                self._text(canvas, "BOW AXIS", (bow_p0[0] + 7, bow_p0[1] - 8), 0.28, TEAL, 1)
        label = "CAMERA PREVIEW" if frame is not None else "CAMERA PREVIEW - NO FRAME"
        self._text(canvas, label, (x + 15, y + h - 13), 0.36, MUTED, 1)
        body_label = "BODY LOCKED" if body_visible else "BODY NOT FOUND"
        hand_label = f"{hands_count} HAND{'S' if hands_count != 1 else ''}"
        self._text(
            canvas,
            f"{body_label}  /  {hand_label}",
            (x + w - 220, y + h - 13),
            0.34,
            TEAL if body_visible else MUTED,
            1,
        )
        return inner

    def _draw_fingerboard(self, canvas, rect, profile, state, transform=None, instrument_hand=None):
        nut, bridge, calibrated = virtual_fingerboard(profile)
        p0 = self._camera_point(nut, rect, transform)
        p1 = self._camera_point(bridge, rect, transform)
        dx, dy = p1[0] - p0[0], p1[1] - p0[1]
        length = math.hypot(dx, dy)
        if length < 8:
            return
        vx, vy = -dy / length, dx / length
        spacing = max(5.0, length * 0.036)
        colors = (GOLD, (154, 168, 190), GOLD, (169, 187, 207))
        for index, string in enumerate(("G", "D", "A", "E")):
            offset = (index - 1.5) * spacing
            start = (int(p0[0] + vx * offset), int(p0[1] + vy * offset))
            end = (int(p1[0] + vx * offset), int(p1[1] + vy * offset))
            bright = state is not None and state.playing and state.string_name == string
            color = GOLD_BRIGHT if bright else colors[index]
            thickness = 3 if bright else 1
            cv2.line(canvas, start, end, color, thickness, cv2.LINE_AA)
            self._text(canvas, string, (start[0] + 3, start[1] - 4), 0.31, color, 1)
        cv2.circle(canvas, p0, 6, GOLD_BRIGHT if calibrated else MUTED, -1, cv2.LINE_AA)
        cv2.circle(canvas, p1, 6, GOLD_BRIGHT if calibrated else MUTED, -1, cv2.LINE_AA)
        self._text(canvas, "NUT", (p0[0] + 8, p0[1] + 16), 0.30, CREAM, 1)
        self._text(canvas, "BRIDGE", (p1[0] + 7, p1[1] + 16), 0.30, CREAM, 1)
        if state is not None and state.playing and instrument_hand is not None:
            if state.finger == "open":
                indices = (0, 5, 9, 13, 17)
                point = (
                    sum(float(instrument_hand[i].x) for i in indices) / len(indices),
                    sum(float(instrument_hand[i].y) for i in indices) / len(indices),
                )
            elif state.finger in FINGER_LANDMARKS:
                tip_index = FINGER_LANDMARKS[state.finger][2]
                point = (float(instrument_hand[tip_index].x), float(instrument_hand[tip_index].y))
            else:
                point = None
            if point is not None:
                marker = self._camera_point(point, rect, transform)
                cv2.circle(canvas, marker, 10, (42, 109, 158), 2, cv2.LINE_AA)
                cv2.circle(canvas, marker, 5, GOLD_BRIGHT, -1, cv2.LINE_AA)
        if not calibrated:
            self._text(
                canvas, "2D FALLBACK - CALIBRATE FOR YOUR POSTURE", (p0[0] + 10, p0[1] - 18), 0.30, GOLD, 1
            )

    @staticmethod
    def _draw_hand_points(canvas, hand, rect, transform=None):
        for _finger, (_mcp, _pip, tip) in FINGER_LANDMARKS.items():
            point = StudioRenderer._camera_point((float(hand[tip].x), float(hand[tip].y)), rect, transform)
            cv2.circle(canvas, point, 4, GOLD_BRIGHT, -1, cv2.LINE_AA)
            cv2.circle(canvas, point, 8, (47, 113, 163), 1, cv2.LINE_AA)

    def _violin_illustration(self, canvas, state, origin=(984, 123), scale=1.0):
        cx, top = origin
        s = scale
        body_top = int(top + 240 * s)
        body_bottom = int(top + 430 * s)
        body = np.array(
            [
                [cx - 52 * s, body_top - 30 * s],
                [cx - 86 * s, body_top - 5 * s],
                [cx - 99 * s, body_top + 29 * s],
                [cx - 84 * s, body_top + 59 * s],
                [cx - 71 * s, body_top + 77 * s],
                [cx - 93 * s, body_top + 105 * s],
                [cx - 103 * s, body_top + 139 * s],
                [cx - 88 * s, body_top + 171 * s],
                [cx - 45 * s, body_bottom],
                [cx, body_bottom + 6 * s],
                [cx + 45 * s, body_bottom],
                [cx + 88 * s, body_top + 171 * s],
                [cx + 103 * s, body_top + 139 * s],
                [cx + 93 * s, body_top + 105 * s],
                [cx + 71 * s, body_top + 77 * s],
                [cx + 84 * s, body_top + 59 * s],
                [cx + 99 * s, body_top + 29 * s],
                [cx + 86 * s, body_top - 5 * s],
                [cx + 52 * s, body_top - 30 * s],
                [cx + 33 * s, top + 205 * s],
                [cx - 33 * s, top + 205 * s],
            ],
            dtype=np.int32,
        )
        body[:, 0] = body[:, 0].astype(np.int32)
        body[:, 1] = body[:, 1].astype(np.int32)
        cv2.fillPoly(canvas, [body], (49, 61, 80), cv2.LINE_AA)
        cv2.polylines(canvas, [body], True, GOLD, 2, cv2.LINE_AA)
        # Neck, fingerboard and scroll.
        cv2.rectangle(
            canvas,
            (int(cx - 27 * s), int(top + 45 * s)),
            (int(cx + 27 * s), int(top + 260 * s)),
            (47, 54, 70),
            -1,
        )
        cv2.rectangle(
            canvas,
            (int(cx - 18 * s), int(top + 35 * s)),
            (int(cx + 18 * s), int(top + 260 * s)),
            (17, 21, 30),
            -1,
        )
        cv2.rectangle(
            canvas, (int(cx - 31 * s), int(top + 27 * s)), (int(cx + 31 * s), int(top + 49 * s)), GOLD, 2
        )
        cv2.ellipse(
            canvas, (int(cx), int(top + 14 * s)), (int(24 * s), int(26 * s)), 0, 0, 360, GOLD, 2, cv2.LINE_AA
        )
        cv2.circle(canvas, (int(cx), int(top + 14 * s)), max(2, int(5 * s)), GOLD, 1, cv2.LINE_AA)
        # Four strings, extended over body to the tailpiece.
        active_index = {"G": 0, "D": 1, "A": 2, "E": 3}.get(state.string_name, -1) if state else -1
        for index in range(4):
            offset = (index - 1.5) * 8 * s
            p1 = (int(cx + offset * 0.35), int(top + 47 * s))
            p2 = (int(cx + offset * 0.66), int(body_bottom - 25 * s))
            color = GOLD_BRIGHT if state and state.playing and index == active_index else (153, 164, 179)
            cv2.line(canvas, p1, p2, color, 2 if color == GOLD_BRIGHT else 1, cv2.LINE_AA)
        # Bridge, tailpiece and f-holes.
        cv2.line(
            canvas,
            (int(cx - 31 * s), int(top + 366 * s)),
            (int(cx + 31 * s), int(top + 366 * s)),
            GOLD_BRIGHT,
            3,
            cv2.LINE_AA,
        )
        tail = np.array(
            [
                [cx - 20 * s, top + 377 * s],
                [cx + 20 * s, top + 377 * s],
                [cx + 12 * s, top + 425 * s],
                [cx - 12 * s, top + 425 * s],
            ],
            dtype=np.int32,
        )
        cv2.fillPoly(canvas, [tail], (27, 31, 43), cv2.LINE_AA)
        for sign in (-1, 1):
            x = int(cx + sign * 45 * s)
            y = int(top + 322 * s)
            cv2.ellipse(canvas, (x, y), (int(5 * s), int(30 * s)), sign * 7, 0, 360, GOLD, 2, cv2.LINE_AA)
            cv2.circle(canvas, (x, y - int(18 * s)), max(2, int(3 * s)), GOLD, -1, cv2.LINE_AA)
        # The bow responds to measured direction and movement intensity.
        bow_y = int(top + 343 * s)
        direction = state.bow_direction if state else 0
        travel = int((34 + 35 * (state.bow_speed if state else 0.0)) * s)
        bow_x = cx + (-travel if direction < 0 else travel if direction > 0 else 0)
        bow_color = GOLD_BRIGHT if state and state.playing else MUTED
        cv2.line(
            canvas, (int(bow_x - 112 * s), bow_y), (int(bow_x + 112 * s), bow_y), bow_color, 2, cv2.LINE_AA
        )
        cv2.line(
            canvas,
            (int(bow_x - 112 * s), bow_y + int(5 * s)),
            (int(bow_x + 112 * s), bow_y + int(5 * s)),
            (142, 150, 167),
            1,
            cv2.LINE_AA,
        )
        cv2.circle(canvas, (cx, body_bottom + int(11 * s)), max(2, int(4 * s)), GOLD, -1, cv2.LINE_AA)

    def render(
        self,
        page: str,
        camera_frame=None,
        state: PerformanceState | None = None,
        profile: CalibrationProfile | None = None,
        settings: StudioSettings | None = None,
        fps: float = 0.0,
        audio_ready: bool = False,
        audio_error: str | None = None,
        camera_error: str | None = None,
        practice: PracticeSession | None = None,
        instrument_hand=None,
        calibration_message: str = "",
        recording: bool = False,
        session_summary: dict | None = None,
        recent_sessions: list[dict] | None = None,
        body_visible: bool = False,
        hands_count: int = 0,
        preview_mode: bool = False,
    ) -> np.ndarray:
        profile = profile or CalibrationProfile()
        settings = settings or StudioSettings()
        state = state or PerformanceState()
        canvas = self._canvas()
        self._header(canvas, page, audio_ready, camera_error, recording)
        if preview_mode:
            self._pill(canvas, "SIMULATED UI PREVIEW", (42, 70), GOLD)
        if page in ("live", "practice", "calibration"):
            camera_rect = self._camera_panel(
                canvas,
                camera_frame,
                profile,
                instrument_hand,
                state,
                body_visible,
                hands_count,
                settings.show_landmarks,
            )
            self._render_performance(
                canvas,
                page,
                state,
                profile,
                camera_rect,
                fps,
                audio_ready,
                audio_error,
                practice,
                calibration_message,
                settings,
            )
        elif page == "settings":
            self._render_settings(canvas, settings, audio_error)
        elif page == "summary":
            self._render_summary(canvas, session_summary or {})
        else:
            self._render_home(canvas, camera_frame, profile, state, fps, recent_sessions or [])
        return canvas

    def _render_performance(
        self,
        canvas,
        page,
        state,
        profile,
        camera_rect,
        fps,
        audio_ready,
        audio_error,
        practice,
        calibration_message,
        settings,
    ):
        x, y, w, h = 758, 96, 488, 420
        self._card(canvas, (x, y, w, h), CARD, (48, 52, 68))
        self._text(canvas, "VIRTUAL VIOLIN", (x + 22, y + 28), 0.43, MUTED, 1)
        self._text(canvas, "FOUR-STRING FINGERBOARD", (x + 22, y + 47), 0.33, GOLD, 1)
        self._violin_illustration(canvas, state, (x + 245, y + 33), 0.66)
        if state.playing:
            self._text(
                canvas, state.note_label, (x + 31, y + 139), 1.60, GOLD_BRIGHT, 2, cv2.FONT_HERSHEY_DUPLEX
            )
            self._text(
                canvas,
                f"{state.string_name} STRING  -  {state.finger.upper()}",
                (x + 34, y + 174),
                0.44,
                CREAM,
                1,
            )
            self._text(canvas, f"{state.frequency:0.1f} Hz", (x + 34, y + 201), 0.40, MUTED, 1)
            if state.secondary_note:
                self._text(canvas, f"DOUBLE STOP  + {state.secondary_note}", (x + 34, y + 229), 0.34, GOLD, 1)
        else:
            self._text(canvas, "READY", (x + 31, y + 144), 0.82, CREAM, 1, cv2.FONT_HERSHEY_DUPLEX)
            self._text(canvas, state.status, (x + 34, y + 178), 0.38, MUTED, 1)
        # Bow-direction and dynamics indicators reflect estimated wrist motion.
        dir_label = (
            "BOW  ->" if state.bow_direction > 0 else "BOW  <-" if state.bow_direction < 0 else "BOW STILL"
        )
        self._text(canvas, dir_label, (x + 24, y + 327), 0.38, GOLD_BRIGHT if state.playing else MUTED, 1)
        self._text(
            canvas, f"DYNAMIC EST.  {int(state.bow_speed * 100):02d}%", (x + 24, y + 353), 0.36, CREAM, 1
        )
        self._bar(canvas, (x + 24, y + 367, 188, 6), state.bow_speed, GOLD)
        self._text(canvas, f"VIBRATO  {state.vibrato_cents:0.0f} cents", (x + 240, y + 353), 0.34, MUTED, 1)
        self._text(
            canvas, f"TRACKING  {int(state.tracking_quality * 100):02d}%", (x + 240, y + 378), 0.34, TEAL, 1
        )

        lower_y = 522
        self._card(canvas, (34, lower_y, 700, 190), CARD, (48, 52, 68))
        if page == "calibration":
            self._text(canvas, "CALIBRATE YOUR PLAYING SPACE", (54, lower_y + 31), 0.49, GOLD_BRIGHT, 1)
            self._text(
                canvas,
                "N / B  Place the instrument index fingertip at the virtual nut and bridge.",
                (54, lower_y + 63),
                0.35,
                CREAM,
                1,
            )
            fingerboard_status = (
                f"NUT: {'SET' if profile.instrument_nut else 'WAITING'}    "
                f"BRIDGE: {'SET' if profile.instrument_bridge else 'WAITING'}"
            )
            self._text(canvas, fingerboard_status, (54, lower_y + 87), 0.34, TEAL, 1)
            self._text(
                canvas,
                "1 / 2  Move the bow wrist through its stroke range and capture both ends.",
                (54, lower_y + 113),
                0.35,
                CREAM,
                1,
            )
            bow_status = (
                f"BOW START: {'SET' if profile.bow_start else 'WAITING'}    "
                f"BOW END: {'SET' if profile.bow_end else 'WAITING'}    "
                f"AXIS QUALITY: {profile.quality * 100:.0f}%"
            )
            self._text(canvas, bow_status, (54, lower_y + 137), 0.32, TEAL, 1)
            self._text(
                canvas,
                "S saves locally  -  A tests audio  -  R clears anchors  -  Esc returns",
                (54, lower_y + 163),
                0.34,
                GOLD,
                1,
            )
            if calibration_message:
                self._text(canvas, calibration_message[:92], (54, lower_y + 185), 0.30, TEAL, 1)
        elif page == "practice":
            practice = practice or PracticeSession()
            self._text(canvas, "PRACTICE STUDIO", (54, lower_y + 31), 0.49, GOLD_BRIGHT, 1)
            self._text(
                canvas, f"EXERCISE  {practice.exercise.title.upper()}", (54, lower_y + 68), 0.42, CREAM, 1
            )
            self._text(
                canvas, f"NEXT TARGET  {practice.target_label}", (54, lower_y + 105), 0.52, GOLD_BRIGHT, 1
            )
            accuracy = "--" if practice.accuracy is None else f"{practice.accuracy * 100:.0f}%"
            self._text(
                canvas,
                f"HITS  {practice.hits} / {practice.attempts}     ACCURACY  {accuracy}",
                (54, lower_y + 137),
                0.38,
                TEAL,
                1,
            )
            met = "ON" if practice.metronome else "OFF"
            self._text(
                canvas, f"TEMPO  {practice.bpm} BPM  -  METRONOME {met}", (54, lower_y + 166), 0.37, MUTED, 1
            )
            self._text(
                canvas,
                "1 Open  2 G major  3 D major  4 A minor  5 Chromatic  0 Free",
                (54, lower_y + 185),
                0.31,
                MUTED,
                1,
            )
        else:
            self._text(canvas, "PLAY WITHOUT A PHYSICAL INSTRUMENT", (54, lower_y + 32), 0.50, GOLD_BRIGHT, 1)
            self._text(
                canvas,
                "Fingerboard hand: spatial pitch + four calibrated string lanes",
                (54, lower_y + 71),
                0.40,
                CREAM,
                1,
            )
            self._text(
                canvas,
                "Bow hand: movement starts sound; speed shapes dynamics",
                (54, lower_y + 102),
                0.40,
                CREAM,
                1,
            )
            self._text(
                canvas, f"{state.status}", (54, lower_y + 139), 0.41, TEAL if state.playing else MUTED, 1
            )
            self._text(
                canvas,
                f"VISION {fps:0.1f} FPS  -  FREE PLAY  -  C calibrate  P practice  S settings  R record",
                (54, lower_y + 173),
                0.34,
                MUTED,
                1,
            )

        self._card(canvas, (758, lower_y, 488, 190), CARD, (48, 52, 68))
        if audio_ready:
            self._text(canvas, "AUDIO ENGINE", (780, lower_y + 31), 0.45, TEAL, 1)
            self._text(
                canvas,
                "Bowed-string synthesis - smooth glide - vibrato - room tail",
                (780, lower_y + 63),
                0.36,
                CREAM,
                1,
            )
            self._text(
                canvas,
                f"OUTPUT  {int(settings.master_volume * 100)}%     REVERB  {int(settings.reverb * 100)}%",
                (780, lower_y + 97),
                0.39,
                MUTED,
                1,
            )
            self._text(
                canvas,
                "SPACE mutes - + / - volume - R records camera video",
                (780, lower_y + 138),
                0.37,
                GOLD,
                1,
            )
            self._text(canvas, "Camera frames stay on this device.", (780, lower_y + 168), 0.35, MUTED, 1)
        else:
            self._text(canvas, "AUDIO OUTPUT UNAVAILABLE", (780, lower_y + 31), 0.45, GOLD, 1)
            message = (
                audio_error or "Install the optional audio backend or select an output device."
            ).replace("\n", " ")
            self._text(canvas, message[:62], (780, lower_y + 67), 0.34, MUTED, 1)
            self._text(
                canvas,
                "Procedural synthesis is ready; device output could not start.",
                (780, lower_y + 100),
                0.34,
                CREAM,
                1,
            )
            self._text(
                canvas,
                "Settings: A retries audio - [ / ] reverb - +/- volume",
                (780, lower_y + 139),
                0.35,
                GOLD,
                1,
            )
            self._text(
                canvas,
                "No sample recordings or cloud services are used.",
                (780, lower_y + 168),
                0.35,
                MUTED,
                1,
            )

    def _bar(self, canvas, rect, value, color):
        x, y, w, h = map(int, rect)
        cv2.rectangle(canvas, (x, y), (x + w, y + h), (56, 60, 72), -1, cv2.LINE_AA)
        cv2.rectangle(canvas, (x, y), (x + int(w * max(0.0, min(1.0, value))), y + h), color, -1, cv2.LINE_AA)

    def _render_home(self, canvas, frame, profile, state, fps, recent_sessions):
        self._text(canvas, "MAKE MUSIC WITH THE SPACE BETWEEN YOUR HANDS", (54, 151), 0.50, GOLD_BRIGHT, 1)
        self._text(
            canvas,
            "A webcam-powered virtual violin studio.",
            (54, 194),
            0.68,
            CREAM,
            1,
            cv2.FONT_HERSHEY_DUPLEX,
        )
        self._text(
            canvas,
            "Move one hand along a calibrated fingerboard. Draw the other to bow.",
            (56, 229),
            0.43,
            MUTED,
            1,
        )
        self._card(canvas, (54, 282, 470, 92), (34, 38, 51), (75, 91, 114))
        self._text(canvas, "ENTER", (78, 322), 0.40, GOLD, 1)
        self._text(canvas, "START PLAYING", (78, 352), 0.58, CREAM, 1, cv2.FONT_HERSHEY_DUPLEX)
        self._card(canvas, (54, 394, 224, 64), CARD, (48, 52, 68))
        self._card(canvas, (298, 394, 226, 64), CARD, (48, 52, 68))
        self._text(canvas, "P  PRACTICE", (76, 433), 0.48, CREAM, 1)
        self._text(canvas, "C  CALIBRATE", (319, 433), 0.48, CREAM, 1)
        self._text(canvas, "S  SETTINGS", (58, 495), 0.39, MUTED, 1)
        self._text(canvas, "ESC  QUIT", (224, 495), 0.39, MUTED, 1)
        self._text(
            canvas, "LOCAL PROCESSING  -  NO PHYSICAL VIOLIN  -  NO CLOUD REQUIRED", (56, 546), 0.32, TEAL, 1
        )
        self._card(canvas, (650, 104, 580, 570), CARD, (48, 52, 68))
        self._text(canvas, "INSTRUMENT PREVIEW", (678, 137), 0.40, MUTED, 1)
        self._violin_illustration(canvas, state, (925, 154), 0.95)
        if frame is not None:
            small = cv2.resize(frame, (252, 145), interpolation=cv2.INTER_AREA)
            canvas[492:637, 662:914] = small
            cv2.rectangle(canvas, (662, 492), (914, 637), (89, 102, 121), 1)
            self._text(canvas, f"CAMERA LIVE - {fps:0.1f} FPS", (676, 659), 0.33, TEAL, 1)
        else:
            self._text(canvas, "Waiting for the webcam...", (696, 570), 0.42, MUTED, 1)
        if recent_sessions:
            last = recent_sessions[-1]
            self._text(
                canvas,
                f"RECENT  {last.get('played_notes', 0)} notes  -  {last.get('bowed_seconds', 0):.0f}s bowed",
                (918, 659),
                0.32,
                GOLD,
                1,
            )
        else:
            self._text(canvas, "RECENT SESSIONS  -  none yet", (918, 659), 0.32, MUTED, 1)
        self._text(
            canvas,
            "A conventional RGB camera sees 2D motion, not bow force or touch.",
            (54, 617),
            0.37,
            MUTED,
            1,
        )
        self._text(
            canvas,
            "Calibrate once for your posture; recalibrate whenever the camera moves.",
            (54, 643),
            0.37,
            MUTED,
            1,
        )
        self._text(canvas, "FREE PLAY IS ALWAYS ONE KEY AWAY", (54, 704), 0.42, GOLD, 1)

    def _render_settings(self, canvas, settings, audio_error):
        self._text(canvas, "PERSONALIZE YOUR PLAYING SPACE", (58, 108), 0.47, GOLD_BRIGHT, 1)
        tuning = " ".join(midi_name(note) for note in settings.tuning)
        output = f"Device {settings.audio_device}" if settings.audio_device is not None else "System default"
        rows = [
            ("CAMERA", str(settings.camera_index) if settings.camera_index is not None else "AUTO"),
            ("HANDEDNESS", "LEFT-HANDED" if settings.handedness == "left" else "RIGHT-HANDED"),
            ("MIRROR PREVIEW", "ON" if settings.mirror else "OFF"),
            ("MASTER VOLUME", f"{settings.master_volume * 100:.0f}%"),
            ("ROOM REVERB", f"{settings.reverb * 100:.0f}%"),
            ("OPEN-STRING TUNING", tuning),
            ("MASTER TUNING", f"{settings.master_tuning_cents:+.0f} cents"),
            ("TRACKING SENSITIVITY", f"{settings.tracking_sensitivity * 100:.0f}%"),
            ("AUDIO SAMPLE RATE", f"{settings.audio_sample_rate // 1000} kHz"),
            ("AUDIO BUFFER", f"{settings.audio_blocksize} frames"),
            ("LANDMARK OVERLAY", "ON" if settings.show_landmarks else "OFF"),
            ("AUDIO OUTPUT", f"{output} - A to test" if audio_error else output),
        ]
        for index, (label, value) in enumerate(rows):
            y = 128 + index * 42
            self._card(canvas, (58, y, 664, 36), CARD, (48, 52, 68), 9)
            self._text(canvas, label, (76, y + 24), 0.32, MUTED, 1)
            self._text(canvas, value, (344, y + 24), 0.34, CREAM, 1)
        self._card(canvas, (780, 118, 422, 536), CARD, (48, 52, 68))
        self._text(canvas, "CONTROLS", (808, 152), 0.46, GOLD, 1)
        controls = [
            "H   Toggle left/right-handed",
            "M   Mirror camera preview",
            "+/- Adjust output volume",
            "[ / ]  Adjust room reverb",
            ", / .  Tracking sensitivity",
            "T/Y Master tuning +/-5 cents",
            "U   Cycle open-string tuning",
            "B   Cycle audio buffer size",
            "F   Cycle audio sample rate",
            "L   Toggle landmark overlay",
            "C   Cycle detected cameras",
            "D   Cycle audio output device",
            "A   Audio test or retry output",
            "ENTER  Return to playing",
        ]
        for i, line in enumerate(controls):
            self._text(canvas, line, (808, 184 + 27 * i), 0.34, CREAM if i < 10 else MUTED, 1)
        self._text(canvas, "Preferences are saved on this device.", (812, 602), 0.35, TEAL, 1)
        self._text(canvas, "No camera frames or landmarks are uploaded.", (812, 628), 0.33, MUTED, 1)

    def _render_summary(self, canvas, summary):
        self._text(canvas, "SESSION ESTIMATES FROM HAND MOVEMENT", (54, 124), 0.50, GOLD_BRIGHT, 1)
        practice_accuracy = summary.get("practice_accuracy")
        practice_label = "--" if practice_accuracy is None else f"{practice_accuracy * 100:.0f}%"
        values = [
            ("DURATION", f"{summary.get('duration_seconds', 0):.1f}s"),
            ("BOWED", f"{summary.get('bowed_seconds', 0):.1f}s"),
            ("NOTES", str(summary.get("played_notes", 0))),
            ("BOW CHANGES", str(summary.get("bow_direction_changes", 0))),
            ("VIBRATO SAMPLES", str(summary.get("vibrato_samples", 0))),
            ("PRACTICE", practice_label),
        ]
        for i, (label, value) in enumerate(values):
            x = 40 + i * 202
            self._card(canvas, (x, 174, 184, 126), CARD, (48, 52, 68))
            self._text(canvas, label, (x + 12, 208), 0.29, MUTED, 1)
            self._text(canvas, value, (x + 12, 265), 0.62, GOLD_BRIGHT, 1, cv2.FONT_HERSHEY_DUPLEX)
        cents = summary.get("pitch_deviation_mean_cents")
        cents_label = (
            "Not enough bowed notes"
            if cents is None
            else f"Mean distance from nearest semitone: {cents:.1f} cents"
        )
        self._text(canvas, "PITCH FEEDBACK", (58, 369), 0.46, GOLD, 1)
        self._text(canvas, cents_label, (58, 406), 0.46, CREAM, 1)
        strings = summary.get("strings_used", {})
        self._text(canvas, "STRING USE", (58, 467), 0.46, GOLD, 1)
        self._text(
            canvas, "   ".join(f"{key}: {value}" for key, value in strings.items()), (58, 507), 0.48, CREAM, 1
        )
        self._text(
            canvas,
            f"Practice matches: {summary.get('practice_hits', 0)} / {summary.get('practice_attempts', 0)}. Pitch feedback is a 2D map estimate, not microphone analysis.",
            (58, 572),
            0.34,
            MUTED,
            1,
        )
        self._text(
            canvas,
            "N  New performance      ENTER  Free play      ESC  Close summary",
            (58, 656),
            0.43,
            TEAL,
            1,
        )

    def render_status(self, **kwargs):
        """Convenience alias for tests and integrations."""
        return self.render(**kwargs)
