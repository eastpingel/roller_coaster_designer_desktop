"""Tkinter roller coaster designer. Run with: python app.py"""

from __future__ import annotations

import bisect
import json
import math
import time
import tkinter as tk
from dataclasses import dataclass
from tkinter import filedialog, messagebox
from typing import Sequence


GRAVITY = 32.174
TURNING_POINT_TOLERANCE_FT = 1.0
DEFAULT_POINTS = [
    (0.03, 1.0),
    (0.20, 0.0),
    (0.36, 0.0),
    (0.58, 0.0),
    (0.74, 0.62),
    (0.97, 0.0),
]
COLORS = {
    "background": "#edf4ff",
    "panel": "#ffffff",
    "ink": "#17243c",
    "muted": "#677590",
    "blue": "#4d79e6",
    "blue_dark": "#315ac1",
    "orange": "#ffad32",
    "red": "#df4c65",
    "green": "#35a875",
    "track": "#263d66",
    "grid": "#dce6f3",
}


@dataclass
class TrackSample:
    x: float
    height: float
    distance: float = 0.0
    speed_ft_s: float = 0.0
    g_force: float = 1.0


def speed_from_height(start_height: float, height: float) -> float:
    """Return ideal speed in ft/s from conservation of energy."""
    return math.sqrt(max(0.0, 2.0 * GRAVITY * (start_height - height)))


def normal_g_force(speed_ft_s: float, signed_curvature: float) -> float:
    """Return vertical g-force; positive curvature describes a valley."""
    return 1.0 + speed_ft_s * speed_ft_s * signed_curvature / GRAVITY


def _catmull_rom(
    p0: tuple[float, float],
    p1: tuple[float, float],
    p2: tuple[float, float],
    p3: tuple[float, float],
    t: float,
) -> tuple[float, float]:
    t2 = t * t
    t3 = t2 * t
    x = 0.5 * (
        2 * p1[0]
        + (-p0[0] + p2[0]) * t
        + (2 * p0[0] - 5 * p1[0] + 4 * p2[0] - p3[0]) * t2
        + (-p0[0] + 3 * p1[0] - 3 * p2[0] + p3[0]) * t3
    )
    y = 0.5 * (
        2 * p1[1]
        + (-p0[1] + p2[1]) * t
        + (2 * p0[1] - 5 * p1[1] + 4 * p2[1] - p3[1]) * t2
        + (-p0[1] + 3 * p1[1] - 3 * p2[1] + p3[1]) * t3
    )
    return x, y


def _signed_curvature(
    previous: TrackSample, current: TrackSample, following: TrackSample
) -> float:
    ab = math.hypot(current.x - previous.x, current.height - previous.height)
    bc = math.hypot(following.x - current.x, following.height - current.height)
    ac = math.hypot(following.x - previous.x, following.height - previous.height)
    if min(ab, bc, ac) < 1e-9:
        return 0.0
    cross = (current.x - previous.x) * (following.height - current.height) - (
        current.height - previous.height
    ) * (following.x - current.x)
    return 2.0 * cross / (ab * bc * ac)


