from statistics import mean
from collections import deque

from traffic_ai.geometry import euclidean
from traffic_ai.types import Track


class CongestionAnalyzer:
    def __init__(self, smoothing_window: int = 12) -> None:
        self.latest_level = "Unknown"
        self._active_counts = deque(maxlen=smoothing_window)
        self._average_speeds = deque(maxlen=smoothing_window)

    def update(self, tracks: list[Track]) -> str:
        active_count = len(tracks)
        speeds = []
        for track in tracks:
            if len(track.positions) >= 2:
                speeds.append(euclidean(track.positions[-2], track.positions[-1]))

        average_speed = mean(speeds) if speeds else 0.0
        self._active_counts.append(active_count)
        self._average_speeds.append(average_speed)

        smoothed_count = mean(self._active_counts) if self._active_counts else 0.0
        smoothed_speed = mean(self._average_speeds) if self._average_speeds else 0.0

        if smoothed_count < 1:
            self.latest_level = "Light traffic"
            return self.latest_level

        if smoothed_count >= 18 and smoothed_speed < 4:
            self.latest_level = "Heavy congestion"
        elif smoothed_count >= 10 or smoothed_speed < 2:
            self.latest_level = "Moderate congestion"
        else:
            self.latest_level = "Light traffic"

        return self.latest_level
