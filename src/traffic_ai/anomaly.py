from typing import Dict, Set

from traffic_ai.geometry import euclidean
from traffic_ai.types import Track, TrafficEvent


class AnomalyDetector:
    def __init__(
        self,
        stopped_speed_px: float,
        stopped_min_frames: int,
        stopped_prior_motion_px: float,
        high_speed_min_px: float,
        high_speed_ratio: float,
        high_speed_min_frames: int,
        high_speed_window_frames: int,
        high_speed_window_min_px: float,
        risky_approach_min_distance_px: float,
        risky_approach_box_ratio: float,
        risky_approach_closing_px: float,
        risky_approach_window_frames: int,
        risky_approach_min_track_hits: int,
        collision_overlap_min_iou: float,
        collision_overlap_min_area_ratio: float,
        collision_overlap_min_track_hits: int,
        collision_overlap_min_motion_px: float,
        collision_overlap_motion_window_frames: int,
        wrong_way_direction: str,
        wrong_way_min_displacement: float,
        frame_width: int | None = None,
        split_x_ratio: float = 0.50,
    ) -> None:
        self.stopped_speed_px = stopped_speed_px
        self.stopped_min_frames = stopped_min_frames
        self.stopped_prior_motion_px = stopped_prior_motion_px
        self.high_speed_min_px = high_speed_min_px
        self.high_speed_ratio = high_speed_ratio
        self.high_speed_min_frames = high_speed_min_frames
        self.high_speed_window_frames = high_speed_window_frames
        self.high_speed_window_min_px = high_speed_window_min_px
        self.risky_approach_min_distance_px = risky_approach_min_distance_px
        self.risky_approach_box_ratio = risky_approach_box_ratio
        self.risky_approach_closing_px = risky_approach_closing_px
        self.risky_approach_window_frames = risky_approach_window_frames
        self.risky_approach_min_track_hits = risky_approach_min_track_hits
        self.collision_overlap_min_iou = collision_overlap_min_iou
        self.collision_overlap_min_area_ratio = collision_overlap_min_area_ratio
        self.collision_overlap_min_track_hits = collision_overlap_min_track_hits
        self.collision_overlap_min_motion_px = collision_overlap_min_motion_px
        self.collision_overlap_motion_window_frames = collision_overlap_motion_window_frames
        self.wrong_way_direction = wrong_way_direction
        self.wrong_way_min_displacement = wrong_way_min_displacement
        self.frame_width = frame_width
        self.split_x_ratio = split_x_ratio
        self.stopped_frames: Dict[int, int] = {}
        self.high_speed_frames: Dict[int, int] = {}
        self.reported_events: Set[tuple[int, str]] = set()
        self.reported_pair_events: Set[tuple[int, int, str]] = set()

    def update(self, tracks: list[Track], frame_index: int, fps: float) -> list[TrafficEvent]:
        events: list[TrafficEvent] = []
        scene_speed = self._scene_reference_speed(tracks)
        for track in tracks:
            events.extend(self._check_stopped(track, tracks, frame_index, fps))
            events.extend(self._check_high_speed(track, scene_speed, frame_index, fps))
            events.extend(self._check_wrong_way(track, frame_index, fps))
        events.extend(self._check_collision_overlap(tracks, frame_index, fps))
        events.extend(self._check_risky_approach(tracks, frame_index, fps))
        return events

    def _check_collision_overlap(
        self,
        tracks: list[Track],
        frame_index: int,
        fps: float,
    ) -> list[TrafficEvent]:
        events: list[TrafficEvent] = []
        candidates = [
            track
            for track in tracks
            if track.hits >= self.collision_overlap_min_track_hits
        ]

        for index, first in enumerate(candidates):
            for second in candidates[index + 1 :]:
                pair_key = tuple(sorted((first.track_id, second.track_id))) + ("collision_overlap",)
                if pair_key in self.reported_pair_events:
                    continue

                overlap_area, min_area, union_area = self._bbox_overlap_stats(first, second)
                if overlap_area <= 0 or min_area <= 0 or union_area <= 0:
                    continue

                overlap_ratio = overlap_area / min_area
                iou_value = overlap_area / union_area
                if (
                    overlap_ratio < self.collision_overlap_min_area_ratio
                    and iou_value < self.collision_overlap_min_iou
                ):
                    continue
                if not self._has_collision_motion_context(first, second):
                    continue

                center_distance = euclidean(first.center, second.center)
                center_threshold = self._collision_center_threshold(first, second)
                if self._looks_like_duplicate_detection(first, second, overlap_ratio, iou_value, center_distance):
                    continue
                score = self._collision_overlap_score(overlap_ratio, iou_value, center_distance, center_threshold)
                confidence = self._confidence_from_track_hits(min(first.hits, second.hits), score)
                self.reported_pair_events.add(pair_key)
                events.append(
                    TrafficEvent(
                        event_type="Collision / bbox overlap",
                        track_id=first.track_id,
                        class_name=first.class_name,
                        frame_index=frame_index,
                        time_seconds=frame_index / max(fps, 1.0),
                        description=(
                            f"{first.class_name} ID {first.track_id} ve {second.class_name} ID {second.track_id} "
                            f"aynı karede belirgin biçimde üst üste bindi "
                            f"(overlap={overlap_ratio:.2f}, iou={iou_value:.2f}, "
                            f"merkez_mesafesi={center_distance:.1f}px, eşik={center_threshold:.1f}px)"
                        ),
                        risk_level=self._risk_level_from_score(score),
                        confidence_score=confidence,
                        risk_score=score,
                    )
                )
        return events

    def _check_risky_approach(
        self,
        tracks: list[Track],
        frame_index: int,
        fps: float,
    ) -> list[TrafficEvent]:
        events: list[TrafficEvent] = []
        candidates = [
            track
            for track in tracks
            if track.hits >= self.risky_approach_min_track_hits
            and len(track.positions) >= self.risky_approach_window_frames
        ]

        for index, first in enumerate(candidates):
            for second in candidates[index + 1 :]:
                pair_key = tuple(sorted((first.track_id, second.track_id))) + ("risky_approach",)
                if pair_key in self.reported_pair_events:
                    continue
                collision_key = tuple(sorted((first.track_id, second.track_id))) + ("collision_overlap",)
                if collision_key in self.reported_pair_events:
                    continue

                current_distance = euclidean(first.positions[-1], second.positions[-1])
                previous_distance = euclidean(
                    first.positions[-self.risky_approach_window_frames],
                    second.positions[-self.risky_approach_window_frames],
                )
                closing_distance = previous_distance - current_distance
                threshold = self._risky_approach_distance_threshold(first, second)
                bbox_gap = self._bbox_gap(first, second)
                gap_threshold = self._risky_approach_gap_threshold(first, second)

                if (
                    (current_distance <= threshold or bbox_gap <= gap_threshold)
                    and closing_distance >= self.risky_approach_closing_px
                    and self._has_pair_motion(first, second)
                ):
                    if self._is_contextual_risky_approach(first, second, tracks):
                        self.reported_pair_events.add(pair_key)
                        continue
                    score = self._risky_approach_score(current_distance, previous_distance, closing_distance, threshold)
                    confidence = self._confidence_from_track_hits(min(first.hits, second.hits), score)
                    self.reported_pair_events.add(pair_key)
                    events.append(
                        TrafficEvent(
                            event_type="Near collision / risky approach",
                            track_id=first.track_id,
                            class_name=first.class_name,
                            frame_index=frame_index,
                            time_seconds=frame_index / max(fps, 1.0),
                            description=(
                                f"{first.class_name} ID {first.track_id} ve {second.class_name} ID {second.track_id} "
                                f"zaman içinde birbirine riskli biçimde yaklaştı "
                                f"(mesafe={current_distance:.1f}px, önceki={previous_distance:.1f}px, "
                                f"yaklaşma={closing_distance:.1f}px, eşik={threshold:.1f}px, "
                                f"kutu_aralığı={bbox_gap:.1f}px)"
                            ),
                            risk_level=self._risk_level_from_score(score),
                            confidence_score=confidence,
                            risk_score=score,
                        )
                    )
        return events

    def _check_high_speed(
        self,
        track: Track,
        scene_speed: float,
        frame_index: int,
        fps: float,
    ) -> list[TrafficEvent]:
        if len(track.positions) < max(4, self.high_speed_window_frames):
            return []

        speed = euclidean(track.positions[-2], track.positions[-1])
        window_start = track.positions[-self.high_speed_window_frames]
        window_end = track.positions[-1]
        window_displacement = euclidean(window_start, window_end)
        threshold = max(self.high_speed_min_px, scene_speed * self.high_speed_ratio)
        if speed >= threshold and window_displacement >= self.high_speed_window_min_px:
            self.high_speed_frames[track.track_id] = self.high_speed_frames.get(track.track_id, 0) + 1
        else:
            self.high_speed_frames[track.track_id] = 0

        key = (track.track_id, "relative_high_speed")
        if self.high_speed_frames.get(track.track_id, 0) >= self.high_speed_min_frames and key not in self.reported_events:
            score = self._high_speed_score(speed, scene_speed, threshold, window_displacement)
            self.reported_events.add(key)
            return [
                TrafficEvent(
                    event_type="Relative high-speed movement",
                    track_id=track.track_id,
                    class_name=track.class_name,
                    frame_index=frame_index,
                    time_seconds=frame_index / max(fps, 1.0),
                    description=(
                        f"{track.class_name} ID {track.track_id} {speed:.1f}px/kare hızla hareket etti; "
                        f"sahne referansı {scene_speed:.1f}px/kare değerinin üzerindedir "
                        f"(eşik={threshold:.1f}px/kare, "
                        f"pencere_yer_değiştirme={window_displacement:.1f}px)"
                    ),
                    risk_level=self._risk_level_from_score(score),
                    confidence_score=self._confidence_from_track_hits(track.hits, score),
                    risk_score=score,
                )
            ]
        return []

    def _check_stopped(self, track: Track, tracks: list[Track], frame_index: int, fps: float) -> list[TrafficEvent]:
        if len(track.positions) < 2:
            return []

        speed = self._recent_average_speed(track)
        if speed <= self.stopped_speed_px:
            self.stopped_frames[track.track_id] = self.stopped_frames.get(track.track_id, 0) + 1
        else:
            self.stopped_frames[track.track_id] = 0

        key = (track.track_id, "sudden_stop")
        if (
            self.stopped_frames.get(track.track_id, 0) >= self.stopped_min_frames
            and self._had_prior_motion(track)
            and key not in self.reported_events
        ):
            stopped_frames = self.stopped_frames.get(track.track_id, 0)
            stopped_seconds = stopped_frames / max(fps, 1.0)
            prior_speed = self._prior_motion_speed(track, stopped_frames)
            nearest_distance = self._nearest_track_distance(track, tracks)
            score = self._sudden_stop_score(stopped_seconds, prior_speed, nearest_distance)
            if self._is_contextual_traffic_stop(track, tracks) and score < 82:
                self.reported_events.add(key)
                return []
            self.reported_events.add(key)
            return [
                TrafficEvent(
                    event_type="Sudden stop",
                    track_id=track.track_id,
                    class_name=track.class_name,
                    frame_index=frame_index,
                    time_seconds=frame_index / max(fps, 1.0),
                    description=(
                        f"{track.class_name} ID {track.track_id} belirgin bir süre durdu "
                        f"(duruş_süresi={stopped_seconds:.2f}s, önceki_hız={prior_speed:.1f}px/kare, "
                        f"en_yakın_mesafe={nearest_distance:.1f}px)"
                    ),
                    risk_level=self._risk_level_from_score(score),
                    confidence_score=self._confidence_from_track_hits(track.hits, score),
                    risk_score=score,
                )
            ]
        return []

    def _had_prior_motion(self, track: Track) -> bool:
        stop_frames = self.stopped_frames.get(track.track_id, 0)
        if len(track.positions) <= stop_frames + 1:
            return False

        moving_positions = track.positions[: max(1, len(track.positions) - stop_frames)]
        if len(moving_positions) < 2:
            return False
        displacement = euclidean(moving_positions[0], moving_positions[-1])
        return displacement >= self.stopped_prior_motion_px

    def _is_contextual_traffic_stop(self, track: Track, tracks: list[Track]) -> bool:
        confirmed_tracks = [
            candidate
            for candidate in tracks
            if candidate.hits >= 6 and len(candidate.positions) >= 4
        ]
        if len(confirmed_tracks) < 4:
            return False

        slow_tracks = [
            candidate
            for candidate in confirmed_tracks
            if self._recent_average_speed(candidate) <= self.stopped_speed_px * 1.8
        ]
        slow_ratio = len(slow_tracks) / max(len(confirmed_tracks), 1)
        if slow_ratio < 0.65:
            return False

        track_speed = self._recent_average_speed(track)
        return track_speed <= self.stopped_speed_px

    def _is_contextual_risky_approach(self, first: Track, second: Track, tracks: list[Track]) -> bool:
        confirmed_tracks = [
            candidate
            for candidate in tracks
            if candidate.hits >= 6 and len(candidate.positions) >= 4
        ]
        if len(confirmed_tracks) < 5:
            return False

        slow_tracks = [
            candidate
            for candidate in confirmed_tracks
            if self._recent_average_speed(candidate) <= self.stopped_speed_px * 2.5
        ]
        slow_ratio = len(slow_tracks) / max(len(confirmed_tracks), 1)
        if slow_ratio < 0.55:
            return False

        first_speed = self._recent_average_speed(first)
        second_speed = self._recent_average_speed(second)
        return max(first_speed, second_speed) <= self.stopped_speed_px * 3.0

    def _check_wrong_way(self, track: Track, frame_index: int, fps: float) -> list[TrafficEvent]:
        if len(track.positions) < 8:
            return []

        start_x, start_y = track.positions[0]
        end_x, end_y = track.positions[-1]
        dx = end_x - start_x
        dy = end_y - start_y

        if abs(dy) < self.wrong_way_min_displacement:
            return []
        if abs(dy) < abs(dx) * 1.2:
            return []

        expected = self._expected_direction_for_track(track)
        if expected == "off":
            return []

        wrong = False
        if expected == "down":
            wrong = dy < -self.wrong_way_min_displacement
        elif expected == "up":
            wrong = dy > self.wrong_way_min_displacement
        elif expected == "right":
            wrong = dx < -self.wrong_way_min_displacement
        elif expected == "left":
            wrong = dx > self.wrong_way_min_displacement

        key = (track.track_id, "wrong_way")
        if wrong and key not in self.reported_events:
            score = self._wrong_way_score(dx, dy)
            self.reported_events.add(key)
            movement = self._movement_label(dx, dy)
            expected_label = self._direction_label(expected)
            return [
                TrafficEvent(
                    event_type="Wrong-way movement",
                    track_id=track.track_id,
                    class_name=track.class_name,
                    frame_index=frame_index,
                    time_seconds=frame_index / max(fps, 1.0),
                    description=(
                        f"{track.class_name} ID {track.track_id} {movement} hareket etti; "
                        f"beklenen şerit yönü {expected_label} "
                        f"(dx={dx:.1f}px, dy={dy:.1f}px)"
                    ),
                    risk_level=self._risk_level_from_score(score),
                    confidence_score=self._confidence_from_track_hits(track.hits, score),
                    risk_score=score,
                )
            ]
        return []

    def _expected_direction_for_track(self, track: Track) -> str:
        expected = self.wrong_way_direction.lower()
        if expected != "split":
            return expected
        if self.frame_width is None or not track.positions:
            return "off"

        split_x = self.frame_width * self.split_x_ratio
        start_x = track.positions[0][0]
        end_x = track.positions[-1][0]

        if start_x < split_x and end_x < split_x:
            return "up"
        if start_x >= split_x and end_x >= split_x:
            return "down"
        return "off"

    @staticmethod
    def _movement_label(dx: float, dy: float) -> str:
        if abs(dy) >= abs(dx):
            return "aşağı yönde" if dy > 0 else "yukarı yönde"
        return "sağa doğru" if dx > 0 else "sola doğru"

    @staticmethod
    def _direction_label(direction: str) -> str:
        return {
            "up": "yukarı yön",
            "down": "aşağı yön",
            "left": "sol yön",
            "right": "sağ yön",
        }.get(direction, direction)

    @staticmethod
    def _scene_reference_speed(tracks: list[Track]) -> float:
        speeds = [
            euclidean(track.positions[-2], track.positions[-1])
            for track in tracks
            if len(track.positions) >= 2
        ]
        if not speeds:
            return 0.0
        ordered = sorted(speeds)
        mid = len(ordered) // 2
        if len(ordered) % 2:
            return ordered[mid]
        return (ordered[mid - 1] + ordered[mid]) / 2.0

    def _risky_approach_distance_threshold(self, first: Track, second: Track) -> float:
        first_diag = self._bbox_diagonal(first)
        second_diag = self._bbox_diagonal(second)
        size_reference = ((first_diag + second_diag) / 2.0) * self.risky_approach_box_ratio
        return max(self.risky_approach_min_distance_px, size_reference)

    @staticmethod
    def _bbox_diagonal(track: Track) -> float:
        x1, y1, x2, y2 = track.bbox
        return euclidean((x1, y1), (x2, y2))

    @staticmethod
    def _bbox_overlap_stats(first: Track, second: Track) -> tuple[float, float, float]:
        ax1, ay1, ax2, ay2 = first.bbox
        bx1, by1, bx2, by2 = second.bbox
        inter_x1 = max(ax1, bx1)
        inter_y1 = max(ay1, by1)
        inter_x2 = min(ax2, bx2)
        inter_y2 = min(ay2, by2)
        inter_area = max(0.0, inter_x2 - inter_x1) * max(0.0, inter_y2 - inter_y1)
        area_a = max(0.0, ax2 - ax1) * max(0.0, ay2 - ay1)
        area_b = max(0.0, bx2 - bx1) * max(0.0, by2 - by1)
        union_area = area_a + area_b - inter_area
        return inter_area, min(area_a, area_b), union_area

    def _collision_center_threshold(self, first: Track, second: Track) -> float:
        average_diagonal = (self._bbox_diagonal(first) + self._bbox_diagonal(second)) / 2.0
        return max(self.risky_approach_min_distance_px, average_diagonal * 0.75)

    def _looks_like_duplicate_detection(
        self,
        first: Track,
        second: Track,
        overlap_ratio: float,
        iou_value: float,
        center_distance: float,
    ) -> bool:
        average_diagonal = (self._bbox_diagonal(first) + self._bbox_diagonal(second)) / 2.0
        return (
            iou_value >= 0.88
            or (
                overlap_ratio >= 0.92
                and center_distance <= max(8.0, average_diagonal * 0.18)
            )
        )

    def _has_collision_motion_context(self, first: Track, second: Track) -> bool:
        if not self._has_pair_motion(first, second):
            return False
        closing_distance = self._pair_closing_distance(first, second, self.collision_overlap_motion_window_frames)
        return closing_distance >= self.stopped_speed_px * 2.0

    def _has_pair_motion(self, first: Track, second: Track) -> bool:
        return (
            self._recent_displacement(first, self.collision_overlap_motion_window_frames)
            >= self.collision_overlap_min_motion_px
            or self._recent_displacement(second, self.collision_overlap_motion_window_frames)
            >= self.collision_overlap_min_motion_px
        )

    @staticmethod
    def _recent_average_speed(track: Track, window: int = 4) -> float:
        if len(track.positions) < 2:
            return 0.0
        recent = track.positions[-window:]
        if len(recent) < 2:
            return 0.0
        speeds = [euclidean(recent[index - 1], recent[index]) for index in range(1, len(recent))]
        return sum(speeds) / len(speeds)

    @staticmethod
    def _recent_displacement(track: Track, window: int) -> float:
        if len(track.positions) < 2:
            return 0.0
        recent = track.positions[-max(2, window) :]
        return euclidean(recent[0], recent[-1])

    @staticmethod
    def _pair_closing_distance(first: Track, second: Track, window: int) -> float:
        if len(first.positions) < 2 or len(second.positions) < 2:
            return 0.0
        first_recent = first.positions[-max(2, window) :]
        second_recent = second.positions[-max(2, window) :]
        previous_distance = euclidean(first_recent[0], second_recent[0])
        current_distance = euclidean(first_recent[-1], second_recent[-1])
        return previous_distance - current_distance

    @staticmethod
    def _bbox_gap(first: Track, second: Track) -> float:
        ax1, ay1, ax2, ay2 = first.bbox
        bx1, by1, bx2, by2 = second.bbox
        horizontal_gap = max(bx1 - ax2, ax1 - bx2, 0.0)
        vertical_gap = max(by1 - ay2, ay1 - by2, 0.0)
        return euclidean((0.0, 0.0), (horizontal_gap, vertical_gap))

    @staticmethod
    def _risky_approach_gap_threshold(first: Track, second: Track) -> float:
        first_w = max(1.0, first.bbox[2] - first.bbox[0])
        first_h = max(1.0, first.bbox[3] - first.bbox[1])
        second_w = max(1.0, second.bbox[2] - second.bbox[0])
        second_h = max(1.0, second.bbox[3] - second.bbox[1])
        size_reference = min(first_w, first_h, second_w, second_h)
        return max(10.0, size_reference * 0.22)

    @staticmethod
    def _prior_motion_speed(track: Track, stopped_frames: int, window: int = 8) -> float:
        moving_end = max(0, len(track.positions) - stopped_frames)
        moving = track.positions[max(0, moving_end - window) : moving_end]
        if len(moving) < 2:
            return 0.0
        speeds = [euclidean(moving[index - 1], moving[index]) for index in range(1, len(moving))]
        return sum(speeds) / len(speeds)

    @staticmethod
    def _nearest_track_distance(track: Track, tracks: list[Track]) -> float:
        distances = [
            euclidean(track.center, other.center)
            for other in tracks
            if other.track_id != track.track_id
        ]
        return min(distances) if distances else 9999.0

    @staticmethod
    def _risk_level_from_score(score: int) -> str:
        if score >= 95:
            return "Critical"
        if score >= 82:
            return "High"
        if score >= 62:
            return "Medium"
        return "Low"

    @staticmethod
    def _confidence_from_track_hits(track_hits: int, score: int) -> float:
        hit_component = min(max(track_hits, 0), 30) * 0.8
        score_component = max(0, score - 50) * 0.25
        return round(min(98.0, 62.0 + hit_component + score_component), 1)

    @staticmethod
    def _sudden_stop_score(stopped_seconds: float, prior_speed: float, nearest_distance: float) -> int:
        score = 70
        score += min(12, int(round(stopped_seconds * 4.0)))
        score += min(10, int(round(prior_speed * 0.8)))
        if nearest_distance <= 45:
            score += 14
        elif nearest_distance <= 75:
            score += 9
        elif nearest_distance <= 115:
            score += 5
        return max(62, min(score, 98))

    @staticmethod
    def _risky_approach_score(
        current_distance: float,
        previous_distance: float,
        closing_distance: float,
        threshold: float,
    ) -> int:
        closing_ratio = closing_distance / max(previous_distance, 1.0)
        distance_pressure = max(0.0, (threshold - current_distance) / max(threshold, 1.0))
        score = 78 + int(round(closing_ratio * 18.0)) + int(round(distance_pressure * 12.0))
        if current_distance <= threshold * 0.55:
            score += 7
        return max(72, min(score, 99))

    @staticmethod
    def _collision_overlap_score(
        overlap_ratio: float,
        iou_value: float,
        center_distance: float,
        center_threshold: float,
    ) -> int:
        score = 77
        score += min(12, int(round(overlap_ratio * 20.0)))
        score += min(8, int(round(iou_value * 28.0)))
        if overlap_ratio >= 0.35 or iou_value >= 0.15:
            score += 5
        if center_distance <= center_threshold * 0.70:
            score += 4
        elif center_distance <= center_threshold:
            score += 2
        return max(72, min(score, 99))

    @staticmethod
    def _high_speed_score(speed: float, scene_speed: float, threshold: float, window_displacement: float) -> int:
        ratio = speed / max(scene_speed, 1.0)
        threshold_excess = max(0.0, (speed - threshold) / max(threshold, 1.0))
        score = 70 + int(round(min(ratio, 4.0) * 5.0)) + int(round(threshold_excess * 14.0))
        if window_displacement >= 95:
            score += 5
        return max(65, min(score, 94))

    def _wrong_way_score(self, dx: float, dy: float) -> int:
        displacement = max(abs(dx), abs(dy))
        score = 82 + int(round(min(displacement / max(self.wrong_way_min_displacement, 1.0), 3.0) * 5.0))
        return max(82, min(score, 97))