def analyze_track(
    points: Sequence[tuple[float, float]],
    starting_height: float,
    horizontal_span: float,
    samples_per_segment: int = 24,
) -> tuple[list[TrackSample], float, tuple[int, str] | None]:
    """Sample a normalized track and calculate speed, g-force, and first failure."""
    if len(points) < 2:
        raise ValueError("A track needs at least two control points.")
    if starting_height <= 0 or horizontal_span <= 0 or samples_per_segment < 2:
        raise ValueError("Height, track span, and sample count must be positive.")

    physical = [(x * horizontal_span, max(0.0, ratio * starting_height)) for x, ratio in points]
    padded = [physical[0], *physical, physical[-1]]
    samples: list[TrackSample] = []
    for segment in range(len(physical) - 1):
        for step in range(samples_per_segment):
            t = step / samples_per_segment
            x, height = _catmull_rom(
                padded[segment],
                padded[segment + 1],
                padded[segment + 2],
                padded[segment + 3],
                t,
            )
            if samples:
                x = max(samples[-1].x, x)
            samples.append(TrackSample(x=x, height=max(0.0, height)))
    samples.append(TrackSample(x=physical[-1][0], height=physical[-1][1]))

    for index, sample in enumerate(samples):
        if index:
            previous = samples[index - 1]
            sample.distance = previous.distance + math.hypot(
                sample.x - previous.x, sample.height - previous.height
            )
        previous = samples[max(0, index - 1)]
        following = samples[min(len(samples) - 1, index + 1)]
        curvature = _signed_curvature(previous, sample, following)
        sample.speed_ft_s = speed_from_height(starting_height, sample.height)
        sample.g_force = normal_g_force(sample.speed_ft_s, curvature)

    failure: tuple[int, str] | None = None
    thrill_seconds = 0.0
    for index, sample in enumerate(samples):
        if sample.height > starting_height + 1e-6:
            failure = (index, "energy")
        elif sample.g_force > 4.0 or sample.g_force < -1.0:
            failure = (index, "g-force")
        if failure is not None:
            break
        if index:
            previous = samples[index - 1]
            average_g = (previous.g_force + sample.g_force) / 2.0
            average_speed = (previous.speed_ft_s + sample.speed_ft_s) / 2.0
            if average_g > 3.0 and average_speed > 0.0:
                thrill_seconds += (sample.distance - previous.distance) / average_speed

    return samples, thrill_seconds, failure


def _sample_at_distance(samples: Sequence[TrackSample], distance: float) -> TrackSample:
    distances = [sample.distance for sample in samples]
    index = min(bisect.bisect_left(distances, distance), len(samples) - 1)
    if index == 0:
        return samples[0]
    before, after = samples[index - 1], samples[index]
    span = after.distance - before.distance
    fraction = 0.0 if span <= 0 else (distance - before.distance) / span
    return TrackSample(
        x=before.x + (after.x - before.x) * fraction,
        height=before.height + (after.height - before.height) * fraction,
        distance=distance,
        speed_ft_s=before.speed_ft_s + (after.speed_ft_s - before.speed_ft_s) * fraction,
        g_force=before.g_force + (after.g_force - before.g_force) * fraction,
    )


def advance_ride(
    samples: Sequence[TrackSample],
    distance: float,
    direction: int,
    delta: float,
    failure_distance: float | None,
    failure_reason: str | None,
) -> tuple[float, int, str | None, bool]:
    status = None
    if (
        direction > 0
        and failure_distance is not None
        and failure_distance - distance <= TURNING_POINT_TOLERANCE_FT
    ):
        distance = failure_distance
        if failure_reason == "energy":
            direction = -1
            status = "Roll back"
        else:
            return distance, direction, "Unsafe", False

    current = _sample_at_distance(samples, distance)
    next_sample = _sample_at_distance(samples, distance + direction)
    average_speed = (current.speed_ft_s + next_sample.speed_ft_s) / 2.0
    distance += direction * average_speed * delta * 2.8

    if direction < 0 and distance <= TURNING_POINT_TOLERANCE_FT:
        return 0.0, direction, "Rollback", False
    if distance >= samples[-1].distance:
        return samples[-1].distance, direction, "Complete", False
    return distance, direction, status if direction < 0 else None, True


class RollerCoasterApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("Roller Coaster Designer")
        self.root.geometry("1220x820")
        self.root.minsize(940, 680)
        self.root.configure(bg=COLORS["background"])

        self.points = [tuple(point) for point in DEFAULT_POINTS]
        self.start_height = 180.0
        self.horizontal_span = 3200.0
        self.samples: list[TrackSample] = []
        self.thrill_seconds = 0.0
        self.failure: tuple[int, str] | None = None
        self.dragging: int | None = None
        self.running = False
        self.direction = 1
        self.ride_distance = 0.0
        self.previous_time = 0.0
        self.status = tk.StringVar(value="Ready")
        self.speed_text = tk.StringVar(value="0.0 mph")
        self.g_text = tk.StringVar(value="1.0 g")
        self.height_text = tk.StringVar(value="180 ft")
        self.score_text = tk.StringVar(value="-- / 100")
        self.height_text_control = tk.StringVar(value="180 ft")
        self.length_text_control = tk.StringVar(value="3,200 ft")

        self._build_ui()
        self._refresh_analysis()
        self.root.after(100, self._render_track)

    def _build_ui(self) -> None:
        outer = tk.Frame(self.root, bg=COLORS["background"])
        outer.pack(fill="both", expand=True)
        sidebar = tk.Frame(outer, bg=COLORS["panel"], width=255, padx=20, pady=20)
        sidebar.pack(side="left", fill="y")
        sidebar.pack_propagate(False)

        tk.Label(
            sidebar,
            text="Roller Coaster",
            font=("Segoe UI", 19, "bold"),
            fg=COLORS["ink"],
            bg=COLORS["panel"],
        ).pack(anchor="w")
        tk.Label(
            sidebar,
            text="Shape it. Test it. Ride it.",
            font=("Segoe UI", 10),
            fg=COLORS["muted"],
            bg=COLORS["panel"],
        ).pack(anchor="w", pady=(2, 22))

        self._section(sidebar, "STARTING HILL")
        self._scale_control(
            sidebar,
            "Starting height",
            60,
            320,
            self.start_height,
            self.height_text_control,
            self._set_height,
            resolution=10,
        )
        self._section(sidebar, "TRACK")
        self._scale_control(
            sidebar,
            "Track length (horizontal span)",
            1000,
            6000,
            self.horizontal_span,
            self.length_text_control,
            self._set_length,
            resolution=100,
        )
        tk.Label(
            sidebar,
            text="Drag the blue points to reshape the track.",
            wraplength=205,
            justify="left",
            font=("Segoe UI", 9),
            fg=COLORS["muted"],
            bg=COLORS["panel"],
        ).pack(anchor="w", pady=(4, 18))

        self._section(sidebar, "TRACK RATING")
        tk.Label(
            sidebar,
            textvariable=self.score_text,
            font=("Segoe UI", 22, "bold"),
            fg=COLORS["blue_dark"],
            bg=COLORS["panel"],
        ).pack(anchor="w")
        tk.Label(
            sidebar,
            text="Thrill time above 3 g, with a safety penalty.",
            wraplength=205,
            justify="left",
            font=("Segoe UI", 9),
            fg=COLORS["muted"],
            bg=COLORS["panel"],
        ).pack(anchor="w", pady=(3, 0))

        main = tk.Frame(outer, bg=COLORS["background"], padx=18, pady=16)
        main.pack(side="left", fill="both", expand=True)
        topbar = tk.Frame(main, bg=COLORS["panel"], padx=14, pady=12)
        topbar.pack(fill="x", pady=(0, 12))
        tk.Label(
            topbar,
            text="Your coaster",
            font=("Segoe UI", 13, "bold"),
            fg=COLORS["ink"],
            bg=COLORS["panel"],
        ).pack(side="left")
        actions = tk.Frame(topbar, bg=COLORS["panel"])
        actions.pack(side="right")
        self._button(actions, "Ride", self.start_ride, primary=True).pack(side="left", padx=3)
        self._button(actions, "Physics", self.show_physics).pack(side="left", padx=3)
        self._button(actions, "Reset", self.reset).pack(side="left", padx=3)
        self._button(actions, "Save design", self.save_design, primary=True).pack(side="left", padx=3)

        track_panel = tk.Frame(main, bg=COLORS["panel"], padx=10, pady=10)
        track_panel.pack(fill="both", expand=True)
        stats = tk.Frame(track_panel, bg=COLORS["panel"])
        stats.pack(fill="x", pady=(0, 8))
        self._stat(stats, "SPEED", self.speed_text)
        self._stat(stats, "VERTICAL G", self.g_text)
        self._stat(stats, "HEIGHT", self.height_text)
        self._stat(stats, "STATUS", self.status)
        self.track_canvas = tk.Canvas(
            track_panel,
            bg="#fbfdff",
            highlightthickness=1,
            highlightbackground="#d7e1ef",
            height=390,
        )
        self.track_canvas.pack(fill="both", expand=True)
        self.track_canvas.bind("<Configure>", lambda _event: self._render_track())
        self.track_canvas.bind("<ButtonPress-1>", self._begin_drag)
        self.track_canvas.bind("<B1-Motion>", self._drag_point)
        self.track_canvas.bind("<ButtonRelease-1>", self._end_drag)

        graphs = tk.Frame(main, bg=COLORS["background"])
        graphs.pack(fill="x", pady=(12, 0))
        speed_panel, g_panel = self._graph_panel(graphs, "Speed along track")
        speed_panel.pack(side="left", fill="both", expand=True, padx=(0, 6))
        g_panel.pack(side="left", fill="both", expand=True, padx=(6, 0))
        self.speed_canvas = tk.Canvas(
            speed_panel, height=126, bg=COLORS["panel"], highlightthickness=0
        )
        self.speed_canvas.pack(fill="both", expand=True)
        self.g_canvas = tk.Canvas(
            g_panel, height=126, bg=COLORS["panel"], highlightthickness=0
        )
        self.g_canvas.pack(fill="both", expand=True)
        self.speed_canvas.bind("<Configure>", lambda _event: self._draw_plots())
        self.g_canvas.bind("<Configure>", lambda _event: self._draw_plots())

    @staticmethod
    def _section(parent: tk.Widget, title: str) -> None:
        tk.Frame(parent, bg="#e4ebf5", height=1).pack(fill="x", pady=(13, 12))
        tk.Label(
            parent,
            text=title,
            font=("Segoe UI", 9, "bold"),
            fg=COLORS["muted"],
            bg=COLORS["panel"],
        ).pack(anchor="w", pady=(0, 8))

    def _scale_control(
        self,
        parent: tk.Widget,
        label: str,
        low: float,
        high: float,
        value: float,
        display: tk.StringVar,
        callback: object,
        resolution: float,
    ) -> None:
        row = tk.Frame(parent, bg=COLORS["panel"])
        row.pack(fill="x")
        tk.Label(
            row, text=label, font=("Segoe UI", 10, "bold"), fg=COLORS["ink"], bg=COLORS["panel"]
        ).pack(side="left")
        tk.Label(
            row,
            textvariable=display,
            font=("Segoe UI", 10, "bold"),
            fg=COLORS["blue_dark"],
            bg=COLORS["panel"],
        ).pack(side="right")
        scale = tk.Scale(
            parent,
            from_=low,
            to=high,
            resolution=resolution,
            orient="horizontal",
            showvalue=False,
            command=callback,
            troughcolor="#e8effb",
            activebackground=COLORS["blue"],
            highlightthickness=0,
            bg=COLORS["panel"],
        )
        scale.set(value)
        scale.pack(fill="x", pady=(0, 8))

    @staticmethod
    def _button(
        parent: tk.Widget, text: str, command: object, primary: bool = False
    ) -> tk.Button:
        return tk.Button(
            parent,
            text=text,
            command=command,
            relief="flat",
            borderwidth=0,
            padx=12,
            pady=8,
            cursor="hand2",
            font=("Segoe UI", 9, "bold"),
            bg=COLORS["blue"] if primary else "#f0f4fa",
            fg="#ffffff" if primary else COLORS["ink"],
            activebackground=COLORS["blue_dark"] if primary else "#e1e9f4",
            activeforeground="#ffffff" if primary else COLORS["ink"],
        )

    @staticmethod
    def _stat(parent: tk.Widget, title: str, value: tk.StringVar) -> None:
        cell = tk.Frame(parent, bg=COLORS["panel"], padx=12, pady=6)
        cell.pack(side="left", fill="x", expand=True)
        tk.Label(
            cell, text=title, font=("Segoe UI", 8, "bold"), fg=COLORS["muted"], bg=COLORS["panel"]
        ).pack(anchor="w")
        tk.Label(
            cell,
            textvariable=value,
            font=("Segoe UI", 12, "bold"),
            fg=COLORS["ink"],
            bg=COLORS["panel"],
        ).pack(anchor="w")

    def _graph_panel(self, parent: tk.Widget, title: str) -> tuple[tk.Frame, tk.Frame]:
        panels = []
        for graph_title in (title, "Vertical g-force along track"):
            panel = tk.Frame(parent, bg=COLORS["panel"], padx=10, pady=7)
            tk.Label(
                panel,
                text=graph_title,
                font=("Segoe UI", 9, "bold"),
                fg=COLORS["ink"],
                bg=COLORS["panel"],
            ).pack(anchor="w")
            panels.append(panel)
        return panels[0], panels[1]

    def _set_height(self, value: str) -> None:
        self.start_height = float(value)
        self.height_text_control.set(f"{self.start_height:.0f} ft")
        self._settings_changed()

    def _set_length(self, value: str) -> None:
        self.horizontal_span = float(value)
        self.length_text_control.set(f"{self.horizontal_span:,.0f} ft")
        self._settings_changed()

    def _settings_changed(self) -> None:
        self.running = False
        self.ride_distance = 0.0
        self.direction = 1
        self.height_text.set(f"{self.start_height:.0f} ft")
        self._refresh_analysis()

    def _refresh_analysis(self) -> None:
        self.samples, self.thrill_seconds, self.failure = analyze_track(
            self.points, self.start_height, self.horizontal_span
        )
        safe = self.failure is None
        score = (
            min(100, round(55 + self.thrill_seconds * 4))
            if safe
            else max(10, round(15 + self.thrill_seconds * 2))
        )
        self.score_text.set(f"{score} / 100")
        self.status.set("Ready" if safe else "Unsafe")
        self.speed_text.set("0.0 mph")
        self.g_text.set("1.0 g")
        self.height_text.set(f"{self.start_height:.0f} ft")
        self._render_track()
        self._draw_plots()

    def _screen_point(self, sample: TrackSample) -> tuple[float, float]:
        width = max(self.track_canvas.winfo_width(), 2)
        height = max(self.track_canvas.winfo_height(), 2)
        left, right, top, bottom = 38.0, width - 28.0, 28.0, height - 34.0
        max_height = max(self.start_height * 1.5, 1.0)
        x = left + sample.x / self.horizontal_span * (right - left)
        y = bottom - sample.height / max_height * (bottom - top)
        return x, y

    def _render_track(self) -> None:
        if not hasattr(self, "track_canvas") or not self.samples:
            return
        canvas = self.track_canvas
        canvas.delete("all")
        width = max(canvas.winfo_width(), 2)
        height = max(canvas.winfo_height(), 2)
        left, right, top, bottom = 38.0, width - 28.0, 28.0, height - 34.0
        max_height = max(self.start_height * 1.5, 1.0)
        for fraction in (0.0, 0.25, 0.5, 0.75, 1.0):
            y = bottom - fraction * (bottom - top)
            canvas.create_line(left, y, right, y, fill=COLORS["grid"], dash=(2, 4))
        for fraction in (0.0, 0.25, 0.5, 0.75, 1.0):
            x = left + fraction * (right - left)
            canvas.create_line(x, top, x, bottom, fill=COLORS["grid"], dash=(2, 4))
        canvas.create_line(left, bottom, right, bottom, fill="#8c9bb2", width=2)
        canvas.create_text(
            8, top, text=f"{max_height:.0f} ft", anchor="nw", fill=COLORS["muted"], font=("Segoe UI", 8)
        )
        canvas.create_text(
            right, bottom + 12, text="track span", anchor="n", fill=COLORS["muted"], font=("Segoe UI", 8)
        )

        screen_points = [self._screen_point(sample) for sample in self.samples]
        for support_fraction in (0.16, 0.32, 0.49, 0.66, 0.82):
            index = round(support_fraction * (len(self.samples) - 1))
            sx, sy = screen_points[index]
            if sy < bottom - 5:
                canvas.create_line(sx, sy + 8, sx, bottom, fill="#9aa9bd", width=4)
                canvas.create_line(sx - 8, bottom, sx + 8, bottom, fill="#9aa9bd", width=3)
        flat = [coordinate for pair in screen_points for coordinate in pair]
        if len(flat) >= 4:
            canvas.create_line(*flat, fill="#c6d1e0", width=17, capstyle="round", joinstyle="round")
            canvas.create_line(*flat, fill=COLORS["track"], width=10, capstyle="round", joinstyle="round")
            canvas.create_line(*flat, fill="#9fb4d0", width=2, capstyle="round", joinstyle="round")

        if self.failure is not None:
            failure_index, reason = self.failure
            marker_index = max(0, failure_index - 1) if reason == "energy" else failure_index
            fx, fy = screen_points[marker_index]
            canvas.create_oval(fx - 12, fy - 12, fx + 12, fy + 12, fill=COLORS["red"], outline="white", width=3)
            canvas.create_text(fx, fy, text="×", fill="white", font=("Segoe UI", 15, "bold"))
        for index, point in enumerate(self.points):
            height_ft = point[1] * self.start_height
            x = left + point[0] * (right - left)
            y = bottom - height_ft / max_height * (bottom - top)
            canvas.create_oval(
                x - 7,
                y - 7,
                x + 7,
                y + 7,
                fill="white",
                outline=COLORS["blue"],
                width=3,
                tags=(f"control-{index}",),
            )
        self._draw_train()

    def _draw_train(self) -> None:
        if not self.samples:
            return
        sample = _sample_at_distance(self.samples, self.ride_distance)
        x, y = self._screen_point(sample)
        self.track_canvas.create_oval(
            x - 13, y - 21, x + 13, y + 4, fill=COLORS["orange"], outline="#9d5d08", width=2
        )
        self.track_canvas.create_oval(x - 9, y - 2, x - 3, y + 4, fill=COLORS["ink"], outline="")
        self.track_canvas.create_oval(x + 4, y - 2, x + 10, y + 4, fill=COLORS["ink"], outline="")
        speed_mph = sample.speed_ft_s * 3600.0 / 5280.0
        self.speed_text.set(f"{speed_mph:.1f} mph")
        self.g_text.set(f"{sample.g_force:.1f} g")
        self.height_text.set(f"{sample.height:.0f} ft")

    def _draw_plots(self) -> None:
        if not hasattr(self, "speed_canvas") or not self.samples:
            return
        self._draw_one_plot(
            self.speed_canvas,
            "speed_ft_s",
            0.0,
            max(50.0, max(s.speed_ft_s * 3600.0 / 5280.0 for s in self.samples)),
            COLORS["blue"],
        )
        self._draw_one_plot(self.g_canvas, "g_force", -1.0, 5.0, COLORS["orange"], limits=(-1.0, 4.0))

    def _draw_one_plot(
        self,
        canvas: tk.Canvas,
        attribute: str,
        low: float,
        high: float,
        color: str,
        limits: tuple[float, float] | None = None,
    ) -> None:
        canvas.delete("all")
        width = max(canvas.winfo_width(), 2)
        height = max(canvas.winfo_height(), 2)
        left, right, top, bottom = 28.0, width - 10.0, 12.0, height - 18.0
        for fraction in (0.0, 0.5, 1.0):
            y = bottom - fraction * (bottom - top)
            canvas.create_line(left, y, right, y, fill=COLORS["grid"])
        if limits:
            for value in limits:
                y = bottom - (value - low) / (high - low) * (bottom - top)
                canvas.create_line(left, y, right, y, fill=COLORS["red"], dash=(4, 3))
        points = []
        count = len(self.samples)
        for index, sample in enumerate(self.samples):
            value = (
                sample.speed_ft_s * 3600.0 / 5280.0
                if attribute == "speed_ft_s"
                else sample.g_force
            )
            x = left + index / max(1, count - 1) * (right - left)
            y = bottom - (value - low) / (high - low) * (bottom - top)
            points.extend((x, min(bottom, max(top, y))))
        if len(points) >= 4:
            canvas.create_line(*points, fill=color, width=2, smooth=True)
        units = "mph" if attribute == "speed_ft_s" else "g"
        canvas.create_text(4, top, text=f"{high:.0f} {units}", anchor="nw", fill=COLORS["muted"], font=("Segoe UI", 7))
        canvas.create_text(4, bottom, text=f"{low:.0f}", anchor="sw", fill=COLORS["muted"], font=("Segoe UI", 7))

    def _begin_drag(self, event: tk.Event) -> None:
        width = max(self.track_canvas.winfo_width(), 2)
        height = max(self.track_canvas.winfo_height(), 2)
        left, right, top, bottom = 38.0, width - 28.0, 28.0, height - 34.0
        max_height = max(self.start_height * 1.5, 1.0)
        positions = [
            (
                left + point[0] * (right - left),
                bottom - point[1] * self.start_height / max_height * (bottom - top),
            )
            for point in self.points
        ]
        nearest = min(range(len(positions)), key=lambda index: math.dist(positions[index], (event.x, event.y)))
        if math.dist(positions[nearest], (event.x, event.y)) <= 16:
            self.dragging = nearest
            self.running = False

    def _drag_point(self, event: tk.Event) -> None:
        if self.dragging is None:
            return
        width = max(self.track_canvas.winfo_width(), 2)
        height = max(self.track_canvas.winfo_height(), 2)
        left, right, top, bottom = 38.0, width - 28.0, 28.0, height - 34.0
        x = min(0.98, max(0.02, (event.x - left) / max(1.0, right - left)))
        max_height = max(self.start_height * 1.5, 1.0)
        ratio = min(1.5, max(0.0, (bottom - event.y) / max(1.0, bottom - top) * max_height / self.start_height))
        index = self.dragging
        if index > 0:
            x = max(self.points[index - 1][0] + 0.025, x)
        if index < len(self.points) - 1:
            x = min(self.points[index + 1][0] - 0.025, x)
        if index == 0:
            ratio = 1.0
        self.points[index] = (x, ratio)
        self.samples, self.thrill_seconds, self.failure = analyze_track(
            self.points, self.start_height, self.horizontal_span
        )
        safe = self.failure is None
        score = min(100, round(55 + self.thrill_seconds * 4)) if safe else max(10, round(15 + self.thrill_seconds * 2))
        self.score_text.set(f"{score} / 100")
        self.status.set("Ready" if safe else "Unsafe")
        self.ride_distance = 0.0
        self._render_track()
        self._draw_plots()

    def _end_drag(self, _event: tk.Event) -> None:
        self.dragging = None

    def start_ride(self) -> None:
        if self.running:
            return
        self.ride_distance = 0.0
        self.direction = 1
        self.running = True
        self.status.set("Riding")
        self.previous_time = time.perf_counter()
        self.root.after(16, self._animate)

    def _animate(self) -> None:
        if not self.running:
            return
        now = time.perf_counter()
        delta = min(now - self.previous_time, 0.05)
        self.previous_time = now
        if not self.samples:
            self.running = False
            return

        failure_distance = None
        failure_reason = None
        if self.failure is not None:
            failure_index, failure_reason = self.failure
            stop_index = max(0, failure_index - 1) if failure_reason == "energy" else failure_index
            failure_distance = self.samples[stop_index].distance
        self.ride_distance, self.direction, status, self.running = advance_ride(
            self.samples,
            self.ride_distance,
            self.direction,
            delta,
            failure_distance,
            failure_reason,
        )
        if status is not None:
            self.status.set(status)
        self._render_track()
        if self.running:
            self.root.after(16, self._animate)

    def reset(self) -> None:
        self.running = False
        self.points = [tuple(point) for point in DEFAULT_POINTS]
        self.start_height = 180.0
        self.horizontal_span = 3200.0
        for child in self.root.winfo_children():
            self._reset_scales(child)
        self.height_text_control.set("180 ft")
        self.length_text_control.set("3,200 ft")
        self.ride_distance = 0.0
        self.direction = 1
        self._refresh_analysis()

    def _reset_scales(self, widget: tk.Widget) -> None:
        if isinstance(widget, tk.Scale):
            if float(widget.cget("from")) == 60.0:
                widget.set(180)
            elif float(widget.cget("from")) == 1000.0:
                widget.set(3200)
        for child in widget.winfo_children():
            self._reset_scales(child)

    def save_design(self) -> None:
        path = filedialog.asksaveasfilename(
            title="Save coaster design",
            defaultextension=".json",
            filetypes=[("Coaster design", "*.json"), ("All files", "*.*")],
        )
        if not path:
            return
        design = {
            "starting_height_ft": self.start_height,
            "horizontal_span_ft": self.horizontal_span,
            "control_points": self.points,
        }
        try:
            with open(path, "w", encoding="utf-8") as design_file:
                json.dump(design, design_file, indent=2)
        except OSError as error:
            messagebox.showerror("Could not save design", str(error), parent=self.root)
            return
        messagebox.showinfo("Design saved", f"Saved coaster design to:\n{path}", parent=self.root)

    def show_physics(self) -> None:
        dialog = tk.Toplevel(self.root)
        dialog.title("Physics describer")
        dialog.transient(self.root)
        dialog.resizable(False, False)
        dialog.configure(bg=COLORS["panel"], padx=22, pady=18)
        tk.Label(
            dialog,
            text="What is happening on the track?",
            font=("Segoe UI", 14, "bold"),
            fg=COLORS["ink"],
            bg=COLORS["panel"],
        ).pack(anchor="w", pady=(0, 10))
        explanation = (
            "The car starts with gravitational potential energy. As it descends, "
            "that energy becomes motion. With no friction, its speed depends only "
            "on the drop in height.\n\n"
            "v = sqrt(2 g (h0 - h)); use feet and seconds, with g = 32.174 ft/s².\n\n"
            "The displayed vertical g-force is 1 + v²κ/g, where κ is the signed "
            "curvature of the track. A valley has positive curvature and raises "
            "the force; a crest has negative curvature and lowers it.\n\n"
            "The ride fails if the car reaches a section above its starting energy, "
            "above 4 g, or below -1 g. The red marker shows the first failure."
        )
        tk.Label(
            dialog,
            text=explanation,
            wraplength=430,
            justify="left",
            font=("Segoe UI", 10),
            fg=COLORS["ink"],
            bg=COLORS["panel"],
        ).pack(anchor="w")
        self._button(dialog, "Got it", dialog.destroy, primary=True).pack(anchor="e", pady=(16, 0))
        dialog.grab_set()


def main() -> None:
    root = tk.Tk()
    RollerCoasterApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
